# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Server Executable Tests."""

from __future__ import annotations

import asyncio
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


class TestServerInitialization:
    """Test Server class initialization."""

    def test_server_init(self, server: Server) -> None:
        """Test that Server initializes with correct attributes."""
        assert isinstance(server.clients, dict)
        assert isinstance(server.client_id_to_writer, dict)
        assert isinstance(server.receive_queue, asyncio.Queue)
        assert isinstance(server.send_queue, asyncio.Queue)
        assert isinstance(server.stop_event, asyncio.Event)
        assert hasattr(server, 'game_logic')
        assert not server.stop_event.is_set()
        assert len(server.clients) == 0
        assert len(server.client_id_to_writer) == 0


class TestClientConnectionHandling:
    """Test client connection handling."""

    @pytest.mark.asyncio
    async def test_handle_client_registration(
        self, server: Server, mock_streams: tuple[AsyncMock, MagicMock]
    ) -> None:
        """Test client connection and registration.

        Verify client was processed. Client should be cleaned up after disconnecting.
        """
        reader, writer = mock_streams
        reader.readline.return_value = b''
        await server.handle_client(reader, writer)

        writer.get_extra_info.assert_called_once_with('peername')
        writer.close.assert_called_once()

    @pytest.mark.asyncio
    async def test_handle_client_with_join_message(
        self, server: Server, mock_streams: tuple[AsyncMock, MagicMock]
    ) -> None:
        """Test client connection with a join message.

        Send a join message then disconnect. Verify client was processed and join message was queued.
        """
        reader, writer = mock_streams

        reader.readline.side_effect = [b'{"type": "join"}\n', b'']

        await server.handle_client(reader, writer)

        writer.get_extra_info.assert_called_once_with('peername')
        writer.close.assert_called_once()

        assert not server.receive_queue.empty()
        client_id, msg = await server.receive_queue.get()
        assert msg['type'] == 'join'
        assert client_id == '127.0.0.1:12345'

    @pytest.mark.asyncio
    async def test_handle_client_disconnect_cleanup(
        self, server: Server, mock_streams: tuple[AsyncMock, MagicMock]
    ) -> None:
        """Test client disconnect cleanup.

        Immediately disconnect then verify client was cleaned up.
        """
        reader, writer = mock_streams
        reader.readline.return_value = b''

        await server.handle_client(reader, writer)

        assert len(server.clients) == 0
        assert len(server.client_id_to_writer) == 0
        writer.close.assert_called_once()

    @pytest.mark.asyncio
    async def test_handle_client_leave_message_on_disconnect(
        self, server: Server, mock_streams: tuple[AsyncMock, MagicMock]
    ) -> None:
        """Test that leave message is generated on disconnect.

        Immediate disconnect. Verify leave message was queued.
        """
        reader, writer = mock_streams
        reader.readline.return_value = b''

        await server.handle_client(reader, writer)

        assert not server.receive_queue.empty()
        client_id, msg = await server.receive_queue.get()
        assert msg['type'] == 'leave'
        assert client_id == '127.0.0.1:12345'

    @pytest.mark.asyncio
    async def test_handle_client_stop_event(
        self, server: Server, mock_streams: tuple[AsyncMock, MagicMock]
    ) -> None:
        """Test that client stops when stop_event is set.

        Set stop_event before starting. Then run handle_client. Should exit immediately due
        to stop_event.
        """
        reader, writer = mock_streams

        server.stop_event.set()
        await server.handle_client(reader, writer)
        writer.close.assert_called_once()
