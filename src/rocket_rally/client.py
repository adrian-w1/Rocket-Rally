# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Client Executable Entry Point."""

from __future__ import annotations

import asyncio
import contextlib
import json
import queue
import threading

from .client_game_logic import GameLogic

SERVER_IP, PORT = '127.0.0.1', 8888


class GameClient:
    """Game client class."""

    def __init__(self, server_ip: str, port: int) -> None:
        """Initialize the game client."""
        self.server_ip = server_ip
        self.port = port
        # queues in asyncio are not thread safe (see https://docs.python.org/3/library/asyncio-queue.html)
        # that is why we are using normal queues
        self.receive_queue: queue.Queue[dict[str, object]] = queue.Queue()
        self.send_queue: queue.Queue[bytes] = queue.Queue()
        self.stop_event = threading.Event()  # used for graceful shutdown

    def put_to_send_queue(self, data: dict[str, object]) -> None:
        """Put data to the send queue."""
        msg_json = json.dumps(data) + '\n'
        self.send_queue.put_nowait(msg_json.encode())

    def run_game_loop(self) -> None:
        """Run the game loop on the main thread."""
        game = GameLogic(self)
        game.run_game_loop()

    async def network_receiver(self, reader: asyncio.StreamReader) -> None:
        """Receive messages."""
        try:
            while not self.stop_event.is_set():
                data = await reader.readline()
                if not data:
                    break
                try:
                    msg = json.loads(data.decode())
                    self.receive_queue.put_nowait(msg)  # put_nowait is non-blocking
                except json.JSONDecodeError:
                    pass
        except (asyncio.CancelledError, ConnectionResetError):
            pass
        finally:
            self.stop_event.set()

    async def network_sender(self, writer: asyncio.StreamWriter) -> None:
        """Whenever the send queue is not empty, send the message."""
        try:
            while not self.stop_event.is_set():
                try:
                    # queue.get() blocks, we run it in a thread to avoid freezing the main loop
                    msg = await asyncio.to_thread(self.send_queue.get, timeout=0.1)
                    writer.write(msg)
                    await writer.drain()
                except queue.Empty:
                    pass
        except (asyncio.CancelledError, ConnectionResetError):
            pass

    async def run(self) -> None:
        """Run the client."""
        try:
            reader, writer = await asyncio.open_connection(self.server_ip, self.port)
        except ConnectionRefusedError:
            print('Could not connect to server.')
            return

        # Network tasks (first thread)
        sender_task = asyncio.create_task(self.network_sender(writer))
        receiver_task = asyncio.create_task(self.network_receiver(reader))

        # Game loop task (second thread)
        game_task = asyncio.create_task(asyncio.to_thread(self.run_game_loop))

        # Wait for game loop to finish (it controls stop_event)
        await game_task

        # Cleanup
        writer.close()
        sender_task.cancel()
        receiver_task.cancel()
        await asyncio.gather(sender_task, receiver_task, return_exceptions=True)
        await writer.wait_closed()
        print('Client shutdown gracefully.')


async def main() -> None:
    """Run the client."""
    client = GameClient(SERVER_IP, PORT)
    await client.run()


def run() -> None:
    """Entry point for the client."""
    # this was done by AI to be able to stop the server with CTRL + C
    # apparently the keyboard interrupt was conflicitng with the asyncio loop
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(main())


if __name__ == '__main__':
    run()
