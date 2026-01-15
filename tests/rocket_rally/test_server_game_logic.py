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


# --- State Machine: Full Flow ---


def test_state_machine_full_flow(logic: ServerGameLogic, server: Server) -> None:
    """Test normal flow: WAITING -> TEAM_SELECTION -> PLAYING -> leave ends."""
    q = server.receive_queue

    # WAITING: 3 players join, still waiting
    for i in range(3):
        q.put_nowait((f'c{i}', {'type': 'join'}))
    logic.process_updates()
    session = logic.client_to_session['c0']
    assert session.state == SessionState.WAITING_FOR_PLAYERS
    assert session.player_count() == 3

    # 4th player triggers TEAM_SELECTION
    q.put_nowait(('c3', {'type': 'join'}))
    logic.process_updates()
    assert session.state == SessionState.TEAM_SELECTION  # type: ignore[comparison-overlap]
    assert len(session.team_selections) == 4

    # Select teams (2v2) and confirm - last confirm triggers PLAYING
    teams = ['left', 'left', 'right', 'right']
    for i, team in enumerate(teams):
        q.put_nowait((f'c{i}', {'type': 'team_select', 'team': team}))
    for i in range(4):
        q.put_nowait((f'c{i}', {'type': 'team_confirm'}))
    # We need to mock update_session to avoid physics errors
    with patch.object(logic, 'update_session'):
        logic.process_updates()

    assert session.state == SessionState.PLAYING

    # Leave during PLAYING ends game
    q.put_nowait(('c0', {'type': 'leave'}))
    with patch.object(logic, 'update_session'):
        logic.process_updates()
    assert session.state == SessionState.GAME_OVER
    assert session not in logic.sessions




