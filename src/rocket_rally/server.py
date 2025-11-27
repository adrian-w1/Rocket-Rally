# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Server Executable Entry Point."""

from __future__ import annotations

import asyncio
import contextlib
import json

SERVER_IP, PORT = '127.0.0.1', 8888


class Server:
    """Server class."""

    def __init__(self) -> None:
        """Initialize the server."""
        self.clients: dict[asyncio.StreamWriter, str] = {}  # writer -> client_id
        self.positions: dict[str, list[int]] = {}
        # We are using asyncio queues because we are using no threads on the server
        self.receive_queue: asyncio.Queue[tuple[str, dict[str, object]]] = asyncio.Queue()
        self.send_queue: asyncio.Queue[bytes] = asyncio.Queue()
        self.stop_event = asyncio.Event()

    async def run_logic(self) -> None:
        """Run server logic."""
        try:
            while not self.stop_event.is_set():
                # Process all pending inputs
                try:
                    # NOTE: we can implement the main game state machine for the server here
                    # stay here until the queue is empty
                    while True:
                        # get data from the receive queue
                        client_id, msg = self.receive_queue.get_nowait()

                        if msg.get('type') == 'join':
                            print(f'Processing join for {client_id}')
                            self.positions[client_id] = [400, 300]
                        elif msg.get('type') == 'leave':
                            self.positions.pop(client_id, None)
                        elif client_id in self.positions:
                            # NOTE: replace with main logic
                            if 'dx' in msg and isinstance(msg['dx'], (int, float)):
                                self.positions[client_id][0] += int(msg['dx'] * 5)
                            if 'dy' in msg and isinstance(msg['dy'], (int, float)):
                                self.positions[client_id][1] += int(msg['dy'] * 5)
                except asyncio.QueueEmpty:
                    pass

                # Broadcast state
                state_msg = json.dumps({'type': 'state', 'players': self.positions}) + '\n'
                self.send_queue.put_nowait(state_msg.encode())

                await asyncio.sleep(0.016)  # ~60 ticks
        except asyncio.CancelledError:
            pass

    async def handle_client(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        """Handle a client connection."""
        addr = writer.get_extra_info('peername')
        client_id = f'{addr[0]}:{addr[1]}'
        print(f'New connection: {client_id}')
        self.clients[writer] = client_id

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
            writer.close()
            await writer.wait_closed()

    async def broadcast_sender(self) -> None:
        """Broadcast messages from send_queue to all clients."""
        try:
            while not self.stop_event.is_set():
                msg = await self.send_queue.get()

                disconnected = []
                for writer in list(self.clients.keys()):
                    try:
                        writer.write(msg)
                        await writer.drain()
                    except OSError:
                        disconnected.append(writer)

                # Note: disconnected clients are cleaned up by handle_client finally block
        except asyncio.CancelledError:
            pass

    async def run(self) -> None:
        """Run the server."""
        server = await asyncio.start_server(self.handle_client, SERVER_IP, PORT)
        print(f'Server running on {SERVER_IP}:{PORT} (Ctrl+C to quit)')

        # Server is single threaded asyncio event loop (client is multi threaded)
        logic_task = asyncio.create_task(self.run_logic())
        broadcast_task = asyncio.create_task(self.broadcast_sender())

        async with server:
            try:
                await self.stop_event.wait()
            except asyncio.CancelledError:
                pass
            finally:
                self.stop_event.set()
                server.close()
                await server.wait_closed()

                logic_task.cancel()
                broadcast_task.cancel()

                tasks = [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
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
