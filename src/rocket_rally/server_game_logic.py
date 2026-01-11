# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Server Game Logic."""

from __future__ import annotations

import asyncio
import json
from enum import Enum, auto
from typing import TYPE_CHECKING, cast

from rocket_rally.gamestate import (
    Gamestate,
    Player,
    SimpleBall,
    gamestate_to_json,
)
from rocket_rally.gui import PlayingGame
from rocket_rally.logic import handle_all_car_collisions, reset_game

if TYPE_CHECKING:
    from rocket_rally.message_format import (
        GameOverMessage,
        GameStartMessage,
        InputMessage,
        ServerToClientMessage,
        WaitingMessage,
    )
    from rocket_rally.server import Server

# Starting positions for 4 players
STARTING_POSITIONS = [
    (200, 150),
    (600, 150),
    (200, 450),
    (600, 450),
]


class PlayerID(Enum):
    """Player id enum."""

    p1 = 0
    p2 = 1
    p3 = 2
    p4 = 3


class SessionState(Enum):
    """Session state machine states.

    NOTE: this is only for the single Game Session and not the server state machine.
    """

    WAITING_FOR_PLAYERS = auto()
    PLAYING = auto()
    GAME_OVER = auto()


class GameSession:
    """A game session that hosts up to 4 players."""

    def __init__(self, session_id: int) -> None:
        """Initialize a game session."""
        self.session_id = session_id
        self.state = SessionState.WAITING_FOR_PLAYERS
        self.client_to_player: dict[str, str] = {}  # client_id -> player_id (p1, p2, etc.)
        self.gamestate = Gamestate({}, SimpleBall(), 0)
        self.physics = PlayingGame()

    def add_player(self, client_id: str) -> str:
        """Add a player to the session. Returns the player ID.

        Raises:
            ValueError: If the client is already in the session or session is full.
        """
        if client_id in self.client_to_player:
            msg = f'Client {client_id} is already in the session'
            raise ValueError(msg)

        taken = set(self.client_to_player.values())

        # Find first available player ID using next similar to what we did in lecture
        pid_enum = next(
            (pid for pid in PlayerID if pid.name not in taken),
            None,
        )
        if pid_enum is None:
            msg = 'Session is full'
            raise ValueError(msg)

        pid = pid_enum.name
        idx = pid_enum.value  # 0-based, matches STARTING_POSITIONS

        self.client_to_player[client_id] = pid

        self.gamestate.players[pid] = p = Player(pid)
        p.pos.x, p.pos.y = STARTING_POSITIONS[idx]

        return pid

    def remove_player(self, client_id: str) -> None:
        """Remove a player from the session.

        Raises:
            ValueError: If the client is not in the session.
        """
        if client_id not in self.client_to_player:
            msg = f'Client {client_id} is not in the session'
            raise ValueError(msg)

        player_id = self.client_to_player.pop(client_id)
        self.gamestate.players.pop(player_id, None)

    def is_full(self) -> bool:
        """Check if session has 4 players."""
        return len(self.client_to_player) >= 4

    def is_empty(self) -> bool:
        """Check if session has no players."""
        return len(self.client_to_player) == 0

    def player_count(self) -> int:
        """Get current player count."""
        return len(self.client_to_player)


class ServerGameLogic:
    """Server Game Logic class handling sessions and game state updates."""

    def __init__(self, server: Server) -> None:
        """Initialize the server game logic."""
        self.server = server
        self.sessions: set[GameSession] = set()  # all active sessions
        self.client_to_session: dict[str, GameSession] = {}  # client_id -> session directly
        self.next_session_id = 1  # we start at 1

    def _find_or_create_waiting_session(self) -> GameSession:
        """Find an existing waiting session or create a new one."""
        # Look for a session that is waiting and not full
        for session in self.sessions:
            if session.state == SessionState.WAITING_FOR_PLAYERS and not session.is_full():
                return session

        # Otherwise, create new session
        session = GameSession(self.next_session_id)
        self.sessions.add(session)
        self.next_session_id += 1
        return session

    def _send_to_session(self, session: GameSession, msg: ServerToClientMessage) -> None:
        """Send a message to all clients in a session."""
        # As defined in Issue #22, we mark the end of the message with a newline
        msg_bytes = (json.dumps(msg) + '\n').encode()
        self.server.send_queue.put_nowait((list(session.client_to_player.keys()), msg_bytes))

    def _send_to_client(self, client_id: str, msg: ServerToClientMessage) -> None:
        """Send a message to a specific client."""
        # As defined in Issue #22, we mark the end of the message with a newline
        msg_bytes = (json.dumps(msg) + '\n').encode()
        self.server.send_queue.put_nowait(([client_id], msg_bytes))

    def _handle_join(self, client_id: str) -> None:
        """Handle a client joining."""
        # just for debugging
        print(f'Processing join for {client_id}')

        # Find or create a session and store reference to it
        session = self._find_or_create_waiting_session()
        session.add_player(client_id)
        self.client_to_session[client_id] = session

        count = session.player_count()
        print(f'Client {client_id} joined session {session.session_id} ({count}/4)')

        # Check if session is now full
        if session.is_full():
            # Start the game
            session.state = SessionState.PLAYING
            session.physics.init_window()
            game_start_msg: GameStartMessage = {'type': 'game_start'}
            self._send_to_session(session, game_start_msg)
            print(f'Session {session.session_id} started!')
        else:
            # Send waiting status to all players in session and add player count to it
            waiting_msg: WaitingMessage = {
                'type': 'waiting',
                'player_count': session.player_count(),
            }
            self._send_to_session(session, waiting_msg)

    def _handle_leave(self, client_id: str) -> None:
        """Handle a client leaving during the playing state and waiting state."""
        session = self.client_to_session.pop(client_id, None)
        if session is None:
            return

        print(f'Client {client_id} left session {session.session_id}')

        if session.state == SessionState.PLAYING:
            # Game was in progress - end it for everyone
            session.state = SessionState.GAME_OVER
            session.remove_player(client_id)

            # Notify remaining players
            game_over_msg: GameOverMessage = {'type': 'game_over', 'reason': 'player_left'}
            self._send_to_session(session, game_over_msg)

            # Clean up remaining players from tracking
            for remaining_client in session.client_to_player:
                self.client_to_session.pop(remaining_client, None)

            # Remove session, using discard according to this: https://discuss.python.org/t/sets-discard-vs-remove/12269
            self.sessions.discard(session)
            print(f'Session {session.session_id} ended (player left)')

        elif session.state == SessionState.WAITING_FOR_PLAYERS:
            # Still waiting - just remove the player
            session.remove_player(client_id)

            if session.is_empty():
                # Remove empty session
                self.sessions.discard(session)
                print(f'Session {session.session_id} removed (empty)')
            else:
                # Update remaining players
                waiting_msg: WaitingMessage = {
                    'type': 'waiting',
                    'player_count': session.player_count(),
                }
                self._send_to_session(session, waiting_msg)

    def _handle_input(self, client_id: str, msg: InputMessage) -> None:
        """Handle player input."""
        session = self.client_to_session.get(client_id)
        if session is None or session.state != SessionState.PLAYING:
            return

        player_id = session.client_to_player.get(client_id)
        if player_id is None or player_id not in session.gamestate.players:
            return

        # Apply movement
<<<<<<< HEAD
        # NOTE: @daniel and @adrian, pls improve this later
        dx, dy = msg['dx'], msg['dy']
        car = session.physics.cars[PlayerID[player_id].value]
        if dy == -1:
            car.accelerate(0.3)
        if dy == 1:
            car.accelerate(-0.2)
        if dx == -1:
            car.turn(-4.0)
        if dx == 1:
            car.turn(4.0)
=======
        if 'dx' in msg and isinstance(msg['dx'], (int, float)):
            if msg['dy'] == -1:
                session.physics.cars[PlayerID[player_id].value].accelerate(0.1)
            if msg['dy'] == 1:
                session.physics.cars[PlayerID[player_id].value].accelerate(-0.05)
        if 'dy' in msg and isinstance(msg['dy'], (int, float)):
            if msg['dx'] == -1:
                session.physics.cars[PlayerID[player_id].value].turn(-4.0)
            if msg['dx'] == 1:
                session.physics.cars[PlayerID[player_id].value].turn(4.0)
>>>>>>> b0d02fc (Adjust wall positions and car speed parameters)

    def process_updates(self) -> None:
        """Process game updates.

        This function is called at the end of each game loop iteration.
        It gets and processes all incoming messages on the server that are in the receive queue
        until it is empty. Then, it broadcasts the game state to all playing sessions.
        """
        # Process all pending messages
        try:
            while True:
                client_id, msg = self.server.receive_queue.get_nowait()
                msg_type = msg.get('type')
                match msg_type:  # pylint: disable=match-case-missing-default
                    case 'join':
                        self._handle_join(client_id)
                    case 'leave':
                        self._handle_leave(client_id)
                    case 'input':
                        self._handle_input(client_id, cast('InputMessage', msg))
        except asyncio.QueueEmpty:
            pass

        # Broadcast state to all playing sessions
        for session in self.sessions:
            if session.state == SessionState.PLAYING:
                self.update_session(session)
                # using our helper function to convert the game state to a json string
                state_msg = gamestate_to_json(session.gamestate)
                # we can put one item as tuple in the send queue at once
                # here for all clients get the same message at once
                self.server.send_queue.put_nowait(
                    (list(session.client_to_player.keys()), state_msg.encode())
                )

    def update_session(self, session: GameSession) -> None:
        """Updates physics of a session."""
        session.physics.ball.update()

        for g in session.physics.goals:
            if g.check_for_goal(session.physics.ball):
                session.physics.ball = reset_game(
                    session.physics.screen_width,
                    session.physics.screen_height,
                    session.physics.ball_image,
                    session.physics.car_group,
                    session.physics.start_positions,
                )

        session.physics.ball.handle_ball_wall_collisions(session.physics.walls)

        for c in session.physics.car_group:
            c.update()
            c.handle_car_wall_collision(session.physics.walls)
            c.handle_car_ball_collision(session.physics.ball)
            handle_all_car_collisions(session.physics.car_group)

        for i, car in enumerate(session.physics.cars, start=1):
            pid = f'p{i}'
            if pid in session.gamestate.players:
                session.gamestate.players[pid].pos.x = car.position.x
                session.gamestate.players[pid].pos.y = car.position.y
                session.gamestate.players[pid].vel.x = car.velocity.x
                session.gamestate.players[pid].vel.y = car.velocity.y
                session.gamestate.players[pid].hea = car.heading
                session.gamestate.players[pid].spe = car.speed

        session.gamestate.ball.pos.x = session.physics.ball.pos.x
        session.gamestate.ball.pos.y = session.physics.ball.pos.y
        session.gamestate.ball.vel.x = session.physics.ball.vel.x
        session.gamestate.ball.vel.y = session.physics.ball.vel.y

    async def run_logic_loop(self) -> None:
        """Run the game logic loop at a fixed tick rate.

        The server runs at 60 ticks per second to match client frame rate.
        """
        tick_rate = 60  # ticks per second (match client FPS)
        tick_interval = 1.0 / tick_rate  # important to make it float
        try:
            while not self.server.stop_event.is_set():
                self.process_updates()
                # Give control back to the event loop for broadcasting usw
                await asyncio.sleep(tick_interval)  # ~16.67ms per tick at 60 TPS
        except asyncio.CancelledError:
            pass
