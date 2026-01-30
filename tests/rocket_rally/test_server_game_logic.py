# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Server game logic tests.

Tests the ServerGameLogic state machine: state transitions, unexpected messages,
broadcast functionality, and edge cases. All networking and pygame are mocked.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Literal
from unittest.mock import MagicMock, patch

import pytest

from rocket_rally.game_session import GameSession
from rocket_rally.server import Server
from rocket_rally.server_state import SessionState

if TYPE_CHECKING:
    import asyncio
    from collections.abc import Generator

    from rocket_rally.server_game_logic import ServerGameLogic


def _create_mock_cars() -> list[MagicMock]:
    """Create 4 mock car sprites with required attributes."""
    cars = []
    for _ in range(4):
        car = MagicMock()
        car.position = MagicMock(x=0, y=0)
        car.heading = 0.0
        cars.append(car)
    return cars


@pytest.fixture
def server() -> Generator[Server, None, None]:
    """Create a fresh Server instance with mocked PlayingGame."""
    with patch('rocket_rally.game_session.PlayingGame') as mock_pg:
        mock_pg.return_value.car_group.sprites.return_value = _create_mock_cars()
        yield Server()


@pytest.fixture
def logic(server: Server) -> ServerGameLogic:
    """Get the ServerGameLogic from the server."""
    return server.game_logic


@pytest.fixture
def session() -> Generator[GameSession, None, None]:
    """Create a GameSession with mocked PlayingGame."""
    with patch('rocket_rally.game_session.PlayingGame') as mock_pg:
        mock_pg.return_value.car_group.sprites.return_value = _create_mock_cars()
        yield GameSession(session_id=1)


# --- Helpers ---


def join_four_players(logic: ServerGameLogic, server: Server) -> GameSession:
    """Join 4 players to create a full session in TEAM_SELECTION state."""
    q = server.receive_queue
    for i in range(4):
        q.put_nowait((f'c{i}', {'type': 'join'}))
    logic.process_updates()
    return logic.client_to_session['c0']


# --- Test Multiple Messages Processing ---


def test_process_updates_drains_queue(logic: ServerGameLogic, server: Server) -> None:
    """process_updates drains all messages from the receive queue."""
    q = server.receive_queue
    q.put_nowait(('c0', {'type': 'join'}))
    q.put_nowait(('c1', {'type': 'join'}))
    q.put_nowait(('c2', {'type': 'join'}))
    logic.process_updates()

    session = logic.client_to_session['c0']
    assert session.player_count() == 3
    assert server.receive_queue.empty()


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


# We got a warning for sync testing async functions
# But ai said it is not a problem and suggested this fix (ignoring the warning)
@pytest.mark.filterwarnings('ignore::RuntimeWarning')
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


def test_invalid_teams_resets_confirmations(logic: ServerGameLogic, server: Server) -> None:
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


# helpers
def drain_queue(q: asyncio.Queue[tuple[list[str], bytes]]) -> list[tuple[list[str], bytes]]:
    """Drain all messages from queue."""
    msgs = []
    while not q.empty():
        msgs.append(q.get_nowait())
    return msgs


def find_message_of_type(
    q: asyncio.Queue[tuple[list[str], bytes]], msg_type: str
) -> dict[str, object] | None:
    """Find first message of given type in queue, returns None if not found."""
    for _, msg_bytes in drain_queue(q):
        msg = json.loads(msg_bytes.decode().strip())
        if msg.get('type') == msg_type:
            return dict(msg)
    return None


def find_all_messages_of_type(
    q: asyncio.Queue[tuple[list[str], bytes]], msg_type: str
) -> list[dict[str, object]]:
    """Find all messages of given type in queue."""
    result = []
    for _, msg_bytes in drain_queue(q):
        msg = json.loads(msg_bytes.decode().strip())
        if msg.get('type') == msg_type:
            result.append(msg)
    return result


def transition_to_playing(logic: ServerGameLogic, server: Server) -> None:
    """Transition session to PLAYING state by selecting teams and confirming."""
    q = server.receive_queue
    teams: list[Literal['left', 'right']] = ['left', 'left', 'right', 'right']
    for i, team in enumerate(teams):
        q.put_nowait((f'c{i}', {'type': 'team_select', 'team': team}))
    for i in range(4):
        q.put_nowait((f'c{i}', {'type': 'team_confirm'}))
    with patch.object(logic, 'update_session'):
        logic.process_updates()


def test_leave_during_waiting_updates_count(logic: ServerGameLogic, server: Server) -> None:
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


def test_leave_last_player_removes_session(logic: ServerGameLogic, server: Server) -> None:
    """Empty session is removed when last player leaves."""
    q = server.receive_queue
    q.put_nowait(('c0', {'type': 'join'}))
    logic.process_updates()
    session = logic.client_to_session['c0']

    q.put_nowait(('c0', {'type': 'leave'}))
    logic.process_updates()
    assert session not in logic.sessions


def test_leave_during_team_selection_ends_session(logic: ServerGameLogic, server: Server) -> None:
    """Player leaving during team selection ends the session."""
    session = join_four_players(logic, server)
    q = server.receive_queue

    q.put_nowait(('c0', {'type': 'leave'}))
    logic.process_updates()

    assert session.state == SessionState.GAME_OVER
    assert session not in logic.sessions


# --- Test Unexpected Messages (State Machine Failure Handling) ---


def test_unexpected_messages_in_waiting_state(logic: ServerGameLogic, server: Server) -> None:
    """Messages invalid in WAITING_FOR_PLAYERS state are silently ignored."""
    q = server.receive_queue
    q.put_nowait(('c0', {'type': 'join'}))
    logic.process_updates()
    session = logic.client_to_session['c0']
    assert session.state == SessionState.WAITING_FOR_PLAYERS

    # team_select/confirm/input ignored in WAITING
    q.put_nowait(('c0', {'type': 'team_select', 'team': 'left'}))
    q.put_nowait(('c0', {'type': 'team_confirm'}))
    q.put_nowait(('c0', {'type': 'input', 'dx': 1, 'dy': 0, 'b': 0}))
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
    q.put_nowait(('c0', {'type': 'input', 'dx': 1, 'dy': 0, 'b': 0}))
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


def test_unexpected_messages_in_playing_state(logic: ServerGameLogic, server: Server) -> None:
    """Messages invalid in PLAYING state are silently ignored."""
    session = join_four_players(logic, server)
    transition_to_playing(logic, server)
    assert session.state == SessionState.PLAYING
    q = server.receive_queue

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


def test_confirmed_player_cannot_change_team(logic: ServerGameLogic, server: Server) -> None:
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


# --- Check that each state sends out correct messages ---


def test_waiting_state_sends_player_count(logic: ServerGameLogic, server: Server) -> None:
    """WAITING_FOR_PLAYERS state sends waiting message with player count."""
    q = server.receive_queue
    q.put_nowait(('c0', {'type': 'join'}))
    logic.process_updates()

    msg = find_message_of_type(server.send_queue, 'waiting')
    assert msg is not None
    assert msg['player_count'] == 1


def test_team_selection_sends_personalized_player_id(
    logic: ServerGameLogic, server: Server
) -> None:
    """TEAM_SELECTION state sends team_selection message with personalized player_id."""
    join_four_players(logic, server)

    team_msgs = find_all_messages_of_type(server.send_queue, 'team_selection')
    player_ids = {msg['your_player_id'] for msg in team_msgs}
    assert player_ids == {'p1', 'p2', 'p3', 'p4'}


def test_playing_state_sends_game_start(logic: ServerGameLogic, server: Server) -> None:
    """PLAYING state sends game_start message when game begins."""
    join_four_players(logic, server)
    drain_queue(server.send_queue)  # clear team selection messages
    transition_to_playing(logic, server)

    # check for game_start message
    assert find_message_of_type(server.send_queue, 'game_start') is not None


def test_playing_state_sends_game_state_to_all_clients(
    logic: ServerGameLogic, server: Server
) -> None:
    """PLAYING state sends state message addressed to all 4 clients."""
    join_four_players(logic, server)
    drain_queue(server.send_queue)
    transition_to_playing(logic, server)
    drain_queue(server.send_queue)  # clear game_start messages

    # trigger a game tick to send state messages
    with patch.object(logic, 'update_session'):
        logic.process_updates()

    # state is broadcast as one message to all clients (client_ids list)
    raw_msgs = drain_queue(server.send_queue)
    state_items = [
        (client_ids, json.loads(msg_bytes.decode().strip()))
        for client_ids, msg_bytes in raw_msgs
        if json.loads(msg_bytes.decode().strip()).get('type') == 'state'
    ]
    assert len(state_items) == 1
    client_ids, msg = state_items[0]
    assert set(client_ids) == {'c0', 'c1', 'c2', 'c3'}
    assert msg['type'] == 'state'
    # NOTE: @adrian & @daniel hier könnten wir auch den content der messages vergleichen
    # also zwischen zwei Zuständen um zu schauen ob unsere Berechnungen korrekt sind


def test_game_over_state_sends_game_over_message(logic: ServerGameLogic, server: Server) -> None:
    """GAME_OVER state sends game_over message when session ends."""
    session = join_four_players(logic, server)
    drain_queue(server.send_queue)
    transition_to_playing(logic, server)
    drain_queue(server.send_queue)

    # player leaves -> GAME_OVER
    q = server.receive_queue
    q.put_nowait(('c0', {'type': 'leave'}))
    with patch.object(logic, 'update_session'):
        logic.process_updates()
    assert session.state == SessionState.GAME_OVER

    # check for game_over message
    assert find_message_of_type(server.send_queue, 'game_over') is not None


# --- Test Multiple Sessions ---


def test_multiple_sessions_independent(logic: ServerGameLogic, server: Server) -> None:
    """Multiple sessions operate independently."""
    # fill the first session
    join_four_players(logic, server)

    # fill the second session
    q = server.receive_queue
    q.put_nowait(('s2_c0', {'type': 'join'}))
    logic.process_updates()

    s1 = logic.client_to_session['c0']  # 'c0' is in first session according to helper function
    s2 = logic.client_to_session['s2_c0']

    assert s1 is not s2
    assert s1.state == SessionState.TEAM_SELECTION
    assert s2.state == SessionState.WAITING_FOR_PLAYERS
    assert s1.session_id == 1
    assert s2.session_id == 2
