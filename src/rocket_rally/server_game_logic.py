# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Server Game Logic."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Protocol

from rocket_rally.gamestate import FloatVec, Gamestate, Player, SimpleBall, gamestate_to_json


class ServerProtocol(Protocol):
    """Protocol defining the interface ServerGameLogic expects from Server."""

    receive_queue: asyncio.Queue[tuple[str, dict[str, object]]]
    stop_event: asyncio.Event

    def send_to_client(self, client_id: str, msg: bytes) -> None:
        """Queue a message to send to a specific client."""
        ...

PLAYERS_PER_GAME = 4


class GameSessionState(Enum):
    """Game session states."""

    WAITING_FOR_PLAYERS = auto()
    PLAYING = auto()
    GAME_OVER = auto()


@dataclass
class GameSession:
    """A game session hosting up to 4 players."""

    session_id: int
    state: GameSessionState = GameSessionState.WAITING_FOR_PLAYERS
    players: dict[str, list[int]] = field(default_factory=dict)

    def is_full(self) -> bool:
        """Check if session is full."""
        return len(self.players) >= PLAYERS_PER_GAME

    def add_player(self, client_id: str) -> None:
        """Add a player to the session."""
        # Assign starting positions based on player count
        start_positions = [(200, 150), (600, 150), (200, 450), (600, 450)]
        idx = len(self.players)
        self.players[client_id] = list(start_positions[idx])

    def remove_player(self, client_id: str) -> None:
        """Remove a player from the session."""
        self.players.pop(client_id, None)


class ServerGameLogic:
    """Server Game Logic class handling multiple game sessions."""

    def __init__(self, server: ServerProtocol) -> None:
        """Initialize the server game logic."""
        self.server = server
        self.sessions: dict[int, GameSession] = {}
        self.client_to_session: dict[str, int] = {}
        self.client_to_player: dict[str, str] = {}  # Maps client_id to player_id (p1, p2, etc.)
        # Initialize ball at center of screen (800x600)
        center_ball = SimpleBall(pos=FloatVec(400, 300), vel=FloatVec(0, 0))
        self.gamestate = Gamestate({}, center_ball, 0)
        self.next_session_id = 0

    def _get_or_create_waiting_session(self) -> GameSession:
        """Get an existing waiting session or create a new one."""
        for session in self.sessions.values():
            if (
                session.state == GameSessionState.WAITING_FOR_PLAYERS
                and not session.is_full()
            ):
                return session

        # Create new session
        session = GameSession(session_id=self.next_session_id)
        self.sessions[self.next_session_id] = session
        self.next_session_id += 1
        return session

    def _handle_join(self, client_id: str) -> None:
        """Handle a player joining."""
        session = self._get_or_create_waiting_session()
        session.add_player(client_id)
        self.client_to_session[client_id] = session.session_id

        # Assign player ID (p1, p2, p3, p4)
        player_id = f'p{len(session.players)}'
        self.client_to_player[client_id] = player_id

        # Add player to gamestate with starting position
        start_positions = [(200, 150), (600, 150), (200, 450), (600, 450)]
        idx = len(session.players) - 1
        start_pos = start_positions[idx]
        self.gamestate.players[player_id] = Player(
            id=player_id,
            pos=FloatVec(float(start_pos[0]), float(start_pos[1])),
            vel=FloatVec(0, 0),
        )

        print(
            f'Player {client_id} ({player_id}) joined session {session.session_id} '
            f'({len(session.players)}/{PLAYERS_PER_GAME})'
        )

        # Notify all players in session about waiting status
        self._broadcast_to_session(
            session,
            {
                'type': 'waiting',
                'player_count': len(session.players),
            },
        )

        # Check if game should start
        if session.is_full():
            session.state = GameSessionState.PLAYING
            print(f'Session {session.session_id} starting!')
            self._broadcast_to_session(session, {'type': 'game_start'})

    def _handle_leave(self, client_id: str) -> None:
        """Handle a player leaving."""
        # Remove from gamestate
        pid = self.client_to_player.pop(client_id, None)
        if pid:
            self.gamestate.players.pop(pid, None)

        session_id = self.client_to_session.pop(client_id, None)
        if session_id is None:
            return

        session = self.sessions.get(session_id)
        if session is None:
            return

        session.remove_player(client_id)
        print(f'Player {client_id} left session {session_id}')

        # If session is empty, remove it
        if not session.players:
            self.sessions.pop(session_id, None)
            print(f'Session {session_id} removed (empty)')
            return

        # If game was playing, end it for remaining players
        if session.state == GameSessionState.PLAYING:
            session.state = GameSessionState.GAME_OVER
            self._broadcast_to_session(
                session, {'type': 'game_over', 'reason': 'player_left'}
            )
            # Move remaining players back to waiting
            for remaining_client in list(session.players.keys()):
                self.client_to_session.pop(remaining_client, None)
                session.remove_player(remaining_client)
            self.sessions.pop(session_id, None)
        else:
            # Still waiting, update count
            self._broadcast_to_session(
                session,
                {
                    'type': 'waiting',
                    'player_count': len(session.players),
                },
            )

    def _handle_input(self, client_id: str, msg: dict[str, object]) -> None:
        """Handle player input."""
        session_id = self.client_to_session.get(client_id)
        if session_id is None:
            return

        session = self.sessions.get(session_id)
        if session is None or session.state != GameSessionState.PLAYING:
            return

        pid = self.client_to_player.get(client_id)
        if pid is None or pid not in self.gamestate.players:
            return

        # Update gamestate player position
        if 'dx' in msg and isinstance(msg['dx'], (int, float)):
            self.gamestate.players[pid].pos.x += int(msg['dx'] * 5)
        if 'dy' in msg and isinstance(msg['dy'], (int, float)):
            self.gamestate.players[pid].pos.y += int(msg['dy'] * 5)

    def _broadcast_to_session(
        self, session: GameSession, msg: dict[str, object]
    ) -> None:
        """Broadcast a message to all players in a session."""
        msg_bytes = (json.dumps(msg) + '\n').encode()
        for client_id in session.players:
            self.server.send_to_client(client_id, msg_bytes)

    def _broadcast_game_states(self) -> None:
        """Broadcast game state to all playing sessions."""
        for session in self.sessions.values():
            if session.state == GameSessionState.PLAYING:
                state_bytes = gamestate_to_json(self.gamestate).encode()
                for client_id in session.players:
                    self.server.send_to_client(client_id, state_bytes)

    def process_updates(self) -> None:
        """Process game updates."""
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

        self._broadcast_game_states()

    async def run_logic_loop(self) -> None:
        """Run the game logic loop at ~60 ticks per second."""
        try:
            while not self.server.stop_event.is_set():
                self.process_updates()
                await asyncio.sleep(1 / 60)  # ~60 ticks per second
        except asyncio.CancelledError:
            pass
