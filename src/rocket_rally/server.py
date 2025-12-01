# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Server Executable Entry Point."""

from __future__ import annotations

import asyncio
import contextlib
import json
import signal

from .server_game_logic import ServerGameLogic

SERVER_IP, PORT = '127.0.0.1', 8888


class Server:
    """Server class."""

    def __init__(self) -> None:
        """Initialize the server."""
        self.clients: dict[asyncio.StreamWriter, str] = {}  # writer -> client_id
        self.client_id_to_writer: dict[str, asyncio.StreamWriter] = {}  # client_id -> writer
        # We are using asyncio queues because we are using no threads on the server
        self.receive_queue: asyncio.Queue[tuple[str, dict[str, object]]] = asyncio.Queue()
        # send_queue now holds (client_id or None for broadcast, msg)
        self.send_queue: asyncio.Queue[tuple[str | None, bytes]] = asyncio.Queue()
        self.stop_event = asyncio.Event()
        self.game_logic = ServerGameLogic(self)

    def send_to_client(self, client_id: str, msg: bytes) -> None:
        """Queue a message to send to a specific client."""
        self.send_queue.put_nowait((client_id, msg))

    def broadcast(self, msg: bytes) -> None:
        """Queue a message to broadcast to all clients."""
        self.send_queue.put_nowait((None, msg))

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

        # Send join event
        self.receive_queue.put_nowait((client_id, {'type': 'join'}))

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
            self.receive_queue.put_nowait((client_id, {'type': 'leave'}))
            self.clients.pop(writer, None)
            self.client_id_to_writer.pop(client_id, None)
            writer.close()
            # the following was done with Chat GPT for more graceful shutdown
            # See also: https://docs.python.org/3/library/exceptions.html#BrokenPipeError
            with contextlib.suppress(ConnectionResetError, BrokenPipeError, asyncio.TimeoutError):
                await asyncio.wait_for(writer.wait_closed(), timeout=1.0)

    async def message_sender(self) -> None:
        """Send messages from send_queue to specific clients or broadcast."""
        try:
            while not self.stop_event.is_set():
                client_id, msg = await self.send_queue.get()

                if client_id is None:
                    # Broadcast to all
                    for writer in list(self.clients.keys()):
                        try:
                            writer.write(msg)
                            await writer.drain()
                        except OSError:
                            pass
                else:
                    # Send to specific client
                    target_writer = self.client_id_to_writer.get(client_id)
                    if target_writer:
                        try:
                            target_writer.write(msg)
                            await target_writer.drain()
                        except OSError:
                            pass
        except asyncio.CancelledError:
            pass

    def _handle_signal(self) -> None:
        """Handle shutdown signals."""
        print('\nReceived signal. Shutting down...')
        self.stop_event.set()

    async def run(self) -> None:
        """Run the server."""
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, self._handle_signal)

        server = await asyncio.start_server(self.handle_client, SERVER_IP, PORT)
        print(f'Server running on {SERVER_IP}:{PORT} (Ctrl+C to quit)')

        # Server is single threaded asyncio event loop (client is multi threaded)
        logic_task = asyncio.create_task(self.run_logic())
        sender_task = asyncio.create_task(self.message_sender())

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
            sender_task.cancel()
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
