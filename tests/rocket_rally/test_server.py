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
from unittest.mock import AsyncMock, MagicMock, patch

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


@pytest.fixture
def mock_streams() -> tuple[AsyncMock, MagicMock]:
    """Create mock reader/writer pair simulating a client connection."""
    reader = AsyncMock(spec=asyncio.StreamReader)
    writer = MagicMock(spec=asyncio.StreamWriter)
    writer.get_extra_info.return_value = ('127.0.0.1', 12345)
    writer.wait_closed = AsyncMock()
    return reader, writer


