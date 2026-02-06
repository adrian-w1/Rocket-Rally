# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Client game logic tests.

Tests the GameLogic state machine: state transitions, message handling,
input processing, and edge cases. All networking and pygame are mocked.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, cast
from unittest.mock import MagicMock, patch

import pytest

from rocket_rally.client import GameClient
from rocket_rally.client_game_logic import GameLogic
from rocket_rally.client_state import ClientState

if TYPE_CHECKING:
    from collections.abc import Generator

    from rocket_rally.message_format import ServerToClientMessage, StateMessage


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


# I wanted to be able to set all the gamestate attributes directly
# but ruff complained about too many arguments
def create_state_message(
    tick: int,
    tick_rate: int,
    player_pos: tuple[float, float] = (0.0, 0.0),
    ball_pos: tuple[float, float] = (0.0, 0.0),
    score: tuple[int, int] = (0, 0),
) -> StateMessage:
    """Helper to create a state message with less effort."""
    boosts_alive = [True, True, True, True]

    return cast(
        'StateMessage',
        {
            'type': 'state',
            'players': {
                'p1': {
                    'id': 'p1',
                    'fri': 0,
                    'hea': 0,
                    'spe': 0,
                    'pos': {'x': player_pos[0], 'y': player_pos[1]},
                    'vel': {'x': 0, 'y': 0},
                    'boo': 0,
                },
            },
            'ball': {
                'fri': 0,
                'pos': {'x': ball_pos[0], 'y': ball_pos[1]},
                'vel': {'x': 0, 'y': 0},
            },
            'score': {'left': score[0], 'right': score[1]},
            'tick': tick,
            'tick_rate': tick_rate,
            'boosts_alive': boosts_alive,
            'countdown': 0,
        },
    )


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

    msg = create_state_message(
        tick=120,
        tick_rate=60,
        player_pos=(100.0, 100.0),
        ball_pos=(400.0, 300.0),
        score=(1, 0),
    )
    msg['boosts_alive'] = [False, False, False, False]
    put_message(logic, msg)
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


@pytest.mark.parametrize(
    (
        'tick_rate',
        'expected_player_x_positions',
        'expected_ball_x_positions',
        'expected_angles',
    ),
    [
        # 60 TPS: 2 frames, rotation from -1 deg to 3 deg (4 deg max rotation)
        (60, [0.0, 100.0], [0.0, 200.0], [-math.radians(1), math.radians(3)]),
        # 30 TPS: 3 frames, rotation from -1 deg to 7 deg (8 deg max rotation)
        (
            30,
            [0.0, 100 / 2, 100.0],
            [0.0, 200 / 2, 200.0],
            [-math.radians(1), math.radians(3), math.radians(7)],
        ),
        # 20 TPS: 4 frames, rotation from -1 deg to 11 deg (12 deg max rotation)
        (
            20,
            [0.0, 100 / 3, 100 / 3 * 2, 100.0],
            [0.0, 200 / 3, 200 / 3 * 2, 200.0],
            [-math.radians(1), math.radians(3), math.radians(7), math.radians(11)],
        ),
        # 10 TPS: 7 frames, rotation from -1 to 23 deg (24 deg max rotation)
        (
            10,
            [0.0, 100 / 6, 100 / 6 * 2, 100 / 6 * 3, 100 / 6 * 4, 100 / 6 * 5, 100.0],
            [0.0, 200 / 6, 200 / 6 * 2, 200 / 6 * 3, 200 / 6 * 4, 200 / 6 * 5, 200.0],
            [
                -math.radians(1),
                math.radians(3),
                math.radians(7),
                math.radians(11),
                math.radians(15),
                math.radians(19),
                math.radians(23),
            ],
        ),
    ],
)
def test_interpolation_for_different_tick_rates(
    logic: GameLogic,
    tick_rate: int,
    expected_player_x_positions: list[float],
    expected_ball_x_positions: list[float],
    expected_angles: list[float],
) -> None:
    """Interpolation creates smooth intermediate frames between server gamestate updates."""
    logic.state = ClientState.PLAYING

    # Send two gamestates: player moves from X=0 to X=100 and rotates
    # Rotation starts at -1 deg and ends at final expected angle to also test shortest path rotation
    msg1 = create_state_message(tick=0, tick_rate=tick_rate, player_pos=(0.0, 0.0))
    msg1['players']['p1']['hea'] = expected_angles[0]
    put_message(logic, msg1)

    msg2 = create_state_message(
        tick=1,
        tick_rate=tick_rate,
        player_pos=(100.0, 100.0),
        ball_pos=(200.0, 200.0),
        score=(1, 0),
    )
    msg2['players']['p1']['hea'] = expected_angles[-1]
    msg2['players']['p1']['boo'] = 1
    msg2['boosts_alive'] = [False, True, True, True]
    put_message(logic, msg2)
    logic.process_messages()
    logic.process_interpolation()

    # Verify correct number of frames generated
    assert len(logic.rendered_gamestate_queue) == len(expected_player_x_positions)
    assert len(logic.rendered_gamestate_queue) == len(expected_angles)

    # https://stackoverflow.com/questions/16326853/enumerate-two-python-lists-simultaneously
    # Check each frame has the exact expected interpolated position and angle
    for i, (expected_player_x, expected_ball_x, expected_angle) in enumerate(
        zip(expected_player_x_positions, expected_ball_x_positions, expected_angles, strict=True)
    ):
        # had the issue of approximating floats. Found these two Stackoverflow solutions:
        # https://stackoverflow.com/questions/5595425/how-to-compare-floats-for-almost-equality-in-python
        # https://stackoverflow.com/questions/8560131/pytest-assert-almost-equal
        frame = logic.rendered_gamestate_queue[i]
        assert frame.players['p1'].pos.x == pytest.approx(expected_player_x)
        assert frame.ball.pos.x == pytest.approx(expected_ball_x)
        assert frame.players['p1'].hea == pytest.approx(expected_angle, abs=0.01)

        if i == 0:
            # only first frame uses start values for discrete gamestate properties
            assert frame.score.left == 0
            assert frame.tick == 0
            assert frame.boosts_alive[0] is True
        else:
            # We Do NOT interpolate the discrete gamestate properties (flipped after 1st frame)
            assert frame.score.left == 1
            assert frame.tick == 1
            assert frame.boosts_alive[0] is False


@pytest.mark.parametrize(
    ('tick_rate', 'buffer_size', 'expected_frames_progression'),
    [
        # 60 TPS with small buffer
        (60, 2, [1, 2, 3]),
        # 30 TPS with medium buffer
        (30, 5, [1, 3, 5]),
        # 20 TPS with medium buffer
        (20, 5, [1, 4, 7]),
        # 10 TPS with large buffer
        (10, 10, [1, 7, 13]),
        # 30 TPS with buffer < frame count (after one message)
        (30, 3, [1, 3, 5]),
        # 20 TPS with buffer > frame count (after three messages)
        (20, 12, [1, 4, 7]),
    ],
)
def test_interpolation_dynamic_buffering(
    logic: GameLogic,
    tick_rate: int,
    buffer_size: int,
    expected_frames_progression: list[int],
) -> None:
    """Test buffering behavior at beginning of interpolation for different tick rates/buffers."""
    logic.state = ClientState.PLAYING
    logic.interpolation_started = False
    logic.initial_buffer_size = buffer_size

    # Progressively send messages (3 in total) and check buffering at each stage
    for msg_count in range(1, 4):
        msg = create_state_message(
            tick=msg_count - 1,
            tick_rate=tick_rate,
            player_pos=(msg_count * 100.0, 0.0),
        )
        put_message(logic, msg)
        logic.process_messages()
        logic.process_interpolation()

        # Verify expected frame count at this stage
        expected_frames = expected_frames_progression[msg_count - 1]
        assert len(logic.rendered_gamestate_queue) == expected_frames

        # Verify minimum buffer size behavior
        if expected_frames < buffer_size:
            assert logic.interpolation_started is False
        else:
            assert len(logic.rendered_gamestate_queue) >= buffer_size

    # Verify first and last frames
    assert logic.rendered_gamestate_queue[0].players['p1'].pos.x == 100.0
    assert logic.rendered_gamestate_queue[-1].players['p1'].pos.x == 300.0

    # reset_to_menu clears all state
    logic.reset_to_menu()
    assert len(logic.gamestate_from_server) == 0
    assert len(logic.rendered_gamestate_queue) == 0
    assert logic.interpolation_started is False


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
