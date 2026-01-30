# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Client-side game logic module.

This module contains the GameLogic class that handles the client-side game loop,
input processing, and rendering based on the current client state.
"""

from __future__ import annotations

import math
import queue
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
        self._previous_state = self.state
        self.timer = (0, 0)
        # Team selection state
        self.my_player_id: str | None = None
        self.team_selections: dict[str, PlayerTeamSelection] = {}
        self.my_team: str | None = None
        self.my_confirmed = False
        # Final team assignments (player_id -> 'left' or 'right')
        self.player_teams: dict[str, TeamType] = {}

        self.playing_game = PlayingGame()

        # Screen instances
        self.menu_screen = MenuScreen(self, self.playing_game)
        self.lobby_screen = LobbyScreen(self, self.playing_game)
        self.game_screen = GameScreen(self, self.playing_game)
        self.endgame_screen = EndgameScreen(self, self.playing_game)

        # Interpolation queues and state
        self.gamestate_from_server: deque[Gamestate] = deque(maxlen=10)
        self.rendered_gamestate_queue: deque[Gamestate] = deque(maxlen=30)
        self.prev_server_gamestate: Gamestate | None = None
        self.current_server_gamestate: Gamestate | None = None
        self.initial_buffer_size = 3
        self.interpolation_started = False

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

    def _transition_to_playing(self) -> None:
        """Transition to PLAYING state and initialize game window."""
        self.state = ClientState.PLAYING
        self.playing_game.init_window()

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
        # Reset interpolation queues
        self.gamestate_from_server.clear()
        self.rendered_gamestate_queue.clear()
        self.prev_server_gamestate = None
        self.current_server_gamestate = None
        self.interpolation_started = False

    def _interpolate_angle(self, start: float, end: float, alpha: float) -> float:
        """Interpolate between two angles, taking the shortest path.

        Args:
            start: Starting angle in radians.
            end: Ending angle in radians.
            alpha: Interpolation factor (0.0 = start, 1.0 = end).

        Returns:
            Interpolated angle in radians.
        """
        # Calculate the shortest angular difference
        # modified from: https://stackoverflow.com/questions/61479191/convert-any-angle-to-the-interval-pi-pi
        diff = math.remainder(end - start, math.tau)
        return start + diff * alpha

    def _interpolate_floatvec(self, start: FloatVec, end: FloatVec, alpha: float) -> FloatVec:
        """Linearly interpolate between two FloatVec values.

        Args:
            start: Starting vector.
            end: Ending vector.
            alpha: Interpolation factor (0.0 = start, 1.0 = end).

        Returns:
            Interpolated FloatVec.
        """
        return FloatVec(
            x=start.x + (end.x - start.x) * alpha,
            y=start.y + (end.y - start.y) * alpha,
        )

    def _interpolate_player(self, start: Player, end: Player, alpha: float) -> Player:
        """Linearly interpolate between two Player states.

        Args:
            start: Starting player state.
            end: Ending player state.
            alpha: Interpolation factor (0.0 = start, 1.0 = end).

        Returns:
            Interpolated Player.
        """
        return Player(
            id=start.id,
            fri=start.fri + (end.fri - start.fri) * alpha,
            hea=self._interpolate_angle(start.hea, end.hea, alpha),
            spe=start.spe + (end.spe - start.spe) * alpha,
            pos=self._interpolate_floatvec(start.pos, end.pos, alpha),
            vel=self._interpolate_floatvec(start.vel, end.vel, alpha),
            boo=start.boo + (end.boo - start.boo) * alpha,
        )

    def _interpolate_ball(self, start: SimpleBall, end: SimpleBall, alpha: float) -> SimpleBall:
        """Linearly interpolate between two SimpleBall states.

        Args:
            start: Starting ball state.
            end: Ending ball state.
            alpha: Interpolation factor (0.0 = start, 1.0 = end).

        Returns:
            Interpolated SimpleBall.
        """
        return SimpleBall(
            fri=start.fri + (end.fri - start.fri) * alpha,
            pos=self._interpolate_floatvec(start.pos, end.pos, alpha),
            vel=self._interpolate_floatvec(start.vel, end.vel, alpha),
        )

    def _interpolate_gamestate(self, start: Gamestate, end: Gamestate, alpha: float) -> Gamestate:
        """Interpolate between two full game states.

        Boost, score, tick and countdown are not interpolated.

        Args:
            start: Starting gamestate.
            end: Ending gamestate.
            alpha: Interpolation factor (0.0 = start, 1.0 = end).

        Returns:
            Interpolated Gamestate.
        """
        interpolated_players = {
            player_id: self._interpolate_player(
                start.players[player_id], end.players[player_id], alpha
            )
            for player_id in start.players
        }
        return Gamestate(
            players=interpolated_players,
            ball=self._interpolate_ball(start.ball, end.ball, alpha),
            score=end.score,
            tick=end.tick,
            tick_rate=end.tick_rate,
            boosts_alive=end.boosts_alive,
            countdown=start.countdown,
        )

    def process_interpolation(self) -> None:
        """Process server gamestates and generate 1, 2, 3 or 6 interpolated frames.

        This method takes gamestates from the server queue and generates
        interpolated frames to fill the rendered_gamestate_queue. The number
        of interpolated frames depends on the server's tick rate. We interpolate
        at least 1 frame at all times
        """
        # we know that server only runs at 60, 30, 20, 10 FPS
        server_fps_to_interpolation = {60: 1, 30: 2, 20: 3, 10: 6}
        while len(self.gamestate_from_server) > 0:
            new_state = self.gamestate_from_server.popleft()

            # for the first frame we just append it
            if self.current_server_gamestate is None:
                self.current_server_gamestate = new_state
                self.rendered_gamestate_queue.append(new_state)
                continue

            self.prev_server_gamestate = self.current_server_gamestate
            self.current_server_gamestate = new_state

            # using dict is much faster than computing each time like we had before
            num_interpolated_frames = server_fps_to_interpolation.get(new_state.tick_rate, 1)

            # generate number of interpolated frames (depending on server fps) and append to queue
            for i in range(num_interpolated_frames):
                # alpha counts up from 1/frames to 1.0
                alpha = (i + 1) / num_interpolated_frames
                interpolated_state = self._interpolate_gamestate(
                    self.prev_server_gamestate,
                    self.current_server_gamestate,
                    alpha,
                )
                self.rendered_gamestate_queue.append(interpolated_state)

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
                self._transition_to_playing()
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
                self._transition_to_playing()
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
            self.playing_game.update_car_colors(self.player_teams)

    def _handle_team_selection_state(self, msg_type: object, msg: ServerToClientMessage) -> None:
        """Handle messages in TEAM_SELECTION state."""
        match msg_type:
            case 'team_selection':
                self._handle_team_selection_message(msg)
            case 'game_start':
                self._handle_game_start(msg)
                self._transition_to_playing()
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
                new_gamestate = gamestate_from_dict(cast('StateMessage', msg))
                self.gamestate_from_server.append(new_gamestate)
                self.timer = (
                    (new_gamestate.tick // new_gamestate.tick_rate) // 60,
                    (new_gamestate.tick // new_gamestate.tick_rate) % 60,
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
        # we do not need the case _ here because all enum members are explicitly handled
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
        b = keys[pygame.K_SPACE]
        if dx != 0 or dy != 0 or b != 0:
            self.client.put_to_send_queue({'type': 'input', 'dx': dx, 'dy': dy, 'b': b})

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
                self.game_screen.draw(screen)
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
        pygame.display.set_icon(self.playing_game.game_icon)
        screen = pygame.display.set_mode((1200, 800))
        pygame.display.set_caption('Rocket Rally Client')
        clock = pygame.time.Clock()

        try:
            while not self.client.stop_event.is_set():
                # Process messages and input
                self.process_messages()
                self.process_input()

                # Process interpolation for smooth rendering
                if self.state == ClientState.PLAYING:
                    self.process_interpolation()

                    # During initial buffering, peek at the first frame for display
                    if not self.interpolation_started:
                        if len(self.rendered_gamestate_queue) > 0:
                            # Display the oldest frame without consuming
                            self.gamestate = self.rendered_gamestate_queue[0]
                        if len(self.rendered_gamestate_queue) >= self.initial_buffer_size:
                            self.interpolation_started = True

                    # Once started, always consume next frame if available
                    if self.interpolation_started and len(self.rendered_gamestate_queue) > 0:
                        self.gamestate = self.rendered_gamestate_queue.popleft()
                    # Fallback: if queue is empty, keep rendering last known gamestate
                    # (self.gamestate already contains the last frame)

                # Draw current state
                self.draw(screen)

                # Maintain 60 FPS
                clock.tick(60)
        finally:
            pygame.quit()
            self.client.stop_event.set()


"""
    # mock for testing end screen

    def run_game_loop(self) -> None:
        pygame.init()
        pygame.display.set_icon(self.game_playing.game_icon)
        screen = pygame.display.set_mode((1200, 800))
        pygame.display.set_caption('Rocket Rally Client - TEST MODE')
        clock = pygame.time.Clock()

        from unittest.mock import MagicMock

        self.state = ClientState.GAME_OVER
        self.gamestate = MagicMock()
        self.gamestate.score.left = 3
        self.gamestate.score.right = 2

        try:
            while not self.client.stop_event.is_set():
                self.process_input()

                self.state = ClientState.GAME_OVER

                self.draw(screen)

                clock.tick(60)
        finally:
            pygame.quit()
            self.client.stop_event.set()
"""
