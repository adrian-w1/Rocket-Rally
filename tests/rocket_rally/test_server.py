# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Server Executable Tests."""

from __future__ import annotations

import asyncio
import signal
from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio

from rocket_rally.server import Server, run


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
    @pytest.mark.parametrize(  # type: ignore[misc]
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
    @pytest.mark.parametrize(  # type: ignore[misc]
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
