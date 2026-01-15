# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Server networking tests.

Tests the Server class networking layer: client handling, message routing,
and broadcast functionality. Game logic is tested separately.
"""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, patch

import pytest

from rocket_rally.server import Server, run

if TYPE_CHECKING:
    from collections.abc import Generator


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


