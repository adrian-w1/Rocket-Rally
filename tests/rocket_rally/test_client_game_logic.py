# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Client game logic tests.

Tests the GameLogic state machine: state transitions, message handling,
input processing, and edge cases. All networking and pygame are mocked.
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import MagicMock, patch

import pytest

from rocket_rally.client import GameClient
from rocket_rally.client_game_logic import GameLogic
from rocket_rally.client_state import ClientState

if TYPE_CHECKING:
    from collections.abc import Generator

    from rocket_rally.message_format import ServerToClientMessage


# --- Fixtures ---


@pytest.fixture
def client() -> GameClient:
    """Create a real GameClient instance."""
    return GameClient('127.0.0.1', 8888)


@pytest.fixture
def logic(client: GameClient) -> Generator[GameLogic, None, None]:
    """Create a GameLogic instance with mocked pygame and PlayingGame."""
    mock_gui = MagicMock()
    mock_gui.font = None
    mock_gui.x_middle = 600
    mock_gui.y_middle = 400

    with (
        patch('rocket_rally.client_game_logic.PlayingGame', return_value=mock_gui),
        patch('pygame.font.Font'),
    ):
        game_logic = GameLogic(client)

        game_logic.playing_game = mock_gui

        yield game_logic


# --- Helpers ---


def put_message(logic: GameLogic, msg: ServerToClientMessage) -> None:
    """Put a message in the client's receive queue."""
    logic.client.receive_queue.put_nowait(msg)


def put_raw_message(logic: GameLogic, msg: dict[str, object]) -> None:
    """Put a raw/invalid message for testing fail-safe behavior."""
    logic.client.receive_queue.put_nowait(msg)  # type: ignore[arg-type]


# --- Test Initial State ---


def test_initial_state_is_menu(logic: GameLogic) -> None:
    """GameLogic starts in MENU state."""
    assert logic.state == ClientState.MENU
    assert logic.player_count == 0
    assert logic.my_player_id is None
    assert logic.my_team is None
    assert logic.my_confirmed is False


# --- Test Multiple Messages Processing ---


def test_process_messages_drains_queue(logic: GameLogic) -> None:
    """process_messages drains all messages from the queue."""
    logic.state = ClientState.WAITING_FOR_PLAYERS

    put_message(logic, {'type': 'waiting', 'player_count': 2})
    put_message(logic, {'type': 'waiting', 'player_count': 3})
    put_message(logic, {'type': 'waiting', 'player_count': 4})
    logic.process_messages()

    assert logic.player_count == 4
    assert logic.client.receive_queue.empty()


# --- Test State Machine: Full Flow ---


def test_state_machine_menu_to_connecting(logic: GameLogic) -> None:
    """MENU -> CONNECTING when user presses Enter (via signal_connect)."""
    assert logic.state == ClientState.MENU
    # Simulate pressing Enter - this would call signal_connect
    logic.state = ClientState.CONNECTING
    logic.client.signal_connect()
    assert logic.state == ClientState.CONNECTING


def test_state_machine_connecting_to_waiting(logic: GameLogic) -> None:
    """CONNECTING -> WAITING_FOR_PLAYERS on 'waiting' message."""
    logic.state = ClientState.CONNECTING
    put_message(logic, {'type': 'waiting', 'player_count': 2})
    logic.process_messages()

    assert logic.state == ClientState.WAITING_FOR_PLAYERS
    assert logic.player_count == 2


def test_state_machine_connecting_to_team_selection(logic: GameLogic) -> None:
    """CONNECTING -> TEAM_SELECTION on 'team_selection' message."""
    logic.state = ClientState.CONNECTING
    put_message(
        logic,
        {
            'type': 'team_selection',
            'teams': {'p1': {'team': None, 'confirmed': False}},
            'your_player_id': 'p1',
        },
    )
    logic.process_messages()

    assert logic.state == ClientState.TEAM_SELECTION
    assert logic.my_player_id == 'p1'


def test_state_machine_connecting_to_playing(logic: GameLogic) -> None:
    """CONNECTING ignores 'game_start' message (should transition via TEAM_SELECTION)."""
    logic.state = ClientState.CONNECTING
    put_message(
        logic,
        {
            'type': 'game_start',
            'player_teams': {'p1': 'left', 'p2': 'left', 'p3': 'right', 'p4': 'right'},
        },
    )
    logic.process_messages()

    assert logic.state == ClientState.CONNECTING


def test_state_machine_waiting_updates_player_count(logic: GameLogic) -> None:
    """WAITING_FOR_PLAYERS updates player count on 'waiting' message."""
    logic.state = ClientState.WAITING_FOR_PLAYERS
    logic.player_count = 1

    put_message(logic, {'type': 'waiting', 'player_count': 3})
    logic.process_messages()

    assert logic.state == ClientState.WAITING_FOR_PLAYERS
    assert logic.player_count == 3


def test_state_machine_waiting_to_team_selection(logic: GameLogic) -> None:
    """WAITING_FOR_PLAYERS -> TEAM_SELECTION on 'team_selection' message."""
    logic.state = ClientState.WAITING_FOR_PLAYERS
    put_message(
        logic,
        {
            'type': 'team_selection',
            'teams': {
                'p1': {'team': None, 'confirmed': False},
                'p2': {'team': None, 'confirmed': False},
                'p3': {'team': None, 'confirmed': False},
                'p4': {'team': None, 'confirmed': False},
            },
            'your_player_id': 'p2',
        },
    )
    logic.process_messages()

    assert logic.state == ClientState.TEAM_SELECTION
    assert logic.my_player_id == 'p2'
    assert len(logic.team_selections) == 4


def test_state_machine_team_selection_to_playing(logic: GameLogic) -> None:
    """TEAM_SELECTION -> PLAYING on 'game_start' message."""
    logic.state = ClientState.TEAM_SELECTION
    put_message(
        logic,
        {
            'type': 'game_start',
            'player_teams': {'p1': 'left', 'p2': 'left', 'p3': 'right', 'p4': 'right'},
        },
    )
    logic.process_messages()

    assert logic.state == ClientState.PLAYING


def test_state_machine_team_selection_updates(logic: GameLogic) -> None:
    """TEAM_SELECTION updates team selections on 'team_selection' message."""
    logic.state = ClientState.TEAM_SELECTION
    logic.my_player_id = 'p1'

    put_message(
        logic,
        {
            'type': 'team_selection',
            'teams': {
                'p1': {'team': 'left', 'confirmed': False},
                'p2': {'team': 'right', 'confirmed': True},
            },
            'your_player_id': 'p1',
        },
    )
    logic.process_messages()

    assert logic.my_team == 'left'
    assert logic.my_confirmed is False
    assert logic.team_selections['p2']['confirmed'] is True


# NOTE: @adrian und @daniel -> hier sollten wir wie besprochen die genaueren Tests schreiben
# für das Testen der Logik / Gui
def test_state_machine_playing_updates_gamestate(logic: GameLogic) -> None:
    """PLAYING updates gamestate on 'state' message."""
    logic.state = ClientState.PLAYING

    put_message(
        logic,
        {
            'type': 'state',
            'players': {
                'p1': {
                    'id': 'p1',
                    'fri': 0,
                    'hea': 0,
                    'spe': 0,
                    'pos': {'x': 100, 'y': 100},
                    'vel': {'x': 0, 'y': 0},
                    'boo': 0,
                },
            },
            'ball': {'fri': 0, 'pos': {'x': 400, 'y': 300}, 'vel': {'x': 0, 'y': 0}},
            'score': {'left': 1, 'right': 0},
            'tick': 120,
            'tick_rate': 60,
            'boosts_alive': [False, False, False, False],
            'countdown': 0,
        },
    )
    logic.process_messages()
    logic.process_interpolation()

    # After interpolation, gamestate should be in rendered queue
    assert len(logic.rendered_gamestate_queue) > 0
    # Pop from rendered queue to update gamestate
    logic.gamestate = logic.rendered_gamestate_queue.popleft()

    assert logic.gamestate.tick == 120
    assert logic.gamestate.score.left == 1
    assert logic.timer == (0, 2)  # 120 ticks / 60 fps = 2 seconds


# --- Test Interpolation ---


def test_interpolation_smooths_movement_between_server_ticks(logic: GameLogic) -> None:
    """Interpolation creates smooth intermediate frames between server gamestate updates."""
    logic.state = ClientState.PLAYING

    # Send two gamestates showing player movement from (0,0) to (100,100)
    # and ball movement from (0,0) to (200,200)
    put_message(
        logic,
        {
            'type': 'state',
            'players': {
                'p1': {
                    'id': 'p1',
                    'fri': 0,
                    'hea': 0,
                    'spe': 0,
                    'pos': {'x': 0, 'y': 0},
                    'vel': {'x': 0, 'y': 0},
                    'boo': 0,
                },
            },
            'ball': {'fri': 0, 'pos': {'x': 0, 'y': 0}, 'vel': {'x': 0, 'y': 0}},
            'score': {'left': 0, 'right': 0},
            'tick': 0,
            'tick_rate': 30,
            'boosts_alive': [True, True, True, True],
            'countdown': 0,
        },
    )
    put_message(
        logic,
        {
            'type': 'state',
            'players': {
                'p1': {
                    'id': 'p1',
                    'fri': 0,
                    'hea': 0,
                    'spe': 0,
                    'pos': {'x': 100, 'y': 100},
                    'vel': {'x': 0, 'y': 0},
                    'boo': 0,
                },
            },
            'ball': {'fri': 0, 'pos': {'x': 200, 'y': 200}, 'vel': {'x': 0, 'y': 0}},
            'score': {'left': 1, 'right': 0},
            'tick': 1,
            'tick_rate': 30,
            'boosts_alive': [False, True, True, True],
            'countdown': 0,
        },
    )
    logic.process_messages()
    logic.process_interpolation()

    # At 30 TPS server rate, should generate 3 frames: 2 original + 1 interpolated
    assert len(logic.rendered_gamestate_queue) == 3

    # First frame is the original server state at tick 0
    frame0 = logic.rendered_gamestate_queue[0]
    assert frame0.players['p1'].pos.x == 0
    assert frame0.ball.pos.x == 0

    # Middle frame is interpolated (50% between the two server states)
    frame1 = logic.rendered_gamestate_queue[1]
    assert abs(frame1.players['p1'].pos.x - 50.0) < 1.0
    assert abs(frame1.ball.pos.x - 100.0) < 1.0

    # Final frame is the original server state at tick 1
    frame2 = logic.rendered_gamestate_queue[2]
    assert frame2.players['p1'].pos.x == 100
    assert frame2.ball.pos.x == 200

    # Non-interpolated fields use end state values
    assert frame2.score.left == 1
    assert frame2.tick == 1
    assert frame2.boosts_alive[0] is False


# --- Test Disconnection Handling ---


@pytest.mark.parametrize(
    'state',
    [
        ClientState.CONNECTING,
        ClientState.WAITING_FOR_PLAYERS,
        ClientState.TEAM_SELECTION,
        ClientState.PLAYING,
    ],
)
def test_disconnected_resets_to_menu(logic: GameLogic, state: ClientState) -> None:
    """'disconnected' message resets to MENU from any state."""
    logic.state = state
    logic.player_count = 3
    logic.my_player_id = 'p1'
    logic.my_team = 'left'

    put_message(logic, {'type': 'disconnected'})
    logic.process_messages()

    assert logic.state == ClientState.MENU
    assert logic.player_count == 0
    assert logic.my_player_id is None
    assert logic.my_team is None


@pytest.mark.parametrize(
    'state',
    [
        ClientState.WAITING_FOR_PLAYERS,
        ClientState.TEAM_SELECTION,
        ClientState.PLAYING,
    ],
)
def test_game_over_resets_to_menu(logic: GameLogic, state: ClientState) -> None:
    """'game_over' message resets to MENU and signals disconnect."""
    logic.state = state

    with patch.object(logic.client, 'signal_disconnect') as mock_disconnect:
        put_message(logic, {'type': 'game_over'})
        logic.process_messages()

        assert logic.state == ClientState.MENU
        mock_disconnect.assert_called_once()


# --- Test Unexpected Messages (Fail-safe Behavior) ---


@pytest.mark.parametrize(
    'state',
    [
        ClientState.MENU,
        ClientState.CONNECTING,
        ClientState.WAITING_FOR_PLAYERS,
        ClientState.TEAM_SELECTION,
        ClientState.PLAYING,
    ],
)
def test_unexpected_messages_ignored(logic: GameLogic, state: ClientState) -> None:
    """Unexpected/invalid messages are silently ignored in all states."""
    logic.state = state

    put_raw_message(logic, {'type': 'unknown_type'})
    put_raw_message(logic, {'type': 'invalid'})
    logic.process_messages()

    assert logic.state == state
