# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Client Executable Entry Point."""

from __future__ import annotations

import asyncio
import contextlib
import json
import queue
import threading
from typing import TYPE_CHECKING

from .client_game_logic import GameLogic

if TYPE_CHECKING:
    from asyncio import AbstractEventLoop

    from rocket_rally.message_format import (
        ClientToServerMessage,
        DisconnectedMessage,
        JoinMessage,
        ServerToClientMessage,
    )

SERVER_IP, PORT = '127.0.0.1', 8888


class GameClient:
    """Game client class.

    Threading Architecture (macOS compatibility):
    macOS requires all GUI operations (pygame) to run on the main thread.
    Proposed Solution by Dr. Durkovic:
    - Main thread: Runs the pygame game loop (GUI operations)
    - Secondary thread: Runs asyncio networking (non-blocking I/O)
    The shutdown is coordinated via threading.Event for bidirectional communication.
    See the run() method for the detailed shutdown flow (steps 1-5).

    Attributes:
        server_ip: IP address of the game server.
        port: Port number of the game server.
        receive_queue: Queue for messages received from the server.
        send_queue: Queue for messages to send to the server.
        stop_event: Threading event for shutdown coordination.
        asyncio_loop: The asyncio event loop running in the secondary thread.
    """

    def __init__(self, server_ip: str, port: int) -> None:
        """Initialize the game client.

        Step 1: Create threading.Event for shutdown communication.
        The stop_event handles bidirectional shutdown signaling between
        the pygame loop (main thread) and asyncio networking (secondary thread).

        Args:
            server_ip: IP address of the game server.
            port: Port number of the game server.
        """
        self.server_ip = server_ip
        self.port = port
        # Queues in asyncio are not thread safe (see https://docs.python.org/3/library/asyncio-queue.html)
        # that is why we are using normal queues
        self.receive_queue: queue.Queue[ServerToClientMessage] = queue.Queue()
        self.send_queue: queue.Queue[bytes] = queue.Queue()
        # Step 1: threading.Event for shutdown communication between threads
        # This event signals both threads to stop - can be set by either thread
        self.stop_event = threading.Event()
        # For typing purposes defined here, usually do not use this directly
        # Stattdessen wie unten: self.asyncio_loop = asyncio.new_event_loop()
        self.asyncio_loop: AbstractEventLoop | None = None
        # Asyncio events for interrupt-based signaling (set via call_soon_threadsafe)
        # See: https://stackoverflow.com/questions/66817841/difference-between-asyncio-call-soon-and-call-soon-threadsafe-why-is-call-soon
        self._async_connect_event: asyncio.Event | None = None
        self._async_disconnect_event: asyncio.Event | None = None

    def put_to_send_queue(self, data: ClientToServerMessage) -> None:
        """Put data to the send queue.

        Args:
            data: The message to send to the server.
        """
        # we always add a newline to the message as this signals the end
        msg_json = json.dumps(data) + '\n'
        self.send_queue.put_nowait(msg_json.encode())

    def run_game_loop(self) -> None:
        """Run the game loop on the main thread.

        Step 3: The pygame loop runs on the main thread (required for macOS).
        The loop checks stop_event each frame and exits when it's set.
        The stop_event can be set by:
        - User closing the pygame window (QUIT event)
        - Network error/disconnection (from asyncio thread)
        """
        # we are passing the client into the GameLogic to enable the stop event
        game = GameLogic(client=self)
        game.run_game_loop()

    async def network_receiver(self, reader: asyncio.StreamReader) -> None:
        """Receive messages.

        Args:
            reader: The asyncio stream reader for the server connection.
        """
        try:
            while not self.stop_event.is_set():
                try:
                    # Use wait_for with timeout to periodically check stop_event
                    # this was suggested by AI
                    data = await asyncio.wait_for(reader.readline(), timeout=0.5)
                except TimeoutError:
                    continue
                if not data:
                    # Server closed connection
                    disconnected_msg: DisconnectedMessage = {'type': 'disconnected'}
                    self.receive_queue.put_nowait(disconnected_msg)
                    if self._async_disconnect_event:
                        self._async_disconnect_event.set()
                    break
                try:
                    msg = json.loads(data.decode())
                    self.receive_queue.put_nowait(msg)  # put_nowait is non-blocking
                except json.JSONDecodeError:
                    pass
        except asyncio.CancelledError:
            pass  # Normal cancellation during shutdown
        except ConnectionResetError:
            self.receive_queue.put_nowait({'type': 'disconnected'})
            if self._async_disconnect_event:
                self._async_disconnect_event.set()

    async def network_sender(self, writer: asyncio.StreamWriter) -> None:
        """Whenever the send queue is not empty, send the message.

        Args:
            writer: The asyncio stream writer for the server connection.
        """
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

    async def run_network(self) -> None:
        """Run the networking tasks (runs in secondary thread).

        This now waits for connect_event before attempting connection.
        Supports reconnection: after disconnect, waits for next connect_event.
        """
        # Create asyncio events for this event loop
        self._async_connect_event = asyncio.Event()
        self._async_disconnect_event = asyncio.Event()

        while not self.stop_event.is_set():
            # Wait for connect signal (interrupt-based, no polling)
            await self._async_connect_event.wait()

            if self.stop_event.is_set():
                break

            # Clear events for this connection attempt
            self._async_connect_event.clear()
            self._async_disconnect_event.clear()

            # Attempt connection
            try:
                reader, writer = await asyncio.open_connection(self.server_ip, self.port)
            except (ConnectionRefusedError, OSError):
                print('Could not connect to server.')
                # Send disconnected message to game logic
                disconnected_msg: DisconnectedMessage = {'type': 'disconnected'}
                self.receive_queue.put_nowait(disconnected_msg)
                continue

            # Network tasks
            sender_task = asyncio.create_task(self.network_sender(writer))
            receiver_task = asyncio.create_task(self.network_receiver(reader))

            # Send join message to server to request joining a session
            join_msg: JoinMessage = {'type': 'join'}
            self.put_to_send_queue(join_msg)

            # Wait for disconnect_event or stop_event (interrupt-based)
            await self._async_disconnect_event.wait()

            # Cleanup this connection
            writer.close()
            sender_task.cancel()
            receiver_task.cancel()
            await asyncio.gather(sender_task, receiver_task, return_exceptions=True)
            # suggested by AI
            with contextlib.suppress(Exception):
                await writer.wait_closed()

            # Clear queues for fresh state
            # inspired by: https://stackoverflow.com/questions/6517953/clear-all-items-from-the-queue
            while True:
                try:
                    self.receive_queue.get_nowait()
                except queue.Empty:
                    break
            while True:
                try:
                    self.send_queue.get_nowait()
                except queue.Empty:
                    break

            if not self.stop_event.is_set():
                print('Disconnected from server.')

    def signal_connect(self) -> None:
        """Signal the network thread to connect. Thread-safe."""
        # this was suggested by AI
        if self.asyncio_loop and self._async_connect_event:
            self.asyncio_loop.call_soon_threadsafe(self._async_connect_event.set)

    def signal_disconnect(self) -> None:
        """Signal the network thread to disconnect. Thread-safe."""
        # this was suggested by AI
        if self.asyncio_loop and self._async_disconnect_event:
            self.asyncio_loop.call_soon_threadsafe(self._async_disconnect_event.set)

    def _run_asyncio_thread(self) -> None:
        """Entry point for the asyncio thread.

        Step 2: This method runs in the secondary thread.
        Creates a new asyncio event loop and runs networking until stop_event is set.
        """
        # See this: https://stackoverflow.com/questions/34470856/event-loop-created-by-asyncio-new-event-loop-hangs
        # and this: https://docs.python.org/3/library/asyncio-eventloop.html
        # Create and return a new event loop object
        self.asyncio_loop = asyncio.new_event_loop()
        # Set loop as the current event loop for the current OS thread.
        asyncio.set_event_loop(self.asyncio_loop)
        try:
            # We run this until the Future (aka the run_network function) is done
            # The run_network calls the sender and receiver tasks which run until the stop_event
            self.asyncio_loop.run_until_complete(self.run_network())
        finally:
            self.asyncio_loop.close()

    def run(self) -> None:
        """Run the client with pygame on main thread and asyncio on secondary thread.

        See the Issue #24 for more details:
        Step 1: threading.Event (stop_event) is created in __init__ for shutdown
                communication between the pygame loop and asyncio in both directions.

        Step 2: Immediately start a second thread for asyncio using the threading
                module. The stop_event is accessible via self.

        Step 3: On the main thread, run the pygame loop. The loop exits when
                stop_event is set (by user quit or network error).

        Step 4: After the pygame loop ends, signal shutdown to asyncio if it
                hasn't already been signaled (stop_event.set()).

        Step 5: Call thread.join() to wait for the asyncio thread to finish cleanly.
        """
        # Step 2: Start asyncio networking in a secondary thread
        # See: https://stackoverflow.com/questions/2905965/creating-threads-in-python
        # The deamon thread will (force) exit when the main thread (pygame) exits
        # See: https://docs.python.org/3/library/threading.html#threading.Thread.daemon
        network_thread = threading.Thread(target=self._run_asyncio_thread, daemon=True)
        # the start() call returns immediately, it doesn't wait for that thread to finish
        network_thread.start()

        # Step 3: Run pygame game loop on main thread (required for macOS)
        try:
            self.run_game_loop()
        finally:
            # Step 4: Signal asyncio thread to stop if it hasn't already
            self.stop_event.set()
            self.signal_connect()  # Unblock if waiting for connect
            self.signal_disconnect()  # Unblock if waiting for disconnect

        # Step 5: Wait for asyncio thread to finish cleanly
        network_thread.join(timeout=2.0)
        print('Client shutdown gracefully.')


def run() -> None:
    """Entry point for the client."""
    # to wrap within Contextlib suppress was suggested by AI
    with contextlib.suppress(KeyboardInterrupt):
        client = GameClient(SERVER_IP, PORT)
        client.run()


if __name__ == '__main__':
    run()
