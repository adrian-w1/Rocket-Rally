# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Server executable entry point.

This module contains the Server class that handles client connections,
message routing, and coordinates with the ServerGameLogic.
"""

from __future__ import annotations

import os

# Use pygame screen functions without displaying screen
os.environ['SDL_VIDEODRIVER'] = 'dummy'

import argparse
import asyncio
import contextlib
import json
import signal
from typing import TYPE_CHECKING

from .server_game_logic import ServerGameLogic

if TYPE_CHECKING:
    from rocket_rally.message_format import ClientToServerMessage, LeaveMessage

SERVER_IP, PORT = '127.0.0.1', 8888


class Server:
    """Server class handling client connections and message routing.

    Uses a single-threaded asyncio event loop to handle multiple clients
    concurrently. Communicates with ServerGameLogic via queues.

    Attributes:
        clients: Mapping of stream writers to client IDs.
        client_id_to_writer: Mapping of client IDs to stream writers.
        receive_queue: Queue for messages received from clients.
        send_queue: Queue for messages to send to clients.
        stop_event: Asyncio event for shutdown coordination.
        game_logic: The ServerGameLogic instance.
    """

    def __init__(self) -> None:
        """Initialize the server.

        Sets up queues for communication with game logic and creates the
        ServerGameLogic instance.
        """
        self.clients: dict[asyncio.StreamWriter, str] = {}  # writer -> client_id
        self.client_id_to_writer: dict[str, asyncio.StreamWriter] = {}  # client_id -> writer
        # We are using asyncio queues because we are using no threads on the server
        self.receive_queue: asyncio.Queue[tuple[str, ClientToServerMessage]] = asyncio.Queue()
        # Send queue now contains (client_ids, message) tuples for targeted sending
        self.send_queue: asyncio.Queue[tuple[list[str], bytes]] = asyncio.Queue()
        self.stop_event = asyncio.Event()
        self.game_logic = ServerGameLogic(self)

    async def run_logic(self) -> None:
        """Run server logic.

        Delegates to the ServerGameLogic's run_logic_loop method.
        """
        await self.game_logic.run_logic_loop()

    async def handle_client(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        """Handle a client connection.

        Reads messages from the client and puts them in the receive queue.
        Sends a leave message when the client disconnects.

        Args:
            reader: The asyncio stream reader for the client.
            writer: The asyncio stream writer for the client.
        """
        addr = writer.get_extra_info('peername')
        client_id = f'{addr[0]}:{addr[1]}'
        print(f'New connection: {client_id}')
        self.clients[writer] = client_id
        self.client_id_to_writer[client_id] = writer
        # Note: We don't auto-send join here anymore.
        # The client sends an explicit 'join' message after connection is established.

        try:
            while not self.stop_event.is_set():
                data = await reader.readline()
                if not data:
                    break
                try:
                    # decode message
                    msg = json.loads(data.decode())
                    msg_type = msg.get('type')
                    if msg_type != 'input':
                        print(f'Server received: {msg_type} from {client_id}')
                    # push data to receive queue for game logic
                    self.receive_queue.put_nowait((client_id, msg))
                except json.JSONDecodeError:
                    pass
        except (asyncio.CancelledError, ConnectionResetError):
            pass
        finally:
            # remove clients from the list
            print(f'Closing {client_id}')
            leave_msg: LeaveMessage = {'type': 'leave'}
            self.receive_queue.put_nowait((client_id, leave_msg))
            self.clients.pop(writer, None)
            self.client_id_to_writer.pop(client_id, None)
            writer.close()
            # the following was done with Chat GPT for more graceful shutdown
            with contextlib.suppress(ConnectionResetError, asyncio.TimeoutError):
                await asyncio.wait_for(writer.wait_closed(), timeout=1.0)

    async def broadcast_sender(self) -> None:
        """Send messages from send_queue to targeted clients.

        Continuously reads from the send queue and sends messages to the
        specified client IDs.
        """
        try:
            while not self.stop_event.is_set():
                # the items in the send queue are a tuple of (client_ids, message)
                # See the last line in process_updates in ServerGameLogic
                client_ids, msg = await self.send_queue.get()

                # client_ids is a list (as everyone in same session gets the same message usually)
                for client_id in client_ids:
                    writer = self.client_id_to_writer.get(client_id)
                    if writer is None:
                        continue
                    try:
                        writer.write(msg)
                        await writer.drain()
                    except OSError:
                        pass  # Client disconnected, handled by handle_client
        except asyncio.CancelledError:
            pass

    async def _flush_send_queue(self) -> None:
        """Flush all pending messages in the send queue to clients."""
        while not self.send_queue.empty():
            try:
                client_ids, msg = self.send_queue.get_nowait()
                for client_id in client_ids:
                    writer = self.client_id_to_writer.get(client_id)
                    if writer is None:
                        print(f'No writer for client {client_id}')
                        continue
                    try:
                        writer.write(msg)
                        await writer.drain()
                        print(f'Flushed message to {client_id}')
                    except OSError as e:
                        print(f'Failed to flush to {client_id}: {e}')
            except asyncio.QueueEmpty:
                break

    def _handle_signal(self) -> None:
        """Handle shutdown signals.

        Sets the stop event to trigger graceful shutdown.
        """
        print('\nReceived signal. Shutting down...')
        self.stop_event.set()

    async def run(self) -> None:
        """Run the server.

        Starts the TCP server, game logic loop, and broadcast sender.
        Handles graceful shutdown when stop_event is set.
        """
        # Use asyncio-safe signal handling
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, self._handle_signal)

        server = await asyncio.start_server(self.handle_client, SERVER_IP, PORT)
        print(f'Server running on {SERVER_IP}:{PORT} (Ctrl+C to quit)')

        # Server is single threaded asyncio event loop (client is multi threaded)
        logic_task = asyncio.create_task(self.run_logic())
        broadcast_task = asyncio.create_task(self.broadcast_sender())

        try:
            await self.stop_event.wait()
        except asyncio.CancelledError:
            pass
        finally:
            # changed order of the shutdown process to be more graceful, AI-assisted troubleshooting
            print('Stopping server...')
            self.stop_event.set()
            # End all active sessions before canceling tasks
            self.game_logic.shutdown()
            # Flush remaining messages to clients before shutting down
            await self._flush_send_queue()
            # Cancel internal tasks first
            logic_task.cancel()
            broadcast_task.cancel()
            # Cancel all other tasks (client handlers)
            tasks = [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]
            for task in tasks:
                task.cancel()
            # Wait for tasks to finish
            await asyncio.gather(*tasks, return_exceptions=True)
            # Remove signal handlers
            for sig in (signal.SIGINT, signal.SIGTERM):
                loop.remove_signal_handler(sig)
            # Close server
            server.close()
            await server.wait_closed()
            print('Server shutdown complete.')


async def main(tick_rate: int = 60) -> None:
    """Run the server.

    Creates and runs the Server instance.

    Args:
        tick_rate: The tick rate in FPS (10, 20, 30, or 60).
    """
    server = Server()
    server.game_logic.tick_rate = tick_rate
    server.game_logic.tick_interval = 1.0 / tick_rate
    await server.run()


def run() -> None:
    """Entry point for the server.

    Runs the asyncio event loop, suppressing KeyboardInterrupt.
    """
    parser = argparse.ArgumentParser(description='rocket Rally Server')
    parser.add_argument(
        '-t',
        '--tick-rate',
        type=int,
        choices=[10, 20, 30, 60],
        default=60,
        help='Tick rate (default: 60)',
    )
    args = parser.parse_args()

    # to wrap within Contextlib suppress was suggested by AI
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(main(args.tick_rate))


if __name__ == '__main__':
    run()
