# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Server Executable Entry Point."""

from __future__ import annotations

import os

# Use pygame screen functions without displaying screen
os.environ['SDL_VIDEODRIVER'] = 'dummy'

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
    """Server class."""

    def __init__(self) -> None:
        """Initialize the server."""
        self.clients: dict[asyncio.StreamWriter, str] = {}  # writer -> client_id
        self.client_id_to_writer: dict[str, asyncio.StreamWriter] = {}  # client_id -> writer
        # We are using asyncio queues because we are using no threads on the server
        self.receive_queue: asyncio.Queue[tuple[str, ClientToServerMessage]] = asyncio.Queue()
        # Send queue now contains (client_ids, message) tuples for targeted sending
        self.send_queue: asyncio.Queue[tuple[list[str], bytes]] = asyncio.Queue()
        self.stop_event = asyncio.Event()
        self.game_logic = ServerGameLogic(self)

    async def run_logic(self) -> None:
        """Run server logic."""
        await self.game_logic.run_logic_loop()

    async def handle_client(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        """Handle a client connection."""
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
        """Send messages from send_queue to targeted clients."""
        try:
            while not self.stop_event.is_set():
                # the items in the send queue are a tuple of (client_ids, message)
                # See the last line in process_updates in ServerGameLogic
                client_ids, msg = await self.send_queue.get()

                # client_ids is a list (as everyone in same session gets the same message usually)
                for client_id in client_ids:
                    writer = self.client_id_to_writer[client_id]
                    if writer is None:
                        continue
                    try:
                        writer.write(msg)
                        await writer.drain()
                    except OSError:
                        pass  # Client disconnected, handled by handle_client
        except asyncio.CancelledError:
            pass

    def _handle_signal(self, _signum: int, _frame: object) -> None:
        """Handle shutdown signals."""
        print('\nReceived signal. Shutting down...')
        self.stop_event.set()

    async def run(self) -> None:
        """Run the server."""
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, self._handle_signal)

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
            # Cancel internal tasks first
            logic_task.cancel()
            broadcast_task.cancel()
            # Cancel all other tasks (client handlers)
            tasks = [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]
            for task in tasks:
                task.cancel()
            # Wait for tasks to finish
            await asyncio.gather(*tasks, return_exceptions=True)
            # Close server
            server.close()
            await server.wait_closed()
            print('Server shutdown complete.')


async def main() -> None:
    """Run the server."""
    server = Server()
    await server.run()


def run() -> None:
    """Entry point for the server."""
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(main())


if __name__ == '__main__':
    run()
