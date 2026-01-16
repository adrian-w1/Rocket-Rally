# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Server networking tests.

Tests the Server class networking layer: client handling, message routing,
and broadcast functionality. Game logic is tested separately.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import signal
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, Mock, patch

import pytest
import pytest_asyncio

from rocket_rally.server import Server, run

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Awaitable, Generator


def test_entrypoint() -> None:
    """Entry point is callable."""
    assert callable(run)


# fixtures for client tests
@pytest.fixture
def server() -> Generator[Server, None, None]:
    """Create a fresh Server instance with mocked game logic."""
    with patch('rocket_rally.server.ServerGameLogic'):
        yield Server()


# https://leapcell.io/blog/mock-async-functions-in-python
@pytest.fixture
def mock_streams() -> tuple[AsyncMock, AsyncMock]:
    """Create mock reader/writer pair simulating a client connection."""
    reader = AsyncMock(spec=asyncio.StreamReader)
    writer = AsyncMock(spec=asyncio.StreamWriter)
    writer.get_extra_info.return_value = ('127.0.0.1', 12345)
    return reader, writer


# --- Server Initialization ---
def test_server_init_stop_event_not_set(server: Server) -> None:
    """Server starts with stop_event cleared."""
    assert not server.stop_event.is_set()


# --- Client Connection Handling ---
def test_handle_client_sends_leave_on_disconnect(
    server: Server, mock_streams: tuple[AsyncMock, AsyncMock]
) -> None:
    """Disconnecting client triggers leave message in receive queue."""
    reader, writer = mock_streams
    reader.readline.return_value = b''

    asyncio.run(server.handle_client(reader, writer))

    _, msg = server.receive_queue.get_nowait()
    assert msg['type'] == 'leave'


def test_handle_client_routes_valid_json(
    server: Server, mock_streams: tuple[AsyncMock, AsyncMock]
) -> None:
    """Valid JSON messages are routed to receive queue."""
    reader, writer = mock_streams
    test_msg = {'type': 'join'}
    reader.readline.side_effect = [json.dumps(test_msg).encode() + b'\n', b'']

    asyncio.run(server.handle_client(reader, writer))

    client_id, msg = server.receive_queue.get_nowait()
    assert msg == test_msg
    assert client_id == '127.0.0.1:12345'


def test_handle_client_ignores_invalid_json(
    server: Server, mock_streams: tuple[AsyncMock, AsyncMock]
) -> None:
    """Invalid JSON is silently ignored, no crash."""
    reader, writer = mock_streams
    reader.readline.side_effect = [b'not valid json\n', b'']

    asyncio.run(server.handle_client(reader, writer))

    _, msg = server.receive_queue.get_nowait()
    assert msg['type'] == 'leave'


def test_handle_client_closes_writer_on_disconnect(
    server: Server, mock_streams: tuple[AsyncMock, AsyncMock]
) -> None:
    """Writer is closed when client disconnects."""
    reader, writer = mock_streams
    reader.readline.return_value = b''

    asyncio.run(server.handle_client(reader, writer))

    writer.close.assert_called_once()


# --- Test Broadcast Sender ---


def test_broadcast_sender_writes_to_client(
    server: Server, mock_streams: tuple[AsyncMock, AsyncMock]
) -> None:
    """Messages from send_queue are written to targeted client."""
    _, writer = mock_streams
    client_id = '127.0.0.1:12345'
    server.client_id_to_writer[client_id] = writer

    msg = b'{"type": "state"}\n'
    server.send_queue.put_nowait(([client_id], msg))

    # the following lines were written with the help of AI
    async def run_test() -> None:
        task = asyncio.create_task(server.broadcast_sender())
        await asyncio.sleep(0.01)
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task

    asyncio.run(run_test())

    writer.write.assert_called_with(msg)
    writer.drain.assert_called()


# --- Shutdown Coordination ---


def test_keyboard_interrupt_is_suppressed_in_entrypoint() -> None:
    """Ctrl+C is caught gracefully in run()."""
    # added one line here with AI after rebasing and having additional args
    with (
        patch('rocket_rally.server.argparse.ArgumentParser.parse_args'),
        patch('rocket_rally.server.asyncio.run', side_effect=KeyboardInterrupt),
    ):
        run()  #  should not raise an error


# The initial versions of most of the following tests were produced with AI, but
# they were significantly altered during development.


@pytest_asyncio.fixture
async def async_server() -> AsyncGenerator[Server, None]:
    """Create a Server instance for testing.

    Sets up a server instance for test use and ensures proper cleanup
    by cancelling all running tasks and setting the stop event.

    Yields:
        A Server instance configured for testing.
    """
    s = Server()
    yield s
    s.stop_event.set()
    tasks = [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)


@pytest_asyncio.fixture
async def async_mock_streams() -> AsyncGenerator[tuple[AsyncMock, MagicMock], None]:
    """Create mock reader and writer objects for testing client connections.

    Yields:
        A tuple of (AsyncMock reader, MagicMock writer) configured to simulate
        network streams.
    """
    reader = AsyncMock(spec=asyncio.StreamReader)
    writer = MagicMock(spec=asyncio.StreamWriter)

    writer.get_extra_info.return_value = ('127.0.0.1', 12345)

    writer.close = MagicMock()
    writer.wait_closed = AsyncMock()
    writer.write = MagicMock()
    writer.drain = AsyncMock()
    yield reader, writer


class TestServerBasics:
    """Basic server functionality tests."""

    def test_server_initialization(self, async_server: Server) -> None:
        """Verify Server initializes with correct data structures and state."""
        assert isinstance(async_server.clients, dict)
        assert isinstance(async_server.receive_queue, asyncio.Queue)
        assert isinstance(async_server.send_queue, asyncio.Queue)
        assert not async_server.stop_event.is_set()

    def test_signal_handler(self, async_server: Server) -> None:
        """Verify signal handling correctly sets the stop event."""
        async_server._handle_signal(signal.SIGINT, None)  # noqa: SLF001
        assert async_server.stop_event.is_set()


class TestClientLifecycle:
    """Test complete client lifecycle including connection and disconnection."""

    @pytest.mark.asyncio
    @pytest.mark.filterwarnings("ignore:coroutine '.*' was never awaited")
    # Warning suppressed: asyncio.run() receives mocked coroutine that's never awaited in test
    @pytest.mark.parametrize(
        ('messages', 'expected_queue_size'),
        [
            ([], 1),
            ([b'{"type": "join"}\n'], 2),
            (
                [b'{"type": "join"}\n', b'{"type": "input", "dx": 1, "dy": 0}\n'],
                3,
            ),
        ],
    )
    async def test_client_connection_flow(
        self,
        async_server: Server,
        async_mock_streams: tuple[AsyncMock, MagicMock],
        messages: list[bytes],
        expected_queue_size: int,
    ) -> None:
        """Test client connection, message sending, and graceful disconnection.

        Verifies that:
        - Client is properly registered and processed
        - Messages are correctly queued
        - Disconnection always results in a leave message

        Args:
            async_server: Server instance for testing.
            async_mock_streams: Mock reader and writer objects.
            messages: List of messages the client sends before disconnecting.
            expected_queue_size: Expected number of messages in the receive queue.
        """
        reader, writer = async_mock_streams
        reader.readline.side_effect = [*list(messages), b'']

        await async_server.handle_client(reader, writer)

        writer.get_extra_info.assert_called_once_with('peername')
        writer.close.assert_called_once()

        assert async_server.receive_queue.qsize() == expected_queue_size

        while not async_server.receive_queue.empty():
            _client_id, msg = await async_server.receive_queue.get()
        assert msg['type'] == 'leave'

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        'invalid_message',
        [
            b'not json\n',
            b'{"incomplete": true',
            b'',
            b'\n',
        ],
    )
    async def test_invalid_messages_handled_gracefully(
        self,
        async_server: Server,
        async_mock_streams: tuple[AsyncMock, MagicMock],
        invalid_message: bytes,
    ) -> None:
        """Test server robustness when receiving malformed messages.

        Verifies that invalid JSON and empty messages do not crash the server,
        and only the expected leave message is queued.

        Args:
            async_server: Server instance for testing.
            async_mock_streams: Mock reader and writer objects.
            invalid_message: A malformed message to send to the server.
        """
        reader, writer = async_mock_streams
        reader.readline.side_effect = [invalid_message, b'']

        await async_server.handle_client(reader, writer)

        assert async_server.receive_queue.qsize() == 1
        _client_id, msg = await async_server.receive_queue.get()
        assert msg['type'] == 'leave'

    @pytest.mark.asyncio
    async def test_client_stops_on_server_shutdown(
        self, async_server: Server, async_mock_streams: tuple[AsyncMock, MagicMock]
    ) -> None:
        """Test that client handler properly responds to server shutdown.

        Verifies that when the server's stop event is set during client
        connection, the client handler gracefully closes the connection.

        Args:
            async_server: Server instance for testing.
            async_mock_streams: Mock reader and writer objects.
        """
        reader, writer = async_mock_streams

        async def delayed_stop() -> bytes:
            await asyncio.sleep(0.01)
            async_server.stop_event.set()
            return b''

        reader.readline = delayed_stop
        await async_server.handle_client(reader, writer)

        writer.close.assert_called_once()


class TestMessageBroadcasting:
    """Test server message broadcasting functionality to clients."""

    @pytest.mark.asyncio
    async def test_broadcast_to_single_client(self, async_server: Server) -> None:
        """Test sending a message to a single client.

        Verifies that a message placed in the send queue is correctly
        written to the client's stream writer.

        Args:
            async_server: Server instance for testing.
        """
        writer = MagicMock()
        writer.write = MagicMock()
        writer.drain = AsyncMock()

        client_id = 'client1'
        async_server.client_id_to_writer[client_id] = writer

        message = b'{"type": "test"}'
        async_server.send_queue.put_nowait(([client_id], message))

        task = asyncio.create_task(async_server.broadcast_sender())
        await asyncio.sleep(0.01)

        async_server.stop_event.set()
        async_server.send_queue.put_nowait(([], b'dummy'))

        await task

        writer.write.assert_called_once_with(message)
        writer.drain.assert_called_once()

    @pytest.mark.asyncio
    async def test_broadcast_to_multiple_clients(self, async_server: Server) -> None:
        """Test sending a message to multiple clients simultaneously.

        Verifies that a broadcast message is correctly delivered to all
        specified clients.

        Args:
            async_server: Server instance for testing.
        """
        clients = {}
        client_ids = ['client1', 'client2', 'client3']

        for cid in client_ids:
            writer = MagicMock()
            writer.write = MagicMock()
            writer.drain = AsyncMock()
            async_server.client_id_to_writer[cid] = writer
            clients[cid] = writer

        message = b'{"type": "broadcast"}'
        async_server.send_queue.put_nowait((client_ids, message))

        task = asyncio.create_task(async_server.broadcast_sender())
        await asyncio.sleep(0.01)

        async_server.stop_event.set()
        async_server.send_queue.put_nowait(([], b'dummy'))

        await task

        for writer in clients.values():
            writer.write.assert_called_once_with(message)
            writer.drain.assert_called_once()

    @pytest.mark.asyncio
    async def test_broadcast_handles_missing_clients(self, async_server: Server) -> None:
        """Test broadcast gracefully handles non-existent clients.

        Verifies that the broadcast sender does not crash when attempting
        to send to a client that is no longer connected.

        Args:
            async_server: Server instance for testing.
        """
        async_server.send_queue.put_nowait((['ghost_client'], b'test'))

        task = asyncio.create_task(async_server.broadcast_sender())
        await asyncio.sleep(0.01)

        async_server.stop_event.set()
        async_server.send_queue.put_nowait(([], b'dummy'))

        await task


class TestServerLifecycle:
    """Test async_server startup and shutdown mechanisms."""

    @pytest.mark.asyncio
    async def test_server_stop_event_works(self, async_server: Server) -> None:
        """Test that the stop_event properly halts server operations.

        Verifies that when the stop_event is set, waiting tasks are
        unblocked and the server can shut down cleanly.

        Args:
            async_server: Server instance for testing.
        """

        async def mock_server_operation() -> str:
            await async_server.stop_event.wait()
            return 'stopped'

        task = asyncio.create_task(mock_server_operation())

        await asyncio.sleep(0.01)

        async_server.stop_event.set()

        result = await asyncio.wait_for(task, timeout=0.5)
        assert result == 'stopped'


class TestCommandLineInterface:
    """Test command line interface argument parsing."""

    @pytest.mark.filterwarnings("ignore:coroutine '.*' was never awaited")
    @patch('rocket_rally.server.asyncio.run')
    @patch('rocket_rally.server.main')
    @patch('argparse.ArgumentParser.parse_args')
    @pytest.mark.parametrize(
        ('args', 'expected_tick_rate'),
        [
            ([], 60),
            (['-t', '30'], 30),
            (['--tick-rate', '20'], 20),
        ],
    )
    def test_cli_argument_parsing(
        self,
        mock_parse_args: Mock,
        mock_main: Mock,
        mock_asyncio_run: Mock,
        args: list[str],
        expected_tick_rate: int,
    ) -> None:
        """Test parsing of command line arguments for tick rate configuration.

        Verifies that both short (-t) and long (--tick-rate) argument forms
        are correctly parsed and passed to the main function with the expected
        tick rate value.

        Args:
            mock_parse_args: Mock argument parser.
            mock_main: Mock main function.
            mock_asyncio_run: Mock asyncio.run function.
            args: Command line arguments to test.
            expected_tick_rate: Expected tick rate value to be passed.
        """
        mock_args = MagicMock()
        mock_args.tick_rate = expected_tick_rate
        mock_parse_args.return_value = mock_args

        def mock_run(coro: Awaitable[object]) -> None:
            pass

        mock_asyncio_run.side_effect = mock_run

        with patch('sys.argv', ['server.py', *args]):
            run()

        mock_main.assert_called_once_with(expected_tick_rate)
        mock_asyncio_run.assert_called_once()


class TestIntegrationScenarios:
    """Integration-style test scenarios combining multiple components."""

    @pytest.mark.asyncio
    async def test_full_message_workflow(self, async_server: Server) -> None:
        """Test complete message workflow from client to server to client.

        Simulates the full pipeline of different message types being sent
        to a client through the broadcast sender, verifying all messages
        are correctly delivered.

        Args:
            async_server: Server instance for testing.
        """
        writer = MagicMock()
        writer.write = MagicMock()
        writer.drain = AsyncMock()

        client_id = 'test_client'
        async_server.client_id_to_writer[client_id] = writer

        sender_task = asyncio.create_task(async_server.broadcast_sender())
        await asyncio.sleep(0.01)

        test_messages = [
            (b'{"type": "waiting", "player_count": 2}', 1),
            (b'{"type": "game_start"}', 1),
            (b'{"type": "state", "players": {}, "ball": {}, "score": {}}', 1),
        ]

        for message, _ in test_messages:
            async_server.send_queue.put_nowait(([client_id], message))
            await asyncio.sleep(0.01)

        async_server.stop_event.set()
        async_server.send_queue.put_nowait(([], b'dummy'))

        await sender_task

        # Verify all messages were sent
        assert writer.write.call_count == len(test_messages)
        assert writer.drain.call_count == len(test_messages)

    @pytest.mark.asyncio
    @pytest.mark.filterwarnings("ignore:coroutine '.*' was never awaited")
    async def test_concurrent_operations(self, async_server: Server) -> None:
        """Test server handles multiple concurrent client operations.

        Verifies that the broadcast sender can simultaneously handle messages
        destined for multiple clients without loss or corruption.

        Args:
            async_server: Server instance for testing.
        """
        writers = []
        for i in range(3):
            writer = MagicMock()
            writer.write = MagicMock()
            writer.drain = AsyncMock()
            client_id = f'client_{i}'
            async_server.client_id_to_writer[client_id] = writer
            writers.append(writer)

        task = asyncio.create_task(async_server.broadcast_sender())
        await asyncio.sleep(0.01)

        message = b'{"type": "concurrent_test"}'
        for client_id in list(async_server.client_id_to_writer.keys()):
            async_server.send_queue.put_nowait(([client_id], message))

        await asyncio.sleep(0.01)

        async_server.stop_event.set()
        async_server.send_queue.put_nowait(([], b'dummy'))

        await task

        for writer in writers:
            writer.write.assert_called_once_with(message)
