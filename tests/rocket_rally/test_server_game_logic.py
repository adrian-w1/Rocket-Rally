# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""TAI-written tests for server game logic and session handling."""

from __future__ import annotations

import asyncio
import json
from unittest.mock import Mock

import pytest

from rocket_rally.server import Server
from rocket_rally.server_game_logic import (
    STARTING_POSITIONS,
    GameSession,
    ServerGameLogic,
    SessionState,
)


class TestGameSession:
    """Test GameSession class."""

    def test_session_initialization(self) -> None:
        """Test session is initialized correctly."""
        session = GameSession(session_id=1)
        assert session.session_id == 1
        assert session.state == SessionState.WAITING_FOR_PLAYERS
        assert session.client_ids == []
        assert session.client_to_player == {}
        assert session.player_count() == 0
        assert session.is_empty()
        assert not session.is_full()

    def test_add_player(self) -> None:
        """Test adding players to a session."""
        session = GameSession(session_id=1)

        # Add first player
        player_id = session.add_player('client1')
        assert player_id == 'p1'
        assert session.player_count() == 1
        assert 'client1' in session.client_ids
        assert session.client_to_player['client1'] == 'p1'
        assert not session.is_full()

        # Add more players
        session.add_player('client2')
        session.add_player('client3')
        assert session.player_count() == 3
        assert not session.is_full()

        # Add 4th player - session should be full
        session.add_player('client4')
        assert session.player_count() == 4
        assert session.is_full()

    def test_remove_player(self) -> None:
        """Test removing players from a session."""
        session = GameSession(session_id=1)
        session.add_player('client1')
        session.add_player('client2')

        assert session.player_count() == 2

        # Remove player
        session.remove_player('client1')
        assert session.player_count() == 1
        assert 'client1' not in session.client_ids
        assert 'client1' not in session.client_to_player

        # Remove last player
        session.remove_player('client2')
        assert session.is_empty()


class TestServerGameLogic:
    """Test ServerGameLogic session management."""

    @pytest.fixture
    def mock_server(self) -> Mock:
        """Create a mock server."""
        server = Mock(spec=Server)
        server.send_queue = asyncio.Queue()
        return server

    @pytest.fixture
    def game_logic(self, mock_server: Mock) -> ServerGameLogic:
        """Create ServerGameLogic instance with mock server."""
        return ServerGameLogic(server=mock_server)

    def test_initialization(self, game_logic: ServerGameLogic) -> None:
        """Test ServerGameLogic is initialized correctly."""
        assert game_logic.sessions == {}
        assert game_logic.client_to_session == {}
        assert game_logic.next_session_id == 1

    def test_find_or_create_waiting_session_creates_new(
        self, game_logic: ServerGameLogic
    ) -> None:
        """Test creating a new session when none exist."""
        session = game_logic._find_or_create_waiting_session()  # noqa: SLF001

        assert session.session_id == 1
        assert session.state == SessionState.WAITING_FOR_PLAYERS
        assert game_logic.next_session_id == 2
        assert 1 in game_logic.sessions

    def test_find_or_create_waiting_session_reuses_existing(
        self, game_logic: ServerGameLogic
    ) -> None:
        """Test reusing an existing waiting session."""
        # Create first session with 2 players
        session1 = game_logic._find_or_create_waiting_session()  # noqa: SLF001
        session1.add_player('client1')
        session1.add_player('client2')

        # Should return the same session
        session2 = game_logic._find_or_create_waiting_session()  # noqa: SLF001
        assert session1 is session2
        assert game_logic.next_session_id == 2  # No new session created

    def test_find_or_create_waiting_session_creates_when_full(
        self, game_logic: ServerGameLogic
    ) -> None:
        """Test creating a new session when existing session is full."""
        # Create and fill first session
        session1 = game_logic._find_or_create_waiting_session()  # noqa: SLF001
        for i in range(4):
            session1.add_player(f'client{i}')
        session1.state = SessionState.PLAYING

        # Should create a new session
        session2 = game_logic._find_or_create_waiting_session()  # noqa: SLF001
        assert session1 is not session2
        assert session2.session_id == 2
        assert game_logic.next_session_id == 3

    def test_handle_join_first_player(self, game_logic: ServerGameLogic) -> None:
        """Test first player joining creates a session and sends waiting message."""
        game_logic._handle_join('client1')  # noqa: SLF001

        # Check session was created
        assert len(game_logic.sessions) == 1
        session = game_logic.sessions[1]
        assert session.player_count() == 1
        assert 'client1' in session.client_ids
        assert game_logic.client_to_session['client1'] == 1

        # Check waiting message was sent
        assert not game_logic.server.send_queue.empty()
        client_ids, msg_bytes = game_logic.server.send_queue.get_nowait()
        msg = json.loads(msg_bytes.decode().strip())
        assert msg['type'] == 'waiting'
        assert msg['player_count'] == 1
        assert client_ids == ['client1']

    def test_handle_join_multiple_players(self, game_logic: ServerGameLogic) -> None:
        """Test multiple players joining the same session."""
        game_logic._handle_join('client1')  # noqa: SLF001
        game_logic._handle_join('client2')  # noqa: SLF001
        game_logic._handle_join('client3')  # noqa: SLF001

        # All should be in the same session
        assert len(game_logic.sessions) == 1
        session = game_logic.sessions[1]
        assert session.player_count() == 3
        assert session.state == SessionState.WAITING_FOR_PLAYERS

    def test_handle_join_fourth_player_starts_game(
        self, game_logic: ServerGameLogic
    ) -> None:
        """Test game starts when 4th player joins."""
        # Add 3 players
        for i in range(3):
            game_logic._handle_join(f'client{i}')  # noqa: SLF001
            # Clear the queue
            while not game_logic.server.send_queue.empty():
                game_logic.server.send_queue.get_nowait()

        # Add 4th player
        game_logic._handle_join('client3')  # noqa: SLF001

        # Check session state
        session = game_logic.sessions[1]
        assert session.is_full()
        assert session.state == SessionState.PLAYING

        # Check game_start message was sent
        client_ids, msg_bytes = game_logic.server.send_queue.get_nowait()
        msg = json.loads(msg_bytes.decode().strip())
        assert msg['type'] == 'game_start'
        assert len(client_ids) == 4

    def test_handle_join_assigns_correct_positions(
        self, game_logic: ServerGameLogic
    ) -> None:
        """Test players are assigned correct starting positions."""
        # Add 4 players
        for i in range(4):
            game_logic._handle_join(f'client{i}')  # noqa: SLF001

        session = game_logic.sessions[1]

        # Check positions match STARTING_POSITIONS
        for i, client_id in enumerate(session.client_ids):
            player_id = session.client_to_player[client_id]
            player = session.gamestate.players[player_id]
            assert (player.pos.x, player.pos.y) == STARTING_POSITIONS[i]

    def test_handle_leave_from_waiting_session(
        self, game_logic: ServerGameLogic
    ) -> None:
        """Test player leaving from a waiting session."""
        game_logic._handle_join('client1')  # noqa: SLF001
        game_logic._handle_join('client2')  # noqa: SLF001

        # Clear queue
        while not game_logic.server.send_queue.empty():
            game_logic.server.send_queue.get_nowait()

        # Client1 leaves
        game_logic._handle_leave('client1')  # noqa: SLF001

        # Check session updated
        session = game_logic.sessions[1]
        assert session.player_count() == 1
        assert 'client1' not in session.client_ids
        assert 'client1' not in game_logic.client_to_session

        # Check updated waiting message was sent
        _client_ids, msg_bytes = game_logic.server.send_queue.get_nowait()
        msg = json.loads(msg_bytes.decode().strip())
        assert msg['type'] == 'waiting'
        assert msg['player_count'] == 1

    def test_handle_leave_from_playing_session(
        self, game_logic: ServerGameLogic
    ) -> None:
        """Test player leaving from a playing session ends the game."""
        # Start a game with 4 players
        for i in range(4):
            game_logic._handle_join(f'client{i}')  # noqa: SLF001

        # Clear queue
        while not game_logic.server.send_queue.empty():
            game_logic.server.send_queue.get_nowait()

        session = game_logic.sessions[1]
        assert session.state == SessionState.PLAYING

        # Client leaves during game
        game_logic._handle_leave('client0')  # noqa: SLF001

        # Check game_over was sent
        _client_ids, msg_bytes = game_logic.server.send_queue.get_nowait()
        msg = json.loads(msg_bytes.decode().strip())
        assert msg['type'] == 'game_over'

        # Session should be removed
        assert 1 not in game_logic.sessions

    def test_handle_leave_empty_session_removed(
        self, game_logic: ServerGameLogic
    ) -> None:
        """Test empty session is removed when last player leaves."""
        game_logic._handle_join('client1')  # noqa: SLF001
        assert 1 in game_logic.sessions

        game_logic._handle_leave('client1')  # noqa: SLF001

        # Session should be removed
        assert 1 not in game_logic.sessions

    def test_handle_input_updates_player_position(
        self, game_logic: ServerGameLogic
    ) -> None:
        """Test player input updates their position in the game state."""
        # Start a game
        for i in range(4):
            game_logic._handle_join(f'client{i}')  # noqa: SLF001

        session = game_logic.sessions[1]
        player_id = session.client_to_player['client0']
        initial_x = session.gamestate.players[player_id].pos.x
        initial_y = session.gamestate.players[player_id].pos.y

        # Send input (movement is multiplied by 5 in server logic)
        game_logic._handle_input('client0', {'dx': 5, 'dy': 10})  # noqa: SLF001

        # Check position updated (dx*5, dy*5)
        new_pos = session.gamestate.players[player_id].pos
        assert new_pos.x == initial_x + 25
        assert new_pos.y == initial_y + 50

    def test_multiple_concurrent_sessions(self, game_logic: ServerGameLogic) -> None:
        """Test multiple game sessions can run concurrently."""
        # Fill first session
        for i in range(4):
            game_logic._handle_join(f'session1_client{i}')  # noqa: SLF001

        # Start second session
        for i in range(4):
            game_logic._handle_join(f'session2_client{i}')  # noqa: SLF001

        # Should have 2 sessions
        assert len(game_logic.sessions) == 2
        assert game_logic.sessions[1].is_full()
        assert game_logic.sessions[2].is_full()
        assert game_logic.sessions[1].state == SessionState.PLAYING
        assert game_logic.sessions[2].state == SessionState.PLAYING

    def test_process_updates_handles_messages(
        self, game_logic: ServerGameLogic
    ) -> None:
        """Test process_updates handles different message types."""
        # Queue some messages
        game_logic.server.receive_queue = asyncio.Queue()
        game_logic.server.receive_queue.put_nowait(('client1', {'type': 'join'}))
        game_logic.server.receive_queue.put_nowait(('client2', {'type': 'join'}))
        game_logic.server.receive_queue.put_nowait(
            ('client1', {'type': 'input', 'dx': 5, 'dy': 0})
        )

        # Process updates
        game_logic.process_updates()

        # Check results
        assert len(game_logic.sessions) == 1
        session = game_logic.sessions[1]
        assert session.player_count() == 2

    def test_process_updates_broadcasts_state_to_playing_sessions(
        self, game_logic: ServerGameLogic
    ) -> None:
        """Test that game state is broadcast to all playing sessions."""
        # Start a game
        for i in range(4):
            game_logic._handle_join(f'client{i}')  # noqa: SLF001

        # Clear queues and set up receive_queue properly
        while not game_logic.server.send_queue.empty():
            game_logic.server.send_queue.get_nowait()
        # Ensure receive_queue exists and is empty
        game_logic.server.receive_queue = asyncio.Queue()

        # Process updates (should broadcast state)
        game_logic.process_updates()

        # Should have sent state message
        assert not game_logic.server.send_queue.empty()
        client_ids, msg_bytes = game_logic.server.send_queue.get_nowait()
        msg = json.loads(msg_bytes.decode().strip())
        assert msg['type'] == 'state'
        assert 'players' in msg
        assert len(client_ids) == 4
