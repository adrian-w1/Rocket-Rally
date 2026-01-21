# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Client-side game logic module.

This module contains the GameLogic class that handles the client-side game loop,
input processing, and rendering based on the current client state.
"""

from __future__ import annotations

import queue
import time
from collections import deque
from typing import TYPE_CHECKING, cast

import pygame

from rocket_rally.client_state import ClientState
from rocket_rally.gamestate import (
    FloatVec,
    Gamestate,
    Player,
    Score,
    SimpleBall,
    gamestate_from_dict,
)
from rocket_rally.gui import PlayingGame
from screens.endgame_screen import EndgameScreen
from screens.game_screen import GameScreen
from screens.lobby_screen import LobbyScreen
from screens.menu_screen import MenuScreen

if TYPE_CHECKING:
    from rocket_rally.message_format import (
        GameStartMessage,
        PlayerTeamSelection,
        ServerToClientMessage,
        StateMessage,
        TeamSelectionStateMessage,
        TeamType,
        WaitingMessage,
    )

    from .client import GameClient


class GameLogic:
    """Game Logic class handling the game loop, input, and drawing.

    This class manages the client-side game state, processes server messages,
    handles user input, and renders the appropriate screen based on the current state.

    Attributes:
        client: Reference to the GameClient for network communication.
        gamestate: Current game state received from the server.
        state: Current client FSM state.
        player_count: Number of players in the current lobby.
        game_playing: PlayingGame instance for rendering the game.
    """

    def __init__(self, client: GameClient) -> None:
        """Initialize the game logic.

        Args:
            client: The GameClient instance for network communication and events.
        """
        self.client = client  # this is important for the stop event
        self.gamestate = Gamestate({}, SimpleBall(), Score(), 0)
        self.state = ClientState.MENU
        self.player_count = 0  # Current number of players in lobby, initialized to 0
        self.game_playing = PlayingGame()
        self._previous_state = self.state
        self.timer = (0, 0)
        # Team selection state
        self.my_player_id: str | None = None
        self.team_selections: dict[str, PlayerTeamSelection] = {}
        self.my_team: str | None = None
        self.my_confirmed = False
        # Final team assignments (player_id -> 'left' or 'right')
        self.player_teams: dict[str, TeamType] = {}

        # Screen instances
        self.menu_screen = MenuScreen(self)
        self.lobby_screen = LobbyScreen(self)
        self.game_screen = GameScreen(self)
        self.endgame_screen = EndgameScreen(self)

        # Interpolation: buffer states with timestamps for smooth 60 FPS
        # Render slightly behind real-time to always have states to interpolate between
        self.gamestate_buffer: deque[tuple[Gamestate, float]] = deque(maxlen=10)
        self.render_delay: float | None = None  # Calculated based on server tick rate
        self.interpolation_ready = False
        self.last_render_state: Gamestate | None = None  # Track last rendered state

    def _interpolate_player(self, p0: Player, p1: Player, alpha: float) -> Player:
        """Interpolate between two player states.

        Args:
            p0: Earlier player state.
            p1: Later player state.
            alpha: Interpolation factor (0.0 to 1.0).

        Returns:
            Interpolated player state.
        """
        return Player(
            id=p1.id,
            fri=p0.fri + (p1.fri - p0.fri) * alpha,
            hea=p0.hea + (p1.hea - p0.hea) * alpha,
            spe=p0.spe + (p1.spe - p0.spe) * alpha,
            pos=FloatVec(
                x=p0.pos.x + (p1.pos.x - p0.pos.x) * alpha,
                y=p0.pos.y + (p1.pos.y - p0.pos.y) * alpha,
            ),
            vel=FloatVec(
                x=p0.vel.x + (p1.vel.x - p0.vel.x) * alpha,
                y=p0.vel.y + (p1.vel.y - p0.vel.y) * alpha,
            ),
        )

    def _interpolate_ball(self, b0: SimpleBall, b1: SimpleBall, alpha: float) -> SimpleBall:
        """Interpolate between two ball states.

        Args:
            b0: Earlier ball state.
            b1: Later ball state.
            alpha: Interpolation factor (0.0 to 1.0).

        Returns:
            Interpolated ball state.
        """
        return SimpleBall(
            fri=b0.fri + (b1.fri - b0.fri) * alpha,
            pos=FloatVec(
                x=b0.pos.x + (b1.pos.x - b0.pos.x) * alpha,
                y=b0.pos.y + (b1.pos.y - b0.pos.y) * alpha,
            ),
            vel=FloatVec(
                x=b0.vel.x + (b1.vel.x - b0.vel.x) * alpha,
                y=b0.vel.y + (b1.vel.y - b0.vel.y) * alpha,
            ),
        )

    def _get_render_state(self) -> Gamestate:
        """Get the interpolated state for current render time.

        Renders with a fixed delay (~1 server update behind) to always have buffered
        states available. At 10 server FPS, generates 6 smooth intermediate frames
        per 100ms interval, guaranteeing stutter-free 60 FPS rendering.

        Returns:
            Interpolated gamestate for current render time.
        """
        # Initialize: wait for at least 3 states to build proper buffer
        # This ensures we have 2 full intervals to interpolate through
        # Critical for smooth 60 FPS without stuttering
        if len(self.gamestate_buffer) < 3:
            self.interpolation_ready = False
            if self.gamestate_buffer:
                return self.gamestate_buffer[-1][0]
            return self.gamestate

        # Calculate render delay on first interpolation (based on server tick rate)
        if self.render_delay is None:
            latest_state = self.gamestate_buffer[-1][0]
            # Stay 1.5 update intervals behind for maximum smoothness
            # At 10 FPS this is 150ms - eliminates all abrupt transitions
            self.render_delay = 1.5 / latest_state.tick_rate

        self.interpolation_ready = True

        # Calculate where we SHOULD be rendering (current time - delay)
        now = time.perf_counter()
        target_time = now - self.render_delay

        # Find the two states that bracket our target render time
        # Linear search is fine since buffer is small (max 5 states)
        for i in range(len(self.gamestate_buffer) - 1):
            state_0, time_0 = self.gamestate_buffer[i]
            state_1, time_1 = self.gamestate_buffer[i + 1]

            # Found the right interval
            if time_0 <= target_time <= time_1:
                time_delta = time_1 - time_0
                if time_delta > 0:
                    # Calculate interpolation factor
                    alpha = (target_time - time_0) / time_delta
                    # Should naturally be in [0,1] but clamp for safety
                    alpha = max(0.0, min(1.0, alpha))
                    return self._interpolate_states(state_0, state_1, alpha)
                # States have same timestamp (shouldn't happen)
                return state_1

        # Fallback: target time is outside our buffer range
        # This happens during initialization or if packets are delayed

        # Before oldest: use oldest state
        if target_time < self.gamestate_buffer[0][1]:
            return self.gamestate_buffer[0][0]

        # After newest: hold at newest state to avoid jumps
        return self.gamestate_buffer[-1][0]

    def _interpolate_states(self, g0: Gamestate, g1: Gamestate, alpha: float) -> Gamestate:
        """Interpolate between two game states.

        Args:
            g0: Earlier game state.
            g1: Later game state.
            alpha: Interpolation factor (0.0 to 1.0).

        Returns:
            Interpolated game state.
        """
        # Gather all player IDs from both states
        all_player_ids = set(g0.players.keys()) | set(g1.players.keys())

        interp_players: dict[str, Player] = {}
        for pid in all_player_ids:
            p0 = g0.players.get(pid)
            p1 = g1.players.get(pid)

            # Handle missing players (disconnects/joins mid-game)
            if p0 is None:
                interp_players[pid] = p1  # type: ignore[assignment]
            elif p1 is None:
                interp_players[pid] = p0
            else:
                interp_players[pid] = self._interpolate_player(p0, p1, alpha)

        # Interpolate ball
        interp_ball = self._interpolate_ball(g0.ball, g1.ball, alpha)

        # Interpolate score (discrete values, use threshold)
        interp_score = Score(
            left=g1.score.left if alpha > 0.5 else g0.score.left,
            right=g1.score.right if alpha > 0.5 else g0.score.right,
        )

        return Gamestate(
            players=interp_players,
            ball=interp_ball,
            score=interp_score,
            tick=int(round(g0.tick + (g1.tick - g0.tick) * alpha)),
            tick_rate=g1.tick_rate,
        )

    def process_messages(self) -> None:
        """Process all pending messages from the server.

        Drains the receive queue and handles each message based on the current
        client state. Messages that are not expected in the current state are
        ignored (fail-safe behavior).
        """
        try:
            while True:
                msg = self.client.receive_queue.get_nowait()
                self._handle_message(msg)
        except queue.Empty:
            pass

    def _handle_message(self, msg: ServerToClientMessage) -> None:
        """Handle a single message based on current state.

        Routes the message to the appropriate state handler. The 'disconnected'
        message is handled globally and resets the client to the menu state.

        Args:
            msg: The server message to handle.
        """
        msg_type = msg.get('type')
        # if one player disconnects, we will reset EVERYONE to the menu
        # NOTE: we can change this later to only reset the disconnected player
        # NOTE: this is only for the MVP
        if msg_type == 'disconnected':
            self.reset_to_menu()
            return
        # Otherwise do different things depending on state
        match self.state:
            case ClientState.MENU:
                # Fail-safe: ignore any server messages while in menu
                print(f'Ignoring message in MENU state: {msg_type}')
            case ClientState.CONNECTING:
                self._handle_connecting_state(msg_type, msg)
            case ClientState.WAITING_FOR_PLAYERS:
                self._handle_waiting_state(msg_type, msg)
            case ClientState.TEAM_SELECTION:
                self._handle_team_selection_state(msg_type, msg)
            case ClientState.PLAYING:
                self._handle_playing_state(msg_type, msg)
            case ClientState.GAME_OVER:
                # Ignore messages in GAME_OVER state, waiting for user input
                pass

    def reset_to_menu(self) -> None:
        """Reset client state to menu.

        Clears the player count and game state, returning the client to the
        initial menu state.
        """
        self.state = ClientState.MENU
        self.player_count = 0
        # NOTE: it is important that we reset this here, we have seen otherwise weird behavior
        self.gamestate = Gamestate({}, SimpleBall(), Score(), 0)
        # Reset team selection state
        self.my_player_id = None
        self.team_selections = {}
        self.my_team = None
        self.my_confirmed = False
        self.player_teams = {}

    def _handle_connecting_state(self, msg_type: object, msg: ServerToClientMessage) -> None:
        """Handle messages in CONNECTING state.

        Expected messages: 'waiting', 'game_start'.
        Fail-safe: Other messages are ignored.

        Args:
            msg_type: The type of the message (e.g., 'waiting', 'game_start').
            msg: The full server message.
        """
        match msg_type:
            case 'waiting':
                self.state = ClientState.WAITING_FOR_PLAYERS
                self.player_count = cast('WaitingMessage', msg)['player_count']
            case 'team_selection':
                self._handle_team_selection_message(msg)
                self.state = ClientState.TEAM_SELECTION
            case 'game_start':
                # 4th player joins and game starts immediately
                self._handle_game_start(msg)
                self.state = ClientState.PLAYING
            case _:
                # Fail-safe: ignore unexpected messages
                print(f'Ignoring unexpected message in CONNECTING state: {msg_type}')

    def _handle_waiting_state(self, msg_type: object, msg: ServerToClientMessage) -> None:
        """Handle messages in WAITING_FOR_PLAYERS state.

        Expected messages: 'waiting', 'game_start', 'game_over'.
        Fail-safe: Other messages are ignored.

        Args:
            msg_type: The type of the message.
            msg: The full server message.
        """
        match msg_type:
            case 'waiting':
                self.player_count = cast('WaitingMessage', msg)['player_count']
            case 'team_selection':
                self._handle_team_selection_message(msg)
                self.state = ClientState.TEAM_SELECTION
            case 'game_start':
                self._handle_game_start(msg)
                self.state = ClientState.PLAYING
            case 'game_over':
                self.reset_to_menu()
                self.client.signal_disconnect()
            case _:
                # Fail-safe: ignore unexpected messages
                print(f'Ignoring unexpected message in WAITING state: {msg_type}')

    def _handle_team_selection_message(self, msg: ServerToClientMessage) -> None:
        """Handle team_selection message and update local state."""
        team_msg = cast('TeamSelectionStateMessage', msg)
        self.team_selections = team_msg['teams']
        self.my_player_id = team_msg['your_player_id']
        if self.my_player_id in self.team_selections:
            my_sel = self.team_selections[self.my_player_id]
            self.my_team = my_sel['team']
            self.my_confirmed = my_sel['confirmed']

    def _handle_game_start(self, msg: ServerToClientMessage) -> None:
        """Handle game_start message and store team assignments."""
        game_start_msg = cast('GameStartMessage', msg)
        player_teams = game_start_msg.get('player_teams')
        if player_teams:
            self.player_teams = player_teams
            # Update car images based on team assignments (left=blue, right=orange)
            self.game_playing.update_car_colors(self.player_teams)

    def _handle_team_selection_state(self, msg_type: object, msg: ServerToClientMessage) -> None:
        """Handle messages in TEAM_SELECTION state."""
        match msg_type:
            case 'team_selection':
                self._handle_team_selection_message(msg)
            case 'game_start':
                self._handle_game_start(msg)
                self.state = ClientState.PLAYING
            case 'game_over':
                self.reset_to_menu()
                self.client.signal_disconnect()
            case _:
                print(f'Ignoring unexpected message in TEAM_SELECTION state: {msg_type}')

    def _handle_playing_state(self, msg_type: object, msg: ServerToClientMessage) -> None:
        """Handle messages in PLAYING state.

        Expected messages: 'state', 'game_over'.
        Fail-safe: Other messages are ignored.

        Args:
            msg_type: The type of the message.
            msg: The full server message.
        """
        match msg_type:
            case 'state':
                new_state = gamestate_from_dict(cast('StateMessage', msg))
                recv_time = time.perf_counter()
                self.gamestate_buffer.append((new_state, recv_time))
                # Update main gamestate reference and timer from newest state
                self.gamestate = new_state
                self.timer = (
                    (new_state.tick // new_state.tick_rate) // 60,
                    (new_state.tick // new_state.tick_rate) % 60,
                )
            case 'game_over':
                reason = msg.get('reason')
                if reason == 'time_ended':
                    self.state = ClientState.GAME_OVER
                else:
                    # server_shutdown, player_left, etc. -> return to menu
                    self.reset_to_menu()
                self.client.signal_disconnect()
            case _:
                # Fail-safe: ignore unexpected messages
                print(f'Ignoring unexpected message in PLAYING state: {msg_type}')

    def process_input(self) -> None:
        """Process input events based on current state.

        Handles pygame events such as QUIT and keyboard input. Routes input
        to the appropriate handler based on the current client state.
        """
        # first check if there was an exit event
        events = pygame.event.get()
        for event in events:
            if event.type == pygame.QUIT:
                self.client.stop_event.set()
                return
        # the only states where we process input are Playing, Menu and Team Selection
        match self.state:
            case ClientState.PLAYING:
                self._process_game_input(events)
            case ClientState.MENU:
                self._process_menu_input(events)
            case (
                ClientState.WAITING_FOR_PLAYERS
                | ClientState.CONNECTING
                | ClientState.TEAM_SELECTION
            ):
                self._process_lobby_input(events)
            case ClientState.GAME_OVER:
                self._process_endgame_input(events)

    def _process_menu_input(self, events: list[pygame.event.Event]) -> None:
        """Process menu input.

        Args:
            events: List of pygame events to process.
        """
        for event in events:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self.menu_screen.handle_click(event.pos)
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                # Legacy keyboard support
                self.state = ClientState.CONNECTING
                self.client.signal_connect()
                return

    def _process_lobby_input(self, events: list[pygame.event.Event]) -> None:
        """Process lobby input (button clicks and team selection keys).

        Args:
            events: List of pygame events to process.
        """
        for event in events:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self.lobby_screen.handle_click(event.pos)
            elif (
                event.type == pygame.KEYDOWN
                and self.state == ClientState.TEAM_SELECTION
                and not self.my_confirmed
            ):
                # Allow team selection in TEAM_SELECTION state
                if event.key == pygame.K_LEFT:
                    self.client.put_to_send_queue({'type': 'team_select', 'team': 'left'})
                elif event.key == pygame.K_RIGHT:
                    self.client.put_to_send_queue({'type': 'team_select', 'team': 'right'})
                elif event.key == pygame.K_RETURN and self.my_team is not None:
                    self.client.put_to_send_queue({'type': 'team_confirm'})

    def _process_game_input(self, events: list[pygame.event.Event]) -> None:
        """Process game input (movement and pause).

        Args:
            events: List of pygame events to process.
        """
        # Check for mouse clicks (pause menu)
        for event in events:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self.game_screen.handle_click(event.pos)

        # Only process movement if not paused
        if not self.game_screen.paused:
            self._process_movement_input()

    def _process_movement_input(self) -> None:
        """Process movement input during gameplay.

        Reads WASD key states and sends input messages to the server if any
        movement keys are pressed.
        """
        # NOTE: @adrian & @daniel, hier könnt ihr das später überarbeiten
        keys = pygame.key.get_pressed()
        # https://stackoverflow.com/questions/38276843/true-true-2-elegantly-perform-boolean-arithmetic
        # in pygame keys[...] returns True/False.
        dx = keys[pygame.K_d] - keys[pygame.K_a]
        dy = keys[pygame.K_s] - keys[pygame.K_w]
        if dx != 0 or dy != 0:
            self.client.put_to_send_queue({'type': 'input', 'dx': dx, 'dy': dy})

    def _process_endgame_input(self, events: list[pygame.event.Event]) -> None:
        """Process endgame screen input.

        Args:
            events: List of pygame events to process.
        """
        for event in events:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self.endgame_screen.handle_click(event.pos)
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                self.reset_to_menu()


    def draw(self, screen: pygame.Surface) -> None:
        """Draw based on current state.

        Renders the appropriate screen based on the current client state and
        flips the display buffer.

        Args:
            screen: The pygame surface to draw on.
        """
        match self.state:
            case ClientState.MENU:
                self.menu_screen.draw(screen)
            case (
                ClientState.CONNECTING
                | ClientState.WAITING_FOR_PLAYERS
                | ClientState.TEAM_SELECTION
            ):
                self.lobby_screen.draw(screen)
            case ClientState.PLAYING:
                render_state = self._get_render_state()
                # Temporarily swap in the interpolated state for rendering
                original_state = self.gamestate
                self.gamestate = render_state
                self.game_screen.draw(screen)
                self.gamestate = original_state
            case ClientState.GAME_OVER:
                self.endgame_screen.draw(screen)
        pygame.display.flip()

    def run_game_loop(self) -> None:
        """Run the game loop on the main thread.

        Initializes pygame, creates the display, and runs the main game loop
        at 60 FPS. The loop processes messages, handles input, and draws the
        current state until the stop event is set.
        """
        pygame.init()
        pygame.display.set_icon(self.game_playing.game_icon)
        screen = pygame.display.set_mode((1200, 800))
        pygame.display.set_caption('Rocket Rally Client')
        clock = pygame.time.Clock()

        try:
            while not self.client.stop_event.is_set():
                # Process messages and input
                self.process_messages()
                self.process_input()

                if (
                    self._previous_state != ClientState.PLAYING
                ) and self.state == ClientState.PLAYING:
                    self.game_playing.init_window()

                self._previous_state = self.state

                # Draw current state
                self.draw(screen)

                # Maintain 60 FPS
                clock.tick(60)
        finally:
            pygame.quit()
            self.client.stop_event.set()
