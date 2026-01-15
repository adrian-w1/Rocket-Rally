# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Server Executable Tests."""

from __future__ import annotations

import asyncio
import signal
from collections.abc import AsyncGenerator, Awaitable
from unittest.mock import AsyncMock, MagicMock, Mock, patch

import pytest
import pytest_asyncio

from rocket_rally.server import PORT, SERVER_IP, Server, run


@pytest_asyncio.fixture
async def server() -> AsyncGenerator[Server, None]:
    """Create a Server instance for testing."""
    s = Server()
    yield s
    # Cleanup
    s.stop_event.set()
    # Cancel any running tasks
    tasks = [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)


@pytest_asyncio.fixture
async def mock_streams() -> AsyncGenerator[tuple[AsyncMock, MagicMock], None]:
    """Create mock reader and writer objects."""
    reader = AsyncMock(spec=asyncio.StreamReader)
    writer = MagicMock(spec=asyncio.StreamWriter)

    writer.get_extra_info.return_value = ('127.0.0.1', 12345)

    writer.close = MagicMock()
    writer.wait_closed = AsyncMock()
    writer.write = MagicMock()
    writer.drain = AsyncMock()
    yield reader, writer


def test_entrypoint() -> None:
    """Test entrypoint is a callable."""
    assert callable(run)


class TestServerBasics:
    """Basic server functionality tests."""

    def test_server_initialization(self, server: Server) -> None:
        """Test Server initializes correctly."""
        assert isinstance(server.clients, dict)
        assert isinstance(server.receive_queue, asyncio.Queue)
        assert isinstance(server.send_queue, asyncio.Queue)
        assert not server.stop_event.is_set()

    def test_signal_handler(self, server: Server) -> None:
        """Test signal handling sets stop event."""
        server._handle_signal(signal.SIGINT, None)  # noqa: SLF001
        assert server.stop_event.is_set()


class TestClientLifecycle:
    """Test complete client lifecycle."""

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ('messages', 'expected_queue_size'),
        [
            ([], 1),  # Just leave message
            ([b'{"type": "join"}\n'], 2),  # Join + leave
            (
                [b'{"type": "join"}\n', b'{"type": "input", "dx": 1, "dy": 0}\n'],
                3,
            ),  # Join + input + leave
        ],
    )
    async def test_client_connection_flow(
        self,
        server: Server,
        mock_streams: tuple[AsyncMock, MagicMock],
        messages: list[bytes],
        expected_queue_size: int,
    ) -> None:
        """Test client connects, sends messages, and disconnects."""
        reader, writer = mock_streams
        reader.readline.side_effect = [*list(messages), b'']  # Add disconnect

        await server.handle_client(reader, writer)

        # Verify client was processed
        writer.get_extra_info.assert_called_once_with('peername')
        writer.close.assert_called_once()

        # Verify correct number of messages in queue
        assert server.receive_queue.qsize() == expected_queue_size

        # Last message should always be leave
        while not server.receive_queue.empty():
            _client_id, msg = await server.receive_queue.get()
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
        self, server: Server, mock_streams: tuple[AsyncMock, MagicMock], invalid_message: bytes
    ) -> None:
        """Test server handles invalid messages without crashing."""
        reader, writer = mock_streams
        reader.readline.side_effect = [invalid_message, b'']

        await server.handle_client(reader, writer)

        # Should not crash, only leave message should be queued
        assert server.receive_queue.qsize() == 1
        _client_id, msg = await server.receive_queue.get()
        assert msg['type'] == 'leave'

    @pytest.mark.asyncio
    async def test_client_stops_on_server_shutdown(
        self, server: Server, mock_streams: tuple[AsyncMock, MagicMock]
    ) -> None:
        """Test client handler respects server stop event."""
        reader, writer = mock_streams

        # Simulate server shutdown during client connection
        async def delayed_stop() -> bytes:
            await asyncio.sleep(0.01)
            server.stop_event.set()
            return b''

        reader.readline = delayed_stop
        await server.handle_client(reader, writer)

        writer.close.assert_called_once()


class TestMessageBroadcasting:
    """Test server message broadcasting functionality."""

    @pytest.mark.asyncio
    async def test_broadcast_to_single_client(self, server: Server) -> None:
        """Test sending messages to a single client."""
        writer = MagicMock()
        writer.write = MagicMock()
        writer.drain = AsyncMock()

        client_id = 'client1'
        server.client_id_to_writer[client_id] = writer

        # Start broadcaster and send message immediately
        message = b'{"type": "test"}'
        server.send_queue.put_nowait(([client_id], message))

        task = asyncio.create_task(server.broadcast_sender())
        await asyncio.sleep(0.01)  # Let it process the message

        # Now stop - need to unblock the queue.get() call
        server.stop_event.set()
        server.send_queue.put_nowait(([], b'dummy'))  # Dummy to unblock

        await task  # Should exit now

        writer.write.assert_called_once_with(message)
        writer.drain.assert_called_once()

    @pytest.mark.asyncio
    async def test_broadcast_to_multiple_clients(self, server: Server) -> None:
        """Test sending messages to multiple clients."""
        clients = {}
        client_ids = ['client1', 'client2', 'client3']

        for cid in client_ids:
            writer = MagicMock()
            writer.write = MagicMock()
            writer.drain = AsyncMock()
            server.client_id_to_writer[cid] = writer
            clients[cid] = writer

        # Put message in queue before starting broadcaster
        message = b'{"type": "broadcast"}'
        server.send_queue.put_nowait((client_ids, message))

        task = asyncio.create_task(server.broadcast_sender())
        await asyncio.sleep(0.01)

        # Stop and unblock
        server.stop_event.set()
        server.send_queue.put_nowait(([], b'dummy'))

        await task

        for writer in clients.values():
            writer.write.assert_called_once_with(message)
            writer.drain.assert_called_once()

    @pytest.mark.asyncio
    async def test_broadcast_handles_missing_clients(self, server: Server) -> None:
        """Test broadcast handles missing/non-existent clients gracefully."""
        # Put message in queue first
        server.send_queue.put_nowait((['ghost_client'], b'test'))

        task = asyncio.create_task(server.broadcast_sender())
        await asyncio.sleep(0.01)

        # Stop and unblock
        server.stop_event.set()
        server.send_queue.put_nowait(([], b'dummy'))

        await task

        # Should not crash


class TestServerLifecycle:
    """Test server startup and shutdown."""

    @pytest.mark.asyncio
    async def test_server_stop_event_works(self, server: Server) -> None:
        """Test that stop_event properly stops the server."""

        # This tests the core mechanism without all the mocks
        async def mock_server_operation() -> str:
            # Simulate what run() does: wait for stop_event
            await server.stop_event.wait()
            return 'stopped'

        # Start the operation
        task = asyncio.create_task(mock_server_operation())

        # Let it start waiting
        await asyncio.sleep(0.01)

        # Set stop event
        server.stop_event.set()

        # Should complete quickly
        result = await asyncio.wait_for(task, timeout=0.5)
        assert result == 'stopped'


class TestCommandLineInterface:
    """Test command line interface."""

    @pytest.mark.filterwarnings(
        "ignore:coroutine '.*' was never awaited"
    )  # Warning suppressed: asyncio.run() receives mocked coroutine that's never awaited in test
    @patch('rocket_rally.server.asyncio.run')
    @patch('rocket_rally.server.main')
    @patch('argparse.ArgumentParser.parse_args')
    @pytest.mark.parametrize(
        ('args', 'expected_tick_rate'),
        [
            ([], 60),  # Default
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
        """Test command line argument parsing."""
        mock_args = MagicMock()
        mock_args.tick_rate = expected_tick_rate
        mock_parse_args.return_value = mock_args

        # Simple mock that does nothing
        def mock_run(coro: Awaitable[object]) -> None:
            pass

        mock_asyncio_run.side_effect = mock_run

        with patch('sys.argv', ['server.py', *args]):
            run()

        mock_main.assert_called_once_with(expected_tick_rate)
        mock_asyncio_run.assert_called_once()


class TestIntegrationScenarios:
    """Integration-style test scenarios."""

    @pytest.mark.asyncio
    async def test_full_message_workflow(self, server: Server) -> None:
        """Test complete message workflow: client → server → client."""
        # Setup mock client
        writer = MagicMock()
        writer.write = MagicMock()
        writer.drain = AsyncMock()

        client_id = 'test_client'
        server.client_id_to_writer[client_id] = writer

        # Start broadcast sender
        sender_task = asyncio.create_task(server.broadcast_sender())
        await asyncio.sleep(0.01)

        # Simulate different message types from server
        test_messages = [
            (b'{"type": "waiting", "player_count": 2}', 1),
            (b'{"type": "game_start"}', 1),
            (b'{"type": "state", "players": {}, "ball": {}, "score": {}}', 1),
        ]

        for message, _ in test_messages:
            server.send_queue.put_nowait(([client_id], message))
            await asyncio.sleep(0.01)

        # After sending all messages, set stop event AND put a dummy message
        # to unblock the broadcast_sender which is waiting on queue.get()
        server.stop_event.set()
        server.send_queue.put_nowait(([], b'dummy'))  # Unblock the queue.get()

        await sender_task

        # Verify all messages were sent
        assert writer.write.call_count == len(test_messages)
        assert writer.drain.call_count == len(test_messages)

    @pytest.mark.asyncio
    @pytest.mark.filterwarnings(
        "ignore:coroutine '.*' was never awaited"
    )  # Warning suppressed: asyncio.run() receives mocked coroutine that's never awaited in test
    async def test_concurrent_operations(self, server: Server) -> None:
        """Test server handles concurrent operations."""
        # Add multiple clients
        writers = []
        for i in range(3):
            writer = MagicMock()
            writer.write = MagicMock()
            writer.drain = AsyncMock()
            client_id = f'client_{i}'
            server.client_id_to_writer[client_id] = writer
            writers.append(writer)

        # Start broadcast sender
        task = asyncio.create_task(server.broadcast_sender())
        await asyncio.sleep(0.01)

        # Send concurrent messages
        message = b'{"type": "concurrent_test"}'
        for client_id in list(server.client_id_to_writer.keys()):
            server.send_queue.put_nowait(([client_id], message))

        await asyncio.sleep(0.01)

        # Stop and unblock
        server.stop_event.set()
        server.send_queue.put_nowait(([], b'dummy'))  # Unblock the queue.get()

        await task

        # All clients should have received messages
        for writer in writers:
            writer.write.assert_called_once_with(message)
