# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Client Executable Entry Point."""

from __future__ import annotations

import asyncio
import contextlib
import json
import queue
import signal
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
        self.connection_requested = threading.Event()  # signals when user wants to connect
        self.connected = threading.Event()  # tracks if currently connected
        self.game_logic: GameLogic | None = None
        # asyncio events for non-blocking waits in the event loop
        self._async_stop_event: asyncio.Event | None = None
        self._async_connection_requested: asyncio.Event | None = None
        self._async_disconnected: asyncio.Event | None = None
        self._loop: asyncio.AbstractEventLoop | None = None

    def request_connection(self) -> None:
        """Request connection to server (called from game logic when user presses play)."""
        self.connection_requested.set()
        if self._loop and self._async_connection_requested:
            self._loop.call_soon_threadsafe(self._async_connection_requested.set)

    def put_to_send_queue(self, data: dict[str, object]) -> None:
        """Put data to the send queue."""
        if self.connected.is_set():
            msg_json = json.dumps(data) + '\n'
            self.send_queue.put_nowait(msg_json.encode())

    def run_game_loop(self) -> None:
        """Run the game loop on the main thread."""
        print('[Client] Creating GameLogic...')
        self.game_logic = GameLogic(self)
        print('[Client] Starting game loop...')
        self.game_logic.run_game_loop()
        print('[Client] Game loop ended.')

    async def network_receiver(self, reader: asyncio.StreamReader) -> None:
        """Receive messages."""
        try:
            while not self.stop_event.is_set() and self.connected.is_set():
                data = await reader.readline()
                if not data:
                    break
                try:
                    msg = json.loads(data.decode())
                    self.receive_queue.put_nowait(msg)
                except json.JSONDecodeError:
                    pass
        except (asyncio.CancelledError, ConnectionResetError):
            pass
        finally:
            self.connected.clear()
            if self._async_disconnected:
                self._async_disconnected.set()
            self.receive_queue.put_nowait({'type': 'disconnected'})

    async def network_sender(self, writer: asyncio.StreamWriter) -> None:
        """Whenever the send queue is not empty, send the message."""
        try:
            while not self.stop_event.is_set() and self.connected.is_set():
                try:
                    # queue.get() blocks, we run it in a thread to avoid freezing the main loop
                    msg = await asyncio.to_thread(self.send_queue.get, timeout=0.1)
                    writer.write(msg)
                    await writer.drain()
                except queue.Empty:
                    pass
        except (asyncio.CancelledError, ConnectionResetError):
            pass

    async def connect_to_server(
        self,
    ) -> tuple[asyncio.StreamReader, asyncio.StreamWriter] | None:
        """Attempt to connect to the server."""
        try:
            reader, writer = await asyncio.open_connection(self.server_ip, self.port)
        except ConnectionRefusedError:
            self.receive_queue.put_nowait({'type': 'disconnected'})
            return None
        else:
            self.connected.set()
            return reader, writer

    def signal_stop(self) -> None:
        """Signal stop from any thread."""
        self.stop_event.set()
        if self._loop and self._async_stop_event:
            self._loop.call_soon_threadsafe(self._async_stop_event.set)

    async def run(self) -> None:
        """Run the client with deferred connection (connects only when user chooses to play)."""
        print('[Client] run() called')
        # Initialize asyncio events in the running loop
        self._loop = asyncio.get_running_loop()
        self._async_stop_event = asyncio.Event()
        self._async_connection_requested = asyncio.Event()
        self._async_disconnected = asyncio.Event()

        # Start game loop first (shows menu)
        print('[Client] Creating game loop task in thread...')
        game_task = asyncio.create_task(asyncio.to_thread(self.run_game_loop))
        print('[Client] Game loop task created, entering main loop...')

        sender_task: asyncio.Task[None] | None = None
        receiver_task: asyncio.Task[None] | None = None
        writer: asyncio.StreamWriter | None = None

        try:
            while not self.stop_event.is_set():
                # Wait for connection request or stop using asyncio.Event
                wait_tasks = [
                    asyncio.create_task(self._async_connection_requested.wait()),
                    asyncio.create_task(self._async_stop_event.wait()),
                ]
                _, pending = await asyncio.wait(wait_tasks, return_when=asyncio.FIRST_COMPLETED)
                for task in pending:
                    task.cancel()

                if self.stop_event.is_set():
                    break

                self.connection_requested.clear()
                self._async_connection_requested.clear()

                # Attempt connection
                result = await self.connect_to_server()
                if result is None:
                    continue

                reader, writer = result
                self._async_disconnected.clear()

                # Start network tasks
                sender_task = asyncio.create_task(self.network_sender(writer))
                receiver_task = asyncio.create_task(self.network_receiver(reader))

                # Wait until disconnected or stopped using asyncio.Event
                wait_tasks = [
                    asyncio.create_task(self._async_disconnected.wait()),
                    asyncio.create_task(self._async_stop_event.wait()),
                ]
                _, pending = await asyncio.wait(wait_tasks, return_when=asyncio.FIRST_COMPLETED)
                for task in pending:
                    task.cancel()

                # Cleanup connection
                if writer:
                    writer.close()
                    with contextlib.suppress(Exception):
                        await writer.wait_closed()
                if sender_task:
                    sender_task.cancel()
                if receiver_task:
                    receiver_task.cancel()
                await asyncio.gather(sender_task, receiver_task, return_exceptions=True)
                sender_task = None
                receiver_task = None
                writer = None

        finally:
            # Wait for game loop to finish
            await game_task
            print('Client shutdown gracefully.')


async def main() -> None:
    """Run the client."""
    print('[Main] Creating GameClient...')
    client = GameClient(SERVER_IP, PORT)

    # Set up signal handler to trigger graceful shutdown
    def handle_signal(_signum: int, _frame: object) -> None:
        print('\n[Main] Signal received, initiating shutdown...')
        client.signal_stop()

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    print('[Main] Starting client.run()...')
    try:
        await client.run()
    except asyncio.CancelledError:
        pass
    finally:
        # Ensure stop_event is set so game loop thread exits
        client.stop_event.set()


def run() -> None:
    """Entry point for the client."""
    print('[Entry] Client starting...')
    asyncio.run(main())
    print('[Entry] Client exited.')


if __name__ == '__main__':
    run()
