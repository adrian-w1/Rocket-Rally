# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Server game logic tests.

Tests the ServerGameLogic state machine: state transitions, unexpected messages,
broadcast functionality, and edge cases. All networking and pygame are mocked.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Literal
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


# --- Helpers ---


def join_four_players(logic: ServerGameLogic, server: Server) -> GameSession:
    """Join 4 players to create a full session in TEAM_SELECTION state."""
    q = server.receive_queue
    for i in range(4):
        q.put_nowait((f'c{i}', {'type': 'join'}))
    logic.process_updates()
    return logic.client_to_session['c0']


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
    teams: list[Literal['left', 'right']] = ['left', 'left', 'right', 'right']
    # https://stackoverflow.com/questions/522563/how-can-i-access-the-index-value-in-a-for-loop
    for i, team in enumerate(teams):
        q.put_nowait((f'c{i}', {'type': 'team_select', 'team': team}))
    for i in range(3):
        q.put_nowait((f'c{i}', {'type': 'team_confirm'}))
    # check that after only three confirms, we are still in the team selection state
    assert session.state == SessionState.TEAM_SELECTION
    with patch.object(logic, 'update_session'):
        logic.process_updates()
    # confirm the last player
    q.put_nowait(('c3', {'type': 'team_confirm'}))
    with patch.object(logic, 'update_session'):
        logic.process_updates()
    # assert we are in playing state now after everyone confirmed teams
    assert session.state == SessionState.PLAYING

    # If one player leaves, the session should be ended (-> GAME_OVER)
    q.put_nowait(('c0', {'type': 'leave'}))
    with patch.object(logic, 'update_session'):
        logic.process_updates()
    assert session.state == SessionState.GAME_OVER
    assert session not in logic.sessions


def test_invalid_teams_resets_confirmations(
    logic: ServerGameLogic, server: Server
) -> None:
    """Invalid team distribution (3v1) resets all confirmations."""
    session = join_four_players(logic, server)
    q = server.receive_queue

    # 3v1 setup
    teams: list[Literal['left', 'right']] = ['left', 'left', 'left', 'right']
    for i, team in enumerate(teams):
        q.put_nowait((f'c{i}', {'type': 'team_select', 'team': team}))
    logic.process_updates()
    for i in range(4):
        q.put_nowait((f'c{i}', {'type': 'team_confirm'}))
    logic.process_updates()

    # Should still be in team selection state with reset confirmations (they should reselect teams)
    assert session.state == SessionState.TEAM_SELECTION
    assert all(not s['confirmed'] for s in session.team_selections.values())

# --- Test Leave Behavior in Different States ---

# helper
def drain_queue(q: asyncio.Queue[tuple[list[str], bytes]]) -> list[tuple[list[str], bytes]]:
    """Drain all messages from queue."""
    msgs = []
    while not q.empty():
        msgs.append(q.get_nowait())
    return msgs

def test_leave_during_waiting_updates_count(
    logic: ServerGameLogic, server: Server
) -> None:
    """Leave during waiting removes player and broadcasts updated count."""
    q = server.receive_queue
    q.put_nowait(('c0', {'type': 'join'}))
    q.put_nowait(('c1', {'type': 'join'}))
    logic.process_updates()
    _ = drain_queue(server.send_queue)

    q.put_nowait(('c0', {'type': 'leave'}))
    logic.process_updates()
    assert 'c0' not in logic.client_to_session

    _, msg_bytes = server.send_queue.get_nowait()
    msg = json.loads(msg_bytes.decode().strip())
    assert msg['type'] == 'waiting'
    assert msg['player_count'] == 1


def test_leave_last_player_removes_session(
    logic: ServerGameLogic, server: Server
) -> None:
    """Empty session is removed when last player leaves."""
    q = server.receive_queue
    q.put_nowait(('c0', {'type': 'join'}))
    logic.process_updates()
    session = logic.client_to_session['c0']

    q.put_nowait(('c0', {'type': 'leave'}))
    logic.process_updates()
    assert session not in logic.sessions


def test_leave_during_team_selection_ends_session(
    logic: ServerGameLogic, server: Server
) -> None:
    """Player leaving during team selection ends the session."""
    session = join_four_players(logic, server)
    q = server.receive_queue

    q.put_nowait(('c0', {'type': 'leave'}))
    logic.process_updates()

    assert session.state == SessionState.GAME_OVER
    assert session not in logic.sessions


# --- Test Unexpected Messages (State Machine Failure Handling) ---


def test_unexpected_messages_in_waiting_state(
    logic: ServerGameLogic, server: Server
) -> None:
    """Messages invalid in WAITING_FOR_PLAYERS state are silently ignored."""
    q = server.receive_queue
    q.put_nowait(('c0', {'type': 'join'}))
    logic.process_updates()
    session = logic.client_to_session['c0']
    assert session.state == SessionState.WAITING_FOR_PLAYERS

    # team_select/confirm/input ignored in WAITING
    q.put_nowait(('c0', {'type': 'team_select', 'team': 'left'}))
    q.put_nowait(('c0', {'type': 'team_confirm'}))
    q.put_nowait(('c0', {'type': 'input', 'dx': 1, 'dy': 0}))
    logic.process_updates()
    assert session.state == SessionState.WAITING_FOR_PLAYERS

    # duplicate join ignored
    q.put_nowait(('c0', {'type': 'join'}))
    logic.process_updates()
    assert session.player_count() == 1

    # leave for unknown client ignored
    q.put_nowait(('c5', {'type': 'leave'}))
    logic.process_updates()

    # unknown message type ignored
    q.put_nowait(('c0', {'type': 'random_type'}))  # type: ignore[arg-type, misc]
    logic.process_updates()


def test_unexpected_messages_in_team_selection_state(
    logic: ServerGameLogic, server: Server
) -> None:
    """Messages invalid in TEAM_SELECTION state are silently ignored."""
    session = join_four_players(logic, server)
    q = server.receive_queue
    assert session.state == SessionState.TEAM_SELECTION

    # input ignored in TEAM_SELECTION
    q.put_nowait(('c0', {'type': 'input', 'dx': 1, 'dy': 0}))
    logic.process_updates()
    assert session.state == SessionState.TEAM_SELECTION

    # duplicate join ignored
    q.put_nowait(('c0', {'type': 'join'}))
    logic.process_updates()
    assert session.player_count() == 4

    # unknown message type ignored
    q.put_nowait(('c0', {'type': 'random_type'}))  # type: ignore[arg-type, misc]
    logic.process_updates()
    assert session.state == SessionState.TEAM_SELECTION


def test_unexpected_messages_in_playing_state(
    logic: ServerGameLogic, server: Server
) -> None:
    """Messages invalid in PLAYING state are silently ignored."""
    session = join_four_players(logic, server)
    q = server.receive_queue

    # transition to PLAYING, similar to above
    teams: list[Literal['left', 'right']] = ['left', 'left', 'right', 'right']
    for i, team in enumerate(teams):
        q.put_nowait((f'c{i}', {'type': 'team_select', 'team': team}))
    for i in range(4):
        q.put_nowait((f'c{i}', {'type': 'team_confirm'}))
    with patch.object(logic, 'update_session'):
        logic.process_updates()
    assert session.state == SessionState.PLAYING

    # join ignored in PLAYING
    q.put_nowait(('c5', {'type': 'join'}))
    with patch.object(logic, 'update_session'):
        logic.process_updates()
    assert session.state == SessionState.PLAYING

    # team_select/confirm ignored in PLAYING
    q.put_nowait(('c0', {'type': 'team_select', 'team': 'right'}))
    q.put_nowait(('c0', {'type': 'team_confirm'}))
    with patch.object(logic, 'update_session'):
        logic.process_updates()
    assert session.state == SessionState.PLAYING

    # unknown message type ignored
    q.put_nowait(('c0', {'type': 'random_type'}))  # type: ignore[arg-type, misc]
    with patch.object(logic, 'update_session'):
        logic.process_updates()
    assert session.state == SessionState.PLAYING


def test_confirmed_player_cannot_change_team(
    logic: ServerGameLogic, server: Server
) -> None:
    """Player who confirmed cannot change team selection."""
    q = server.receive_queue
    for i in range(4):
        q.put_nowait((f'c{i}', {'type': 'join'}))
    logic.process_updates()

    q.put_nowait(('c0', {'type': 'team_select', 'team': 'left'}))
    q.put_nowait(('c0', {'type': 'team_confirm'}))
    q.put_nowait(('c0', {'type': 'team_select', 'team': 'right'}))
    logic.process_updates()

    session = logic.client_to_session['c0']
    assert session.team_selections['p1']['team'] == 'left'
