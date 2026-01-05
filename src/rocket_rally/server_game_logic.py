# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Server Game Logic."""

from __future__ import annotations

import asyncio
import json
from enum import Enum, auto
from typing import TYPE_CHECKING

from rocket_rally.gamestate import Gamestate, Player, SimpleBall, gamestate_to_json
from rocket_rally.gui import PlayingGame
from rocket_rally.logic import handle_all_car_collisions, reset_game

if TYPE_CHECKING:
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
        self.client_ids: list[str] = []  # Ordered list of client IDs (their ips/ports)
        self.client_to_player: dict[str, str] = {}  # client_id -> player_id (p1, p2, etc.)
        self.gamestate = Gamestate({}, SimpleBall(), 0)
        self.physics = PlayingGame()

    def add_player(self, client_id: str) -> str:
        """Add a player to the session. Returns the player ID."""
        all_pids = [(i, f'p{i}') for i in range(1, 5)]
        taken = set(self.client_to_player.values())

        for pid in all_pids:
            if pid[1] not in taken:
                # player_index is 1-based, list is 0-based
                player_index, player_id = pid[0] - 1, pid[1]
                break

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
        self.next_session_id = 1  # we start at 1

    def _find_or_create_waiting_session(self) -> GameSession:
        """Find an existing waiting session or create a new one."""
        # Look for a session that is waiting and not full
        for session in self.sessions.values():
            if session.state == SessionState.WAITING_FOR_PLAYERS and not session.is_full():
                return session

        # Otherwise, create new session
        session = GameSession(self.next_session_id)
        self.sessions[self.next_session_id] = session
        self.next_session_id += 1  # important fix: increment after each session.
        return session

    def _send_to_session(self, session: GameSession, msg: dict[str, object]) -> None:
        """Send a message to all clients in a session."""
        # As defined in Issue #22, we mark the end of the message with a newline
        msg_bytes = (json.dumps(msg) + '\n').encode()
        self.server.send_queue.put_nowait((list(session.client_ids), msg_bytes))

    def _send_to_client(self, client_id: str, msg: dict[str, object]) -> None:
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
        self.client_to_session[client_id] = session.session_id

        count = session.player_count()
        print(f'Client {client_id} joined session {session.session_id} ({count}/4)')

        # Check if session is now full
        if session.is_full():
            # Start the game
            session.state = SessionState.PLAYING
            session.physics.init_window()
            self._send_to_session(session, {'type': 'game_start'})
            print(f'Session {session.session_id} started!')
        else:
            # Send waiting status to all players in session and add player count to it
            self._send_to_session(
                session, {'type': 'waiting', 'player_count': session.player_count()}
            )

    def _handle_leave(self, client_id: str) -> None:
        """Handle a client leaving during the playing state and waiting state."""
        # https://www.w3schools.com/python/gloss_python_remove_dictionary_items.asp
        # used several times throughout the code
        session_id = self.client_to_session.pop(client_id, None)
        if session_id is None:
            return

        session = self.sessions[session_id]
        if session is None:
            return

        print(f'Client {client_id} left session {session_id}')

        if session.state == SessionState.PLAYING:
            # Game was in progress - end it for everyone
            session.state = SessionState.GAME_OVER
            session.remove_player(client_id)

            # Notify remaining players
            self._send_to_session(session, {'type': 'game_over', 'reason': 'player_left'})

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
                self._send_to_session(
                    session, {'type': 'waiting', 'player_count': session.player_count()}
                )

    def _handle_input(self, client_id: str, msg: dict[str, object]) -> None:
        """Handle player input."""
        # The following three checks were suggested by ChatGPT
        # first check if the client is in a session
        session_id = self.client_to_session[client_id]
        if session_id is None:
            return
        # Then check if the session is in the playing state
        session = self.sessions[session_id]
        if session is None or session.state != SessionState.PLAYING:
            return
        # Double check that the player_id exsists and is contained in gamestate
        player_id = session.client_to_player[client_id]
        if player_id is None or player_id not in session.gamestate.players:
            return

        # Apply movement
        # NOTE: @daniel and @adrian, pls improve this later
        if 'dx' in msg and isinstance(msg['dx'], (int, float)):
            if msg['dy'] == -1:
                session.physics.cars[PlayerID[player_id].value].accelerate(0.3)
            if msg['dy'] == 1:
                session.physics.cars[PlayerID[player_id].value].accelerate(-0.2)
        if 'dy' in msg and isinstance(msg['dy'], (int, float)):
            if msg['dx'] == -1:
                session.physics.cars[PlayerID[player_id].value].turn(-4.0)
            if msg['dx'] == 1:
                session.physics.cars[PlayerID[player_id].value].turn(4.0)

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
                match msg_type: # pylint: disable=match-case-missing-default
                    case 'join':
                        self._handle_join(client_id)
                    case 'leave':
                        self._handle_leave(client_id)
                    case 'input':
                        self._handle_input(client_id, msg)
        except asyncio.QueueEmpty:
            pass

        # Broadcast state to all playing sessions
        for session in self.sessions.values():
            if session.state == SessionState.PLAYING:
                self.update_session(session)
                # using our helper function to convert the game state to a json string
                state_msg = gamestate_to_json(session.gamestate)
                # we can put one item as tuple in the send queue at once
                # here for all clients get the same message at once
                self.server.send_queue.put_nowait((list(session.client_ids), state_msg.encode()))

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
