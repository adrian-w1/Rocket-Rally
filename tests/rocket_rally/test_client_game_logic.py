# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Tests for client game logic."""

import queue
import threading

from rocket_rally.client_game_logic import ClientState, GameLogic


class MockClient:
    """Mock client for testing GameLogic."""

    def __init__(self) -> None:
        """Initialize mock client."""
        self.receive_queue: queue.Queue[dict[str, object]] = queue.Queue()
        self.stop_event = threading.Event()
        self.connection_requested = False
        self.sent_messages: list[dict[str, object]] = []

    def request_connection(self) -> None:
        """Mock request connection."""
        self.connection_requested = True

    def put_to_send_queue(self, data: dict[str, object]) -> None:
        """Mock put to send queue."""
        self.sent_messages.append(data)


class TestClientState:
    """Tests for ClientState enum."""

    def test_states_exist(self) -> None:
        """Test that all expected states exist."""
        assert ClientState.MENU is not None
        assert ClientState.CONNECTING is not None
        assert ClientState.WAITING_FOR_PLAYERS is not None
        assert ClientState.PLAYING is not None


class TestGameLogicInit:
    """Tests for GameLogic initialization."""

    def test_initial_state_is_menu(self) -> None:
        """Test that initial state is MENU."""
        client = MockClient()
        logic = GameLogic(client)
        assert logic.state == ClientState.MENU

    def test_initial_gamestate_is_empty(self) -> None:
        """Test that initial gamestate has no players."""
        client = MockClient()
        logic = GameLogic(client)
        assert len(logic.gamestate.players) == 0

    def test_initial_player_count_is_zero(self) -> None:
        """Test that initial player count is zero."""
        client = MockClient()
        logic = GameLogic(client)
        assert logic.player_count == 0


class TestProcessLogic:
    """Tests for GameLogic.process_logic."""

    def test_waiting_message_updates_state(self) -> None:
        """Test that waiting message updates state."""
        client = MockClient()
        logic = GameLogic(client)
        client.receive_queue.put({'type': 'waiting', 'player_count': 2})
        logic.process_logic()
        assert logic.state == ClientState.WAITING_FOR_PLAYERS
        assert logic.player_count == 2

    def test_game_start_message_updates_state(self) -> None:
        """Test that game_start message updates state."""
        client = MockClient()
        logic = GameLogic(client)
        client.receive_queue.put({'type': 'game_start'})
        logic.process_logic()
        assert logic.state == ClientState.PLAYING

    def test_state_message_updates_gamestate(self) -> None:
        """Test that state message updates gamestate."""
        client = MockClient()
        logic = GameLogic(client)
        client.receive_queue.put({
            'type': 'state',
            'players': {
                'p1': {'id': 'p1', 'pos': {'x': 100, 'y': 200}, 'vel': {'x': 0, 'y': 0}},
            },
            'ball': {'pos': {'x': 400, 'y': 300}, 'vel': {'x': 0, 'y': 0}},
            'tick': 1,
        })
        logic.process_logic()
        assert 'p1' in logic.gamestate.players
        assert logic.gamestate.players['p1'].pos.x == 100
        assert logic.gamestate.players['p1'].pos.y == 200

    def test_game_over_resets_to_menu(self) -> None:
        """Test that game_over message resets to menu."""
        client = MockClient()
        logic = GameLogic(client)
        logic.state = ClientState.PLAYING
        client.receive_queue.put({'type': 'game_over'})
        logic.process_logic()
        assert logic.state == ClientState.MENU

    def test_disconnected_resets_to_menu(self) -> None:
        """Test that disconnected message resets to menu."""
        client = MockClient()
        logic = GameLogic(client)
        logic.state = ClientState.PLAYING
        client.receive_queue.put({'type': 'disconnected'})
        logic.process_logic()
        assert logic.state == ClientState.MENU

    def test_empty_queue_does_not_raise(self) -> None:
        """Test that empty queue does not raise exception."""
        client = MockClient()
        logic = GameLogic(client)
        logic.process_logic()  # Should not raise

    def test_multiple_messages_processed(self) -> None:
        """Test that multiple messages are processed."""
        client = MockClient()
        logic = GameLogic(client)
        client.receive_queue.put({'type': 'waiting', 'player_count': 1})
        client.receive_queue.put({'type': 'waiting', 'player_count': 2})
        client.receive_queue.put({'type': 'game_start'})
        logic.process_logic()
        assert logic.state == ClientState.PLAYING


class TestGameClientProtocol:
    """Tests for GameClientProtocol compliance."""

    def test_mock_client_satisfies_protocol(self) -> None:
        """Test that MockClient satisfies the protocol."""
        client = MockClient()
        # If this doesn't raise, the mock satisfies the protocol
        _ = GameLogic(client)
