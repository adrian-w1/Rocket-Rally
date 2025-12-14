# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""AI-written tests for client game logic and state machine."""

from __future__ import annotations

import queue
from unittest.mock import Mock, patch

import pygame
import pytest

from rocket_rally.client import GameClient
from rocket_rally.client_game_logic import ClientState, GameLogic
from rocket_rally.gamestate import Gamestate


class TestClientStateMachine:
    """Test client-side state machine."""

    @pytest.fixture
    def mock_client(self) -> Mock:
        """Create a mock GameClient."""
        client = Mock(spec=GameClient)
        client.receive_queue = queue.Queue()
        client.send_queue = queue.Queue()
        client.stop_event = Mock()
        client.signal_connect = Mock()
        client.signal_disconnect = Mock()
        return client

    @pytest.fixture
    def game_logic(self, mock_client: Mock) -> GameLogic:
        """Create GameLogic instance with mock client."""
        # Mock pygame to avoid initialization issues
        with patch('rocket_rally.client_game_logic.pygame.init'):
            return GameLogic(client=mock_client)

    def test_initialization(self, game_logic: GameLogic) -> None:
        """Test GameLogic is initialized in MENU state."""
        assert game_logic.state == ClientState.MENU
        assert game_logic.player_count == 0
        assert isinstance(game_logic.gamestate, Gamestate)

    def test_handle_disconnected_resets_to_menu(
        self, game_logic: GameLogic, mock_client: Mock
    ) -> None:
        """Test disconnected message resets to menu from any state."""
        # Set to PLAYING state
        game_logic.state = ClientState.PLAYING
        game_logic.player_count = 4

        # Receive disconnected message
        mock_client.receive_queue.put({'type': 'disconnected'})
        game_logic.process_messages()

        assert game_logic.state == ClientState.MENU
        assert game_logic.player_count == 0

    def test_connecting_to_waiting_transition(
        self, game_logic: GameLogic, mock_client: Mock
    ) -> None:
        """Test transition from CONNECTING to WAITING_FOR_PLAYERS."""
        game_logic.state = ClientState.CONNECTING

        # Receive waiting message
        mock_client.receive_queue.put({'type': 'waiting', 'player_count': 1})
        game_logic.process_messages()

        assert game_logic.state == ClientState.WAITING_FOR_PLAYERS
        assert game_logic.player_count == 1

    def test_connecting_to_playing_transition_fourth_player(
        self, game_logic: GameLogic, mock_client: Mock
    ) -> None:
        """Test 4th player transitions directly from CONNECTING to PLAYING."""
        game_logic.state = ClientState.CONNECTING

        # Receive game_start message (4th player joins full session)
        mock_client.receive_queue.put({'type': 'game_start'})
        game_logic.process_messages()

        assert game_logic.state == ClientState.PLAYING

    def test_waiting_player_count_updates(self, game_logic: GameLogic, mock_client: Mock) -> None:
        """Test player count updates in WAITING state."""
        game_logic.state = ClientState.WAITING_FOR_PLAYERS
        game_logic.player_count = 1

        # More players join
        mock_client.receive_queue.put({'type': 'waiting', 'player_count': 2})
        game_logic.process_messages()
        assert game_logic.player_count == 2

        mock_client.receive_queue.put({'type': 'waiting', 'player_count': 3})
        game_logic.process_messages()
        assert game_logic.player_count == 3

    def test_waiting_to_playing_transition(self, game_logic: GameLogic, mock_client: Mock) -> None:
        """Test transition from WAITING to PLAYING when game starts."""
        game_logic.state = ClientState.WAITING_FOR_PLAYERS
        game_logic.player_count = 3

        # Game starts
        mock_client.receive_queue.put({'type': 'game_start'})
        game_logic.process_messages()

        assert game_logic.state == ClientState.PLAYING

    def test_game_over_in_waiting_state(self, game_logic: GameLogic, mock_client: Mock) -> None:
        """Test game_over in WAITING state resets to menu and disconnects."""
        game_logic.state = ClientState.WAITING_FOR_PLAYERS

        mock_client.receive_queue.put({'type': 'game_over'})
        game_logic.process_messages()

        assert game_logic.state == ClientState.MENU
        mock_client.signal_disconnect.assert_called_once()

    def test_game_over_in_playing_state(self, game_logic: GameLogic, mock_client: Mock) -> None:
        """Test game_over in PLAYING state resets to menu and disconnects."""
        game_logic.state = ClientState.PLAYING

        mock_client.receive_queue.put({'type': 'game_over'})
        game_logic.process_messages()

        assert game_logic.state == ClientState.MENU
        mock_client.signal_disconnect.assert_called_once()

    def test_state_message_updates_gamestate(
        self, game_logic: GameLogic, mock_client: Mock
    ) -> None:
        """Test state message updates the gamestate in PLAYING state."""
        game_logic.state = ClientState.PLAYING

        # Receive state update
        state_msg = {
            'type': 'state',
            'players': {
                'p1': {
                    'id': 'p1',
                    'fri': 0.0,
                    'pos': {'x': 100.0, 'y': 200.0},
                    'vel': {'x': 0.0, 'y': 0.0},
                },
            },
            'ball': {'fri': 0.0, 'pos': {'x': 400.0, 'y': 300.0}, 'vel': {'x': 1.0, 'y': 1.0}},
            'tick': 42,
        }
        mock_client.receive_queue.put(state_msg)
        game_logic.process_messages()

        # Check gamestate was updated
        assert 'p1' in game_logic.gamestate.players
        assert game_logic.gamestate.players['p1'].pos.x == 100.0
        assert game_logic.gamestate.players['p1'].pos.y == 200.0
        assert game_logic.gamestate.tick == 42

    def test_state_message_ignored_in_non_playing_states(
        self, game_logic: GameLogic, mock_client: Mock
    ) -> None:
        """Test state message is ignored when not in PLAYING state."""
        game_logic.state = ClientState.MENU
        initial_tick = game_logic.gamestate.tick

        state_msg = {
            'type': 'state',
            'players': {
                'p1': {'id': 'p1', 'pos': {'x': 100.0, 'y': 200.0}, 'vel': {'x': 0.0, 'y': 0.0}}
            },
            'ball': {'pos': {'x': 400.0, 'y': 300.0}, 'vel': {'x': 1.0, 'y': 1.0}},
            'tick': 42,
        }
        mock_client.receive_queue.put(state_msg)
        game_logic.process_messages()

        # Gamestate should not be updated
        assert game_logic.gamestate.tick == initial_tick

    def test_process_multiple_messages(self, game_logic: GameLogic, mock_client: Mock) -> None:
        """Test processing multiple messages in sequence."""
        game_logic.state = ClientState.CONNECTING

        # Queue multiple messages
        mock_client.receive_queue.put({'type': 'waiting', 'player_count': 1})
        mock_client.receive_queue.put({'type': 'waiting', 'player_count': 2})
        mock_client.receive_queue.put({'type': 'waiting', 'player_count': 3})
        mock_client.receive_queue.put({'type': 'game_start'})

        # Process all messages
        game_logic.process_messages()

        assert game_logic.state == ClientState.PLAYING
        assert game_logic.player_count == 3

    def test_invalid_player_count_type(self, game_logic: GameLogic, mock_client: Mock) -> None:
        """Test handling of invalid player_count type."""
        game_logic.state = ClientState.CONNECTING

        # Send invalid player_count
        mock_client.receive_queue.put({'type': 'waiting', 'player_count': 'invalid'})
        game_logic.process_messages()

        assert game_logic.state == ClientState.WAITING_FOR_PLAYERS
        assert game_logic.player_count == 0

    def test_menu_enter_key_starts_connection(
        self, game_logic: GameLogic, mock_client: Mock
    ) -> None:
        """Test pressing ENTER in MENU state starts connection."""
        game_logic.state = ClientState.MENU

        # Simulate ENTER key press
        with patch('rocket_rally.client_game_logic.pygame.event.get') as mock_get:
            mock_event = Mock()
            mock_event.type = pygame.KEYDOWN
            mock_event.key = pygame.K_RETURN
            mock_get.return_value = [mock_event]

            game_logic.process_input()

        assert game_logic.state == ClientState.CONNECTING
        mock_client.signal_connect.assert_called_once()

    def test_quit_event_sets_stop_event(self, game_logic: GameLogic, mock_client: Mock) -> None:
        """Test QUIT event sets the stop_event."""
        with patch('rocket_rally.client_game_logic.pygame.event.get') as mock_get:
            mock_event = Mock()
            mock_event.type = pygame.QUIT
            mock_get.return_value = [mock_event]

            game_logic.process_input()

        mock_client.stop_event.set.assert_called_once()

    def test_movement_input_only_in_playing_state(
        self, game_logic: GameLogic, mock_client: Mock
    ) -> None:
        """Test movement input is only sent in PLAYING state."""
        # In MENU state - no input sent
        game_logic.state = ClientState.MENU
        with (
            patch('rocket_rally.client_game_logic.pygame.event.get', return_value=[]),
            patch('rocket_rally.client_game_logic.pygame.key.get_pressed') as mock_keys,
        ):
            mock_keys.return_value = {pygame.K_LEFT: True}
            game_logic.process_input()

        # No message should be sent
        assert mock_client.send_queue.empty()

        # In PLAYING state - input is sent
        game_logic.state = ClientState.PLAYING
        mock_client.put_to_send_queue = Mock()
        with (
            patch('rocket_rally.client_game_logic.pygame.event.get', return_value=[]),
            patch('rocket_rally.client_game_logic.pygame.key.get_pressed') as mock_keys,
        ):
            # Create a mock that returns False for any key
            class KeysMock(dict[int, bool]):
                def __missing__(self, key: object) -> bool:
                    return False

            keys = KeysMock()
            keys[pygame.K_LEFT] = True
            mock_keys.return_value = keys
            game_logic.process_input()

        # Message should be sent
        mock_client.put_to_send_queue.assert_called_once_with({'type': 'input', 'dx': -1, 'dy': 0})

    def test_reset_to_menu(self, game_logic: GameLogic) -> None:
        """Test _reset_to_menu clears state properly."""
        # Set some state
        game_logic.state = ClientState.PLAYING
        game_logic.player_count = 4
        game_logic.gamestate.tick = 100

        # Reset
        game_logic._reset_to_menu()  # noqa: SLF001

        assert game_logic.state == ClientState.MENU
        assert game_logic.player_count == 0
        assert game_logic.gamestate.tick == 0

    def test_state_transitions_are_exclusive(
        self, game_logic: GameLogic, mock_client: Mock
    ) -> None:
        """Test that client is always in exactly one state."""
        states_visited = set()

        # Test state progression
        game_logic.state = ClientState.MENU
        states_visited.add(game_logic.state)

        game_logic.state = ClientState.CONNECTING
        states_visited.add(game_logic.state)

        mock_client.receive_queue.put({'type': 'waiting', 'player_count': 2})
        game_logic.process_messages()
        states_visited.add(game_logic.state)

        mock_client.receive_queue.put({'type': 'game_start'})
        game_logic.process_messages()
        states_visited.add(game_logic.state)

        # Should have visited all 4 states
        assert len(states_visited) == 4
        assert states_visited == {
            ClientState.MENU,
            ClientState.CONNECTING,
            ClientState.WAITING_FOR_PLAYERS,
            ClientState.PLAYING,
        }


class TestClientGameLogicIntegration:
    """Integration tests for client game logic."""

    @pytest.fixture
    def mock_client(self) -> Mock:
        """Create a mock GameClient."""
        client = Mock(spec=GameClient)
        client.receive_queue = queue.Queue()
        client.send_queue = queue.Queue()
        client.stop_event = Mock()
        client.signal_connect = Mock()
        client.signal_disconnect = Mock()
        return client

    @pytest.fixture
    def game_logic(self, mock_client: Mock) -> GameLogic:
        """Create GameLogic instance with mock client."""
        with patch('rocket_rally.client_game_logic.pygame.init'):
            return GameLogic(client=mock_client)

    def test_full_game_flow(self, game_logic: GameLogic, mock_client: Mock) -> None:
        """Test a complete game flow from menu to game over."""
        # Start in menu
        assert game_logic.state == ClientState.MENU

        # User presses ENTER
        with patch('rocket_rally.client_game_logic.pygame.event.get') as mock_get:
            mock_event = Mock()
            mock_event.type = pygame.KEYDOWN
            mock_event.key = pygame.K_RETURN
            mock_get.return_value = [mock_event]
            game_logic.process_input()

        assert game_logic.state == ClientState.CONNECTING  # type: ignore[comparison-overlap]

        # Server sends waiting message
        mock_client.receive_queue.put({'type': 'waiting', 'player_count': 1})
        game_logic.process_messages()
        assert game_logic.state == ClientState.WAITING_FOR_PLAYERS

        # More players join
        mock_client.receive_queue.put({'type': 'waiting', 'player_count': 4})
        game_logic.process_messages()

        # Game starts
        mock_client.receive_queue.put({'type': 'game_start'})
        game_logic.process_messages()
        assert game_logic.state == ClientState.PLAYING

        # Receive game state updates
        state_msg = {
            'type': 'state',
            'players': {
                'p1': {
                    'id': 'p1',
                    'fri': 0.0,
                    'pos': {'x': 100.0, 'y': 200.0},
                    'vel': {'x': 0.0, 'y': 0.0},
                }
            },
            'ball': {'fri': 0.0, 'pos': {'x': 400.0, 'y': 300.0}, 'vel': {'x': 1.0, 'y': 1.0}},
            'tick': 1,
        }
        mock_client.receive_queue.put(state_msg)
        game_logic.process_messages()

        # Game over
        mock_client.receive_queue.put({'type': 'game_over'})
        game_logic.process_messages()
        assert game_logic.state == ClientState.MENU
        mock_client.signal_disconnect.assert_called()
