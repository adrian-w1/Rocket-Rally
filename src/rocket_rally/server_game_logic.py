# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Server Game Logic."""

from __future__ import annotations

import asyncio
import json
from enum import Enum, auto
from typing import TYPE_CHECKING

from rocket_rally.gamestate import Gamestate, Player, SimpleBall, gamestate_to_json

if TYPE_CHECKING:
    from rocket_rally.server import Server

# Starting positions for 4 players
STARTING_POSITIONS = [
    (200, 150),
    (600, 150),
    (200, 450),
    (600, 450),
]


class SessionState(Enum):
    """Session state machine states."""

    WAITING_FOR_PLAYERS = auto()
    PLAYING = auto()
    GAME_OVER = auto()


class GameSession:
    """A game session that hosts up to 4 players."""

    def __init__(self, session_id: int) -> None:
        """Initialize a game session."""
        self.session_id = session_id
        self.state = SessionState.WAITING_FOR_PLAYERS
        self.client_ids: list[str] = []  # Ordered list of client IDs
        self.client_to_player: dict[str, str] = {}  # client_id -> player_id (p1, p2, etc.)
        self.gamestate = Gamestate({}, SimpleBall(), 0)

    def add_player(self, client_id: str) -> str:
        """Add a player to the session. Returns the player ID."""
        player_index = len(self.client_ids)
        player_id = f'p{player_index + 1}'

        self.client_ids.append(client_id)
        self.client_to_player[client_id] = player_id

        # Create player at starting position
        x, y = STARTING_POSITIONS[player_index]
        self.gamestate.players[player_id] = Player(player_id)
        self.gamestate.players[player_id].pos.x = x
        self.gamestate.players[player_id].pos.y = y

        return player_id

    def remove_player(self, client_id: str) -> None:
        """Remove a player from the session."""
        if client_id in self.client_ids:
            self.client_ids.remove(client_id)
        player_id = self.client_to_player.pop(client_id, None)
        if player_id:
            self.gamestate.players.pop(player_id, None)

    def is_full(self) -> bool:
        """Check if session has 4 players."""
        return len(self.client_ids) >= 4

    def is_empty(self) -> bool:
        """Check if session has no players."""
        return len(self.client_ids) == 0

    def player_count(self) -> int:
        """Get current player count."""
        return len(self.client_ids)


class ServerGameLogic:
    """Server Game Logic class handling sessions and game state updates."""

    def __init__(self, server: Server) -> None:
        """Initialize the server game logic."""
        self.server = server
        self.sessions: dict[int, GameSession] = {}  # session_id -> session
        self.client_to_session: dict[str, int] = {}  # client_id -> session_id
        self.next_session_id = 1

    def _find_or_create_waiting_session(self) -> GameSession:
        """Find an existing waiting session or create a new one."""
        # Look for a session that is waiting and not full
        for session in self.sessions.values():
            if session.state == SessionState.WAITING_FOR_PLAYERS and not session.is_full():
                return session

        # Create new session
        session = GameSession(self.next_session_id)
        self.sessions[self.next_session_id] = session
        self.next_session_id += 1
        return session

    def _send_to_session(self, session: GameSession, msg: dict[str, object]) -> None:
        """Send a message to all clients in a session."""
        msg_bytes = (json.dumps(msg) + '\n').encode()
        self.server.send_queue.put_nowait((list(session.client_ids), msg_bytes))

    def _send_to_client(self, client_id: str, msg: dict[str, object]) -> None:
        """Send a message to a specific client."""
        msg_bytes = (json.dumps(msg) + '\n').encode()
        self.server.send_queue.put_nowait(([client_id], msg_bytes))

    def _handle_join(self, client_id: str) -> None:
        """Handle a client joining."""
        print(f'Processing join for {client_id}')

        # Find or create a session
        session = self._find_or_create_waiting_session()
        session.add_player(client_id)
        self.client_to_session[client_id] = session.session_id

        count = session.player_count()
        print(f'Client {client_id} joined session {session.session_id} ({count}/4)')

        # Check if session is now full
        if session.is_full():
            # Start the game
            session.state = SessionState.PLAYING
            self._send_to_session(session, {'type': 'game_start'})
            print(f'Session {session.session_id} started!')
        else:
            # Send waiting status to all players in session
            self._send_to_session(session, {
                'type': 'waiting',
                'player_count': session.player_count()
            })

    def _handle_leave(self, client_id: str) -> None:
        """Handle a client leaving."""
        session_id = self.client_to_session.pop(client_id, None)
        if session_id is None:
            return

        session = self.sessions.get(session_id)
        if session is None:
            return

        print(f'Client {client_id} left session {session_id}')

        if session.state == SessionState.PLAYING:
            # Game was in progress - end it for everyone
            session.state = SessionState.GAME_OVER
            session.remove_player(client_id)

            # Notify remaining players
            self._send_to_session(session, {
                'type': 'game_over',
                'reason': 'player_left'
            })

            # Clean up remaining players from tracking
            for remaining_client in list(session.client_ids):
                self.client_to_session.pop(remaining_client, None)

            # Remove session
            self.sessions.pop(session_id, None)
            print(f'Session {session_id} ended (player left)')

        elif session.state == SessionState.WAITING_FOR_PLAYERS:
            # Still waiting - just remove the player
            session.remove_player(client_id)

            if session.is_empty():
                # Remove empty session
                self.sessions.pop(session_id, None)
                print(f'Session {session_id} removed (empty)')
            else:
                # Update remaining players
                self._send_to_session(session, {
                    'type': 'waiting',
                    'player_count': session.player_count()
                })

    def _handle_input(self, client_id: str, msg: dict[str, object]) -> None:
        """Handle player input."""
        session_id = self.client_to_session.get(client_id)
        if session_id is None:
            return

        session = self.sessions.get(session_id)
        if session is None or session.state != SessionState.PLAYING:
            return

        player_id = session.client_to_player.get(client_id)
        if player_id is None or player_id not in session.gamestate.players:
            return

        # Apply movement
        if 'dx' in msg and isinstance(msg['dx'], (int, float)):
            session.gamestate.players[player_id].pos.x += int(msg['dx'] * 5)
        if 'dy' in msg and isinstance(msg['dy'], (int, float)):
            session.gamestate.players[player_id].pos.y += int(msg['dy'] * 5)

    def process_updates(self) -> None:
        """Process game updates."""
        # Process all pending messages
        try:
            while True:
                client_id, msg = self.server.receive_queue.get_nowait()
                msg_type = msg.get('type')

                if msg_type == 'join':
                    self._handle_join(client_id)
                elif msg_type == 'leave':
                    self._handle_leave(client_id)
                elif msg_type == 'input':
                    self._handle_input(client_id, msg)
        except asyncio.QueueEmpty:
            pass

        # Broadcast state to all playing sessions
        for session in self.sessions.values():
            if session.state == SessionState.PLAYING:
                state_msg = gamestate_to_json(session.gamestate)
                self.server.send_queue.put_nowait((list(session.client_ids), state_msg.encode()))

    async def run_logic_loop(self) -> None:
        """Run the game logic loop at a fixed tick rate.

        The server runs at 60 ticks per second to match client frame rate.
        """
        tick_rate = 60  # ticks per second (match client FPS)
        tick_interval = 1.0 / tick_rate
        try:
            while not self.server.stop_event.is_set():
                self.process_updates()
                await asyncio.sleep(tick_interval)  # ~16.67ms per tick at 60 TPS
        except asyncio.CancelledError:
            pass
