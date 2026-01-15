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


# --- Test GameSession Player Management ---


def test_session_add_players_sequential_ids(session: GameSession) -> None:
    """Players get p1-p4 in order and session tracks fullness correctly."""
    ids = [session.add_player(f'c{i}') for i in range(4)]
    assert ids == ['p1', 'p2', 'p3', 'p4']
    assert session.is_full()
    assert session.player_count() == 4

    with pytest.raises(ValueError, match='full'):
        session.add_player('c4')


def test_session_remove_frees_slot(session: GameSession) -> None:
    """Removed player's slot can be reused by new player."""
    session.add_player('c0')
    session.add_player('c1')
    session.remove_player('c0')
    assert session.add_player('c2') == 'p1'  # freed slot


def test_session_duplicate_and_unknown_raises(session: GameSession) -> None:
    """Adding duplicate or removing unknown client raises."""
    session.add_player('c0')
    with pytest.raises(ValueError, match='already'):
        session.add_player('c0')
    with pytest.raises(ValueError, match='not in'):
        session.remove_player('c1')

