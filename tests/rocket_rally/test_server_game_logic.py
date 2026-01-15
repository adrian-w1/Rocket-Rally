# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Server game logic tests.

Tests the ServerGameLogic state machine: state transitions, unexpected messages,
broadcast functionality, and edge cases. All networking and pygame are mocked.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest

from rocket_rally.server import Server
from rocket_rally.server_game_logic import (
    GameSession,
    ServerGameLogic,
    SessionState,
)

if TYPE_CHECKING:
    import asyncio
    from collections.abc import Generator


@pytest.fixture
def server() -> Generator[Server, None, None]:
    """Create a fresh Server instance with mocked PlayingGame."""
    with patch('rocket_rally.server_game_logic.PlayingGame'):
        yield Server()


@pytest.fixture
def logic(server: Server) -> ServerGameLogic:
    """Get the ServerGameLogic from the server."""
    return server.game_logic


@pytest.fixture
def session() -> Generator[GameSession, None, None]:
    """Create a GameSession with mocked PlayingGame."""
    with patch('rocket_rally.server_game_logic.PlayingGame'):
        yield GameSession(session_id=1)


