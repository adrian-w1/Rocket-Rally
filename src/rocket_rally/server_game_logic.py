# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Server-side game logic module.

This module contains the ServerGameLogic class that manages game sessions,
processes client messages, and broadcasts game state updates.
"""

from __future__ import annotations

import asyncio
import json
import math
from enum import Enum
from typing import TYPE_CHECKING, cast

from rocket_rally.gamestate import (
    FloatVec,
    Gamestate,
    Player,
    Score,
    SimpleBall,
    gamestate_to_json,
)
from rocket_rally.gui import PlayingGame
from rocket_rally.logic import (
    apply_boost_to_car,
    detect_goal_side,
    handle_all_car_collisions,
    reset_game,
)
from rocket_rally.server_state import SessionState as SessionState  # noqa: PLC0414

if TYPE_CHECKING:
    from rocket_rally.message_format import (
        GameOverMessage,
        GameStartMessage,
        InputMessage,
        PlayerTeamSelection,
        ServerToClientMessage,
        TeamSelectionStateMessage,
        TeamSelectMessage,
        TeamType,
        WaitingMessage,
    )
    from rocket_rally.server import Server

# Team starting positions
LEFT_POSITIONS = [(300, 200), (300, 600)]
RIGHT_POSITIONS = [(900, 200), (900, 600)]


class PlayerID(Enum):
    """Player id enum."""

    p1 = 0
    p2 = 1
    p3 = 2
    p4 = 3


class GameSession:
    """A game session that hosts up to 4 players.

    Attributes:
        session_id: Unique identifier for this session.
        state: Current session state.
        client_to_player: Mapping of client IDs to player IDs (p1, p2, etc.).
        gamestate: Current game state for this session.
        physics: PlayingGame instance for physics simulation.
        player_teams: Mapping of player IDs to team assignments ('left' or 'right').
    """

    def __init__(self, session_id: int) -> None:
        """Initialize a game session.

        Args:
            session_id: Unique identifier for this session.
        """
        self.session_id = session_id
        self.state = SessionState.WAITING_FOR_PLAYERS
        self.client_to_player: dict[str, str] = {}  # client_id -> player_id (p1, p2, etc.)
        self.gamestate = Gamestate({}, SimpleBall(0, FloatVec(600, 400)), Score(), 0)
        self.physics = PlayingGame()
        self.player_teams: dict[str, TeamType] = {}  # Team assignments: player_id -> 'left'/'right'
        self.team_selections: dict[str, PlayerTeamSelection] = {}  # player_id -> team selection

    def add_player(self, client_id: str) -> str:
        """Add a player to the session.

        Args:
            client_id: The unique identifier of the client to add.

        Returns:
            The assigned player ID (p1, p2, p3, or p4).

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
        idx = pid_enum.value

        self.client_to_player[client_id] = pid

        self.gamestate.players[pid] = p = Player(pid)
        # Initial position (will be repositioned based on team selection)
        all_positions = LEFT_POSITIONS + RIGHT_POSITIONS
        p.pos.x, p.pos.y = all_positions[idx]

        return pid

    def remove_player(self, client_id: str) -> None:
        """Remove a player from the session.

        Args:
            client_id: The unique identifier of the client to remove.

        Raises:
            ValueError: If the client is not in the session.
        """
        if client_id not in self.client_to_player:
            msg = f'Client {client_id} is not in the session'
            raise ValueError(msg)

        player_id = self.client_to_player.pop(client_id)
        self.gamestate.players.pop(player_id, None)

    def remove_all_players(self) -> None:
        """Remove all players from the session."""
        self.client_to_player.clear()
        self.gamestate.players.clear()

    def is_full(self) -> bool:
        """Check if session has 4 players.

        Returns:
            True if the session has 4 players, False otherwise.
        """
        return len(self.client_to_player) >= 4

    def is_empty(self) -> bool:
        """Check if session has no players.

        Returns:
            True if the session has no players, False otherwise.
        """
        return len(self.client_to_player) == 0

    def player_count(self) -> int:
        """Get current player count.

        Returns:
            The number of players currently in the session.
        """
        return len(self.client_to_player)


class ServerGameLogic:
    """Server Game Logic class handling sessions and game state updates.

    Manages multiple game sessions, processes incoming client messages,
    updates game physics, and broadcasts state to connected clients.

    Attributes:
        server: Reference to the Server instance for network communication.
        sessions: Set of all active game sessions.
        client_to_session: Mapping of client IDs to their current session.
        next_session_id: Counter for generating unique session IDs.
    """

    def __init__(self, server: Server) -> None:
        """Initialize the server game logic.

        Args:
            server: The Server instance for network communication.
        """
        self.server = server
        self.sessions: set[GameSession] = set()  # all active sessions
        self.client_to_session: dict[str, GameSession] = {}  # client_id -> session directly
        self.next_session_id = 1  # we start at 1
        self.tick_rate = 60  # ticks per second (match client FPS)
        self.tick_interval = 1.0 / self.tick_rate  # important to make it float

    def _find_or_create_waiting_session(self) -> GameSession:
        """Find an existing waiting session or create a new one.

        Returns:
            A GameSession that is waiting for players and not full.
        """
        # Look for a session that is waiting and not full
        for session in self.sessions:
            if session.state == SessionState.WAITING_FOR_PLAYERS and not session.is_full():
                return session

        # Otherwise, create new session
        session = GameSession(self.next_session_id)
        session.gamestate.tick_rate = self.tick_rate
        self.sessions.add(session)
        self.next_session_id += 1
        return session

    def _send_to_session(self, session: GameSession, msg: ServerToClientMessage) -> None:
        """Send a message to all clients in a session.

        Args:
            session: The game session whose clients should receive the message.
            msg: The message to send.
        """
        # As defined in Issue #22, we mark the end of the message with a newline
        msg_bytes = (json.dumps(msg) + '\n').encode()
        self.server.send_queue.put_nowait((list(session.client_to_player.keys()), msg_bytes))

    def _send_to_client(self, client_id: str, msg: ServerToClientMessage) -> None:
        """Send a message to a specific client.

        Args:
            client_id: The unique identifier of the target client.
            msg: The message to send.
        """
        # As defined in Issue #22, we mark the end of the message with a newline
        msg_bytes = (json.dumps(msg) + '\n').encode()
        self.server.send_queue.put_nowait(([client_id], msg_bytes))

    def _handle_join(self, client_id: str) -> None:
        """Handle a client joining.

        Finds or creates a waiting session and adds the client. If the session
        becomes full, starts the game. Otherwise, broadcasts waiting status.

        Fail-safe: If client is already in a session, ignore the join request.

        Args:
            client_id: The unique identifier of the joining client.
        """
        # Fail-safe: ignore if client already in a session
        if client_id in self.client_to_session:
            print(f'Ignoring join from {client_id}: already in a session')
            return

        # just for debugging
        print(f'Processing join for {client_id}')

        # Find or create a session and store reference to it
        session = self._find_or_create_waiting_session()
        try:
            session.add_player(client_id)
        except ValueError as e:
            print(f'Error adding player {client_id}: {e}')
            return
        self.client_to_session[client_id] = session

        count = session.player_count()
        print(f'Client {client_id} joined session {session.session_id} ({count}/4)')

        # Check if session is now full
        if session.is_full():
            # Transition to team selection
            session.state = SessionState.TEAM_SELECTION
            # Initialize team selections for all players
            for pid in session.client_to_player.values():
                session.team_selections[pid] = {'team': None, 'confirmed': False}
            self._broadcast_team_selection_state(session)
            print(f'Session {session.session_id} entering team selection!')
        else:
            # Send waiting status to all players in session and add player count to it
            waiting_msg: WaitingMessage = {
                'type': 'waiting',
                'player_count': session.player_count(),
            }
            self._send_to_session(session, waiting_msg)

    def _handle_leave(self, client_id: str) -> None:
        """Handle a client leaving during the playing state and waiting state.

        If the game is in progress, ends the game for all players. If waiting,
        removes the player and updates remaining players.

        Args:
            client_id: The unique identifier of the leaving client.
        """
        session = self.client_to_session.pop(client_id, None)
        if session is None:
            return

        print(f'Client {client_id} left session {session.session_id}')

        match session.state:
            case SessionState.PLAYING:
                session.remove_player(client_id)
                self._end_session(session, 'player_left')

            case SessionState.WAITING_FOR_PLAYERS:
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

            case SessionState.TEAM_SELECTION:
                session.remove_player(client_id)
                self._end_session(session, 'player_left')

    def _broadcast_team_selection_state(self, session: GameSession) -> None:
        """Broadcast team selection state to all clients in session."""
        # Not using the send to session function here because seperate messages per client
        for client_id, player_id in session.client_to_player.items():
            msg: TeamSelectionStateMessage = {
                'type': 'team_selection',
                'teams': session.team_selections,
                'your_player_id': player_id,
            }
            self._send_to_client(client_id, msg)

    def _handle_team_select(self, client_id: str, msg: TeamSelectMessage) -> None:
        """Handle a player selecting a team."""
        session = self.client_to_session.get(client_id)
        # fail safe - ignore if not in team selection
        if session is None or session.state != SessionState.TEAM_SELECTION:
            return
        player_id = session.client_to_player.get(client_id)
        if player_id is None or session.team_selections[player_id]['confirmed']:
            return
        team = msg.get('team')
        # check if team is valid
        if team not in ('left', 'right'):
            return
        # set the team ad broadcast the state
        session.team_selections[player_id]['team'] = team
        self._broadcast_team_selection_state(session)

    def _handle_team_confirm(self, client_id: str) -> None:
        """Handle a player confirming their team selection."""
        session = self.client_to_session.get(client_id)
        # fail safe - ignore if not in team selection
        if session is None or session.state != SessionState.TEAM_SELECTION:
            return
        player_id = session.client_to_player.get(client_id)
        if player_id is None or session.team_selections[player_id]['team'] is None:
            return
        session.team_selections[player_id]['confirmed'] = True
        self._broadcast_team_selection_state(session)
        if self._is_team_selection_complete(session):
            self._start_game(session)

    def _are_teams_valid(self, session: GameSession) -> bool:
        """Check if teams are valid (2 players per team)."""
        # according to this: https://stackoverflow.com/questions/48371856/count-the-number-of-occurrences-of-a-certain-value-in-a-dictionary-in-python
        # apparently this is the most efficient way for our case
        left_count = sum(1 for s in session.team_selections.values() if s['team'] == 'left')
        right_count = sum(1 for s in session.team_selections.values() if s['team'] == 'right')
        return left_count == 2 and right_count == 2

    def _is_team_selection_complete(self, session: GameSession) -> bool:
        """Check if team selection is complete and start game if valid."""
        # https://www.geeksforgeeks.org/python/python-test-if-all-values-are-same-in-dictionary/
        # using adapted method 6 as stated in article above
        all_confirmed = all(selects['confirmed'] for selects in session.team_selections.values())
        if not all_confirmed:
            return False
        if not self._are_teams_valid(session):
            # Invalid teams - reset confirmations
            for selections in session.team_selections.values():
                selections['confirmed'] = False
            self._broadcast_team_selection_state(session)
            return False
        return True

    def _end_session(self, session: GameSession, reason: str) -> None:
        """End a session and notify all clients."""
        session.state = SessionState.GAME_OVER
        game_over_msg: GameOverMessage = {'type': 'game_over', 'reason': reason}
        self._send_to_session(session, game_over_msg)
        for client_id in list(session.client_to_player.keys()):
            self.client_to_session.pop(client_id, None)
        session.remove_all_players()
        self.sessions.discard(session)

    def shutdown(self) -> None:
        """End all active sessions gracefully."""
        for session in list(self.sessions):
            self._end_session(session, 'server_shutdown')

    def _start_game(self, session: GameSession) -> None:
        """Store final team assignments and start game."""
        # Store team assignments
        for player_id, selections in session.team_selections.items():
            session.player_teams[player_id] = cast('TeamType', selections['team'])

        # Build positions and angles based on team assignments
        cars = list(session.physics.car_group.sprites())
        positions = [(0, 0)] * 4
        angles = [0.0] * 4

        left_idx = 0
        right_idx = 0
        for pid, team in session.player_teams.items():
            car_idx = PlayerID[pid].value
            if team == 'left':
                positions[car_idx] = LEFT_POSITIONS[left_idx]
                angles[car_idx] = 0.0
                left_idx += 1
            else:
                positions[car_idx] = RIGHT_POSITIONS[right_idx]
                angles[car_idx] = math.pi  # rotate 180 degrees
                right_idx += 1

        # Update physics start positions for reset_game
        session.physics.start_positions = positions
        session.physics.start_angles_cars = angles

        # Apply positions to cars and sync to gamestate
        for pid in session.player_teams:
            idx = PlayerID[pid].value
            cars[idx].position.x, cars[idx].position.y = positions[idx]
            cars[idx].heading = angles[idx]
            cars[idx].update_from_pos()
        self._sync_cars_to_gamestate(session)
        session.physics.update_car_colors(session.player_teams)

        session.state = SessionState.PLAYING
        session.gamestate.countdown = 3 * session.gamestate.tick_rate
        session.physics.init_window()
        game_start_msg: GameStartMessage = {
            'type': 'game_start',
            'player_teams': session.player_teams,
        }
        self._send_to_session(session, game_start_msg)
        print(f'Session {session.session_id} started with teams: {session.player_teams}')

    def _handle_input(self, client_id: str, msg: InputMessage) -> None:  # noqa: C901
        """Handle player input.

        Applies movement input to the player's car. Only processes input if
        the client is in a playing session and the countdown is complete.

        Args:
            client_id: The unique identifier of the client sending input.
            msg: The input message containing dx and dy values.
        """
        session = self.client_to_session.get(client_id)
        if session is None or session.state != SessionState.PLAYING:
            return

        # Ignore input during countdown
        if session.gamestate.countdown > 0:
            return

        player_id = session.client_to_player.get(client_id)
        if player_id is None or player_id not in session.gamestate.players:
            return
        cars = list(session.physics.car_group.sprites())

        # Apply movement
        if 'dx' in msg and isinstance(msg['dx'], (int, float)):
            if msg['dy'] == -1:
                cars[PlayerID[player_id].value].accelerate(0.1)
                cars[PlayerID[player_id].value].input_direction = 1
            if msg['dy'] == 1:
                cars[PlayerID[player_id].value].accelerate(-0.05)
                cars[PlayerID[player_id].value].input_direction = -1
        if 'dy' in msg and isinstance(msg['dy'], (int, float)):
            if msg['dx'] == -1:
                cars[PlayerID[player_id].value].turn(-4.0)
            if msg['dx'] == 1:
                cars[PlayerID[player_id].value].turn(4.0)
        if 'b' in msg and isinstance(msg['b'], (int, float)) and msg['b'] == 1:
            cars[PlayerID[player_id].value].boost_in_use = True

    # No way to make this function simpler -> ignore
    def process_updates(self) -> None:  # noqa: C901
        """Process game updates.

        Called at the end of each game loop iteration. Drains the receive queue
        and processes all pending messages, then broadcasts the game state to
        all playing sessions.

        Fail-safe: Unknown message types are logged and ignored.
        """
        # Process all pending messages
        try:
            while True:
                client_id, msg = self.server.receive_queue.get_nowait()
                msg_type = cast('str', msg.get('type'))
                match msg_type:
                    case 'join':
                        self._handle_join(client_id)
                    case 'leave':
                        self._handle_leave(client_id)
                    case 'team_select':
                        self._handle_team_select(client_id, cast('TeamSelectMessage', msg))
                    case 'team_confirm':
                        self._handle_team_confirm(client_id)
                    case 'input':
                        self._handle_input(client_id, cast('InputMessage', msg))
                    case _:
                        # Fail-safe: log unknown message types but don't crash the server
                        print(f'Warning: ignoring unknown message type: {msg_type}')
        except asyncio.QueueEmpty:
            pass

        # Broadcast state to all playing sessions (copy to avoid modification during iteration)
        for session in list(self.sessions):
            if session.state == SessionState.PLAYING:
                self.update_session(session)
                # Check if session was ended during update
                if session.state != SessionState.PLAYING:
                    continue
                # using our helper function to convert the game state to a json string
                state_msg = gamestate_to_json(session.gamestate)
                # we can put one item as tuple in the send queue at once
                # here for all clients get the same message at once
                self.server.send_queue.put_nowait(
                    (
                        list(session.client_to_player.keys()),
                        state_msg.encode(),
                    )
                )

    def _sync_cars_to_gamestate(self, session: GameSession) -> None:
        """Sync car physics state to gamestate players."""
        for i, car in enumerate(session.physics.car_group, start=1):
            pid = f'p{i}'
            if pid in session.gamestate.players:
                player = session.gamestate.players[pid]
                player.pos.x, player.pos.y = car.position.x, car.position.y
                player.vel.x, player.vel.y = car.velocity.x, car.velocity.y
                player.hea, player.spe = car.heading, car.speed
                player.boo = car.boost_amount

    def _sync_ball_to_gamestate(self, session: GameSession) -> None:
        """Sync ball physics state to gamestate."""
        game_ball = session.physics.ball
        state_ball = session.gamestate.ball
        state_ball.pos.x, state_ball.pos.y = game_ball.pos.x, game_ball.pos.y
        state_ball.vel.x, state_ball.vel.y = game_ball.vel.x, game_ball.vel.y

    def _check_goals(self, session: GameSession) -> bool:
        """Check for goals and reset if scored. Returns True if goal scored."""
        left_goal, right_goal = session.physics.goals
        side = detect_goal_side(session.physics.ball, left_goal, right_goal)
        if side is not None:
            scoring_team = 'right' if side == 'left' else 'left'
            session.physics.score[scoring_team] += 1
            reset_game(
                session.physics.ball,
                session.physics.car_group,
                session.physics.ball_start_position,
                session.physics.start_positions,
                session.physics.start_angles_cars,
            )
            session.gamestate.countdown = 3 * session.gamestate.tick_rate
            return True
        return False

    def _update_physics(self, session: GameSession) -> None:
        """Run one physics tick: ball, cars, collisions."""
        session.physics.ball.update()
        if self._check_goals(session):
            return
        session.physics.ball.handle_ball_wall_collisions(session.physics.walls)
        for car in session.physics.car_group:
            car.update()
            car.choose_correct_image()
            car.handle_car_wall_collision(session.physics.walls)
            car.handle_car_ball_collision(session.physics.ball)
            car.check_for_boost(session.physics.boosts)
        apply_boost_to_car(session.physics.car_group, session.gamestate.tick_rate)
        handle_all_car_collisions(session.physics.car_group)

    def _update_boosts_and_score(self, session: GameSession) -> None:
        """Update boost respawns, score, and check game end."""
        for i, boost in enumerate(session.physics.boosts):
            if boost.check_respawn():
                boost.respawn()
            session.gamestate.boosts_alive[i] = boost.active
        session.gamestate.tick += 1
        session.gamestate.score.left = session.physics.score['left']
        session.gamestate.score.right = session.physics.score['right']
        if session.gamestate.tick >= 300 * session.gamestate.tick_rate:
            self._end_session(session, 'time_ended')

    def update_session(self, session: GameSession) -> None:
        """Update physics of a session and sync to gamestate."""
        if session.gamestate.countdown > 0:
            session.gamestate.countdown -= 1

        if session.gamestate.countdown == 0:
            for _ in range(int(60 / session.gamestate.tick_rate)):
                self._update_physics(session)

        self._sync_cars_to_gamestate(session)
        self._sync_ball_to_gamestate(session)

        if session.gamestate.countdown == 0:
            self._update_boosts_and_score(session)

    async def run_logic_loop(self) -> None:
        """Run the game logic loop at a fixed tick rate.

        Runs at 60 ticks per second to match client frame rate. Each tick
        processes updates and yields control to the asyncio event loop.
        """
        try:
            while not self.server.stop_event.is_set():
                self.process_updates()
                # Give control back to the event loop for broadcasting usw
                await asyncio.sleep(self.tick_interval)  # ~16.67ms per tick at 60 TPS
        except asyncio.CancelledError:
            pass
