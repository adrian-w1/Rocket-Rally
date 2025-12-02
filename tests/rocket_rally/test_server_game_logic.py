# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Tests for server game logic."""

import asyncio

from rocket_rally.server_game_logic import (
    PLAYERS_PER_GAME,
    GameSession,
    GameSessionState,
    ServerGameLogic,
)


class MockServer:
    """Mock server for testing ServerGameLogic."""

    def __init__(self) -> None:
        """Initialize mock server."""
        self.receive_queue: asyncio.Queue[tuple[str, dict[str, object]]] = asyncio.Queue()
        self.stop_event = asyncio.Event()
        self.sent_messages: list[tuple[str, bytes]] = []

    def send_to_client(self, client_id: str, msg: bytes) -> None:
        """Mock send to client."""
        self.sent_messages.append((client_id, msg))


class TestGameSession:
    """Tests for GameSession."""

    def test_new_session_is_waiting(self) -> None:
        """Test that new session is in waiting state."""
        session = GameSession(session_id=0)
        assert session.state == GameSessionState.WAITING_FOR_PLAYERS

    def test_new_session_has_no_players(self) -> None:
        """Test that new session has no players."""
        session = GameSession(session_id=0)
        assert len(session.players) == 0

    def test_is_full_returns_false_when_empty(self) -> None:
        """Test is_full returns False when empty."""
        session = GameSession(session_id=0)
        assert not session.is_full()

    def test_is_full_returns_true_when_full(self) -> None:
        """Test is_full returns True when full."""
        session = GameSession(session_id=0)
        for i in range(PLAYERS_PER_GAME):
            session.add_player(f'client_{i}')
        assert session.is_full()

    def test_add_player_assigns_position(self) -> None:
        """Test that add_player assigns a position."""
        session = GameSession(session_id=0)
        session.add_player('client_1')
        assert 'client_1' in session.players
        assert len(session.players['client_1']) == 2  # x, y position

    def test_add_multiple_players_different_positions(self) -> None:
        """Test that multiple players get different positions."""
        session = GameSession(session_id=0)
        session.add_player('client_1')
        session.add_player('client_2')
        assert session.players['client_1'] != session.players['client_2']

    def test_remove_player(self) -> None:
        """Test remove_player removes the player."""
        session = GameSession(session_id=0)
        session.add_player('client_1')
        session.remove_player('client_1')
        assert 'client_1' not in session.players

    def test_remove_nonexistent_player_no_error(self) -> None:
        """Test removing nonexistent player doesn't raise."""
        session = GameSession(session_id=0)
        session.remove_player('nonexistent')  # Should not raise


class TestServerGameLogicInit:
    """Tests for ServerGameLogic initialization."""

    def test_initial_state(self) -> None:
        """Test initial state of ServerGameLogic."""
        server = MockServer()
        logic = ServerGameLogic(server)
        assert len(logic.sessions) == 0
        assert len(logic.client_to_session) == 0
        assert len(logic.client_to_player) == 0
        assert len(logic.gamestate.players) == 0


class TestServerGameLogicJoin:
    """Tests for ServerGameLogic join handling."""

    def test_join_creates_session(self) -> None:
        """Test that join creates a session."""
        server = MockServer()
        logic = ServerGameLogic(server)
        server.receive_queue.put_nowait(('client_1', {'type': 'join'}))
        logic.process_updates()
        assert len(logic.sessions) == 1

    def test_join_creates_player_id(self) -> None:
        """Test that join creates a player ID mapping."""
        server = MockServer()
        logic = ServerGameLogic(server)
        server.receive_queue.put_nowait(('client_1', {'type': 'join'}))
        logic.process_updates()
        assert 'client_1' in logic.client_to_player
        assert logic.client_to_player['client_1'] == 'p1'

    def test_join_adds_to_gamestate(self) -> None:
        """Test that join adds player to gamestate."""
        server = MockServer()
        logic = ServerGameLogic(server)
        server.receive_queue.put_nowait(('client_1', {'type': 'join'}))
        logic.process_updates()
        assert 'p1' in logic.gamestate.players

    def test_multiple_joins_same_session(self) -> None:
        """Test that multiple joins go to same session."""
        server = MockServer()
        logic = ServerGameLogic(server)
        for i in range(3):
            server.receive_queue.put_nowait((f'client_{i}', {'type': 'join'}))
        logic.process_updates()
        assert len(logic.sessions) == 1
        session = next(iter(logic.sessions.values()))
        assert len(session.players) == 3

    def test_full_session_starts_game(self) -> None:
        """Test that full session starts game."""
        server = MockServer()
        logic = ServerGameLogic(server)
        for i in range(PLAYERS_PER_GAME):
            server.receive_queue.put_nowait((f'client_{i}', {'type': 'join'}))
        logic.process_updates()
        session = next(iter(logic.sessions.values()))
        assert session.state == GameSessionState.PLAYING

    def test_join_sends_waiting_message(self) -> None:
        """Test that join sends waiting message."""
        server = MockServer()
        logic = ServerGameLogic(server)
        server.receive_queue.put_nowait(('client_1', {'type': 'join'}))
        logic.process_updates()
        assert len(server.sent_messages) > 0
        # First message should be waiting notification
        _, msg_bytes = server.sent_messages[0]
        assert b'waiting' in msg_bytes


class TestServerGameLogicLeave:
    """Tests for ServerGameLogic leave handling."""

    def test_leave_removes_from_session(self) -> None:
        """Test that leave removes player from session."""
        server = MockServer()
        logic = ServerGameLogic(server)
        server.receive_queue.put_nowait(('client_1', {'type': 'join'}))
        server.receive_queue.put_nowait(('client_2', {'type': 'join'}))
        logic.process_updates()
        server.sent_messages.clear()

        server.receive_queue.put_nowait(('client_1', {'type': 'leave'}))
        logic.process_updates()
        session = next(iter(logic.sessions.values()))
        assert 'client_1' not in session.players

    def test_leave_removes_from_gamestate(self) -> None:
        """Test that leave removes player from gamestate."""
        server = MockServer()
        logic = ServerGameLogic(server)
        server.receive_queue.put_nowait(('client_1', {'type': 'join'}))
        logic.process_updates()

        server.receive_queue.put_nowait(('client_1', {'type': 'leave'}))
        logic.process_updates()
        assert 'p1' not in logic.gamestate.players

    def test_leave_empty_session_removes_session(self) -> None:
        """Test that leaving empty session removes it."""
        server = MockServer()
        logic = ServerGameLogic(server)
        server.receive_queue.put_nowait(('client_1', {'type': 'join'}))
        logic.process_updates()

        server.receive_queue.put_nowait(('client_1', {'type': 'leave'}))
        logic.process_updates()
        assert len(logic.sessions) == 0


class TestServerGameLogicInput:
    """Tests for ServerGameLogic input handling."""

    def test_input_updates_gamestate(self) -> None:
        """Test that input updates gamestate."""
        server = MockServer()
        logic = ServerGameLogic(server)
        # Join 4 players to start game
        for i in range(PLAYERS_PER_GAME):
            server.receive_queue.put_nowait((f'client_{i}', {'type': 'join'}))
        logic.process_updates()

        initial_x = logic.gamestate.players['p1'].pos.x
        server.receive_queue.put_nowait(('client_0', {'type': 'input', 'dx': 1, 'dy': 0}))
        logic.process_updates()
        assert logic.gamestate.players['p1'].pos.x == initial_x + 5

    def test_input_ignored_when_not_playing(self) -> None:
        """Test that input is ignored when not playing."""
        server = MockServer()
        logic = ServerGameLogic(server)
        server.receive_queue.put_nowait(('client_1', {'type': 'join'}))
        logic.process_updates()

        initial_x = logic.gamestate.players['p1'].pos.x
        server.receive_queue.put_nowait(('client_1', {'type': 'input', 'dx': 1, 'dy': 0}))
        logic.process_updates()
        # Position should not change since game hasn't started
        assert logic.gamestate.players['p1'].pos.x == initial_x


class TestServerGameLogicBroadcast:
    """Tests for ServerGameLogic broadcast."""

    def test_broadcast_sends_to_all_players_in_session(self) -> None:
        """Test that broadcast sends to all players."""
        server = MockServer()
        logic = ServerGameLogic(server)
        # Join 4 players to start game
        for i in range(PLAYERS_PER_GAME):
            server.receive_queue.put_nowait((f'client_{i}', {'type': 'join'}))
        logic.process_updates()
        server.sent_messages.clear()

        # Process updates triggers broadcast
        logic.process_updates()

        # Should have sent state to all 4 players
        assert len(server.sent_messages) == PLAYERS_PER_GAME
