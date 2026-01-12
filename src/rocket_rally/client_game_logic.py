# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Client-side game logic module.

This module contains the GameLogic class that handles the client-side game loop,
input processing, and rendering based on the current client state.
"""

from __future__ import annotations

import queue
from enum import Enum, auto
from typing import TYPE_CHECKING, cast

import pygame

from rocket_rally.gamestate import (
    Gamestate,
    Score,
    SimpleBall,
    gamestate_from_dict,
    gamestate_to_lg,
)
from rocket_rally.gui import PlayingGame
from screens.gamescreen import GameScreen
from screens.homescreen import HomeScreen
from screens.hostscreen import HostScreen
from screens.lobbyscreen import LobbyScreen
from screens.settingsscreen import SettingsScreen

if TYPE_CHECKING:
    from rocket_rally.logic import CarSprite
    from rocket_rally.message_format import (
        PlayerTeamSelection,
        ServerToClientMessage,
        StateMessage,
        TeamSelectionStateMessage,
        WaitingMessage,
    )

    from .client import GameClient


class ClientState(Enum):
    """Client state machine states.

    Defines the possible states for the client FSM according to Issue #22.

    Attributes:
        MENU: Initial state, waiting for user to press Enter.
        CONNECTING: Attempting to connect to the server.
        WAITING_FOR_PLAYERS: Connected, waiting for enough players to start.
        TEAM_SELECTION: Selecting teams before game starts.
        PLAYING: Game is in progress.
    """

    # Using auto as the value does not matter for us
    # See https://docs.python.org/3/howto/enum.html
    MENU = auto()
    CONNECTING = auto()
    WAITING_FOR_PLAYERS = auto()
    TEAM_SELECTION = auto()
    ALL_PLAYERS_CONNECTED = auto()
    PLAYING = auto()
    PAUSED = auto()
    SETTINGS = auto()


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
            self._reset_to_menu()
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

    def _reset_to_menu(self) -> None:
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
                self.player_count = 4
                self.state = ClientState.ALL_PLAYERS_CONNECTED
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
                self.player_count = 4
                self.state = ClientState.ALL_PLAYERS_CONNECTED
            case 'game_over':
                self._reset_to_menu()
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

    def _handle_team_selection_state(self, msg_type: object, msg: ServerToClientMessage) -> None:
        """Handle messages in TEAM_SELECTION state."""
        match msg_type:
            case 'team_selection':
                self._handle_team_selection_message(msg)
            case 'game_start':
                self.state = ClientState.PLAYING
            case 'game_over':
                self._reset_to_menu()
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
                self.gamestate = gamestate_from_dict(cast('StateMessage', msg))
                self.timer = (
                    (self.gamestate.tick // self.gamestate.tick_rate) // 60,
                    (self.gamestate.tick // self.gamestate.tick_rate) % 60,
                )
            case 'game_over':
                self._reset_to_menu()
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
                self._process_movement_input()
            case ClientState.MENU:
                self._process_menu_input(events)
            case ClientState.TEAM_SELECTION:
                self._process_team_selection_input(events)
            case _:
                pass

    def _process_menu_input(self, events: list[pygame.event.Event]) -> None:
        """Process menu input.

        NOTE: @doruk & @adrian we can later add more menu options here.
        """
        for event in events:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                self.state = ClientState.CONNECTING
                self.client.signal_connect()
                return
            """
            # Then check for player to press 'Enter' during menu
            # NOTE: @doruk & @adrian we can later add some menu options here and add states in FSM
            if (
                event.type == pygame.KEYDOWN
                and self.state == ClientState.MENU
                and event.key == pygame.K_RETURN
            ):
                # Start connecting
                self.state = ClientState.CONNECTING
                self.client.signal_connect()
            """
            self.screen_instance.handle_event(event)

    def _process_team_selection_input(self, events: list[pygame.event.Event]) -> None:
        """Process team selection input."""
        if self.my_confirmed:
            return
        for event in events:
            if event.type != pygame.KEYDOWN:
                continue
            match event.key:
                case pygame.K_LEFT:
                    self.client.put_to_send_queue({'type': 'team_select', 'team': 'left'})
                case pygame.K_RIGHT:
                    self.client.put_to_send_queue({'type': 'team_select', 'team': 'right'})
                case pygame.K_RETURN:
                    if self.my_team is not None:
                        self.client.put_to_send_queue({'type': 'team_confirm'})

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

    def draw(self, screen: pygame.Surface) -> None:
        """Draw based on current state.

        Renders the appropriate screen based on the current client state and
        flips the display buffer.

        Args:
            screen: The pygame surface to draw on.
        """
        """
        match self.state:
            case ClientState.MENU:
                self._draw_menu(screen)
            case ClientState.CONNECTING:
                self._draw_connecting(screen)
            case ClientState.WAITING_FOR_PLAYERS:
                self._draw_waiting(screen)
            case ClientState.TEAM_SELECTION:
                self._draw_team_selection(screen)
            case ClientState.PLAYING:
                self._draw_game(screen)
        screen.fill((0, 0, 0))
        """

        if self.state in (ClientState.PLAYING, ClientState.PAUSED):
            self._draw_game(screen)

        self.screen_instance.draw(screen)
        pygame.display.flip()

    def _draw_menu(self, screen: pygame.Surface) -> None:
        """Draw the menu screen.

        Args:
            screen: The pygame surface to draw on.
        """
        # THIS WAS DONE BY AI (for now)
        # NOTE: @doruk & adrian pls improve the design and add some options perhaps#
        screen.fill((0, 0, 0))
        font_large = pygame.font.Font(None, 74)
        font_small = pygame.font.Font(None, 36)

        title = font_large.render('Rocket Rally', True, (255, 255, 255))  # noqa: FBT003
        prompt = font_small.render('Press ENTER to Play', True, (200, 200, 200))  # noqa: FBT003

        screen.blit(title, (400 - title.get_width() // 2, 200))
        screen.blit(prompt, (400 - prompt.get_width() // 2, 350))

    def _draw_connecting(self, screen: pygame.Surface) -> None:
        """Draw the connecting screen.

        Args:
            screen: The pygame surface to draw on.
        """
        screen.fill((0, 0, 0))
        # THIS WAS DONE BY AI (for now)
        # NOTE: @doruk & adrian pls improve the design and add some options perhaps
        font = pygame.font.Font(None, 48)
        text = font.render('Connecting...', True, (255, 255, 255))  # noqa: FBT003
        screen.blit(text, (400 - text.get_width() // 2, 280))

    def _draw_waiting(self, screen: pygame.Surface) -> None:
        """Draw the waiting for players screen.

        Args:
            screen: The pygame surface to draw on.
        """
        # THIS WAS DONE BY AI (for now)
        # NOTE: @doruk & adrian pls improve the design and add some options perhaps
        screen.fill((0, 0, 0))
        font = pygame.font.Font(None, 48)
        text = font.render(
            f'Waiting for players... ({self.player_count}/4)',
            True,  # noqa: FBT003
            (255, 255, 255),
        )
        screen.blit(text, (400 - text.get_width() // 2, 280))

    def _draw_team_selection(self, screen: pygame.Surface) -> None:
        """Draw the team selection screen."""
        # this was AI generated for now
        # @doruk & adrian pls improve the design
        screen.fill((30, 30, 30))
        font = pygame.font.Font(None, 48)
        font_small = pygame.font.Font(None, 32)

        title = font.render('Select Your Team', True, (255, 255, 255))  # noqa: FBT003
        screen.blit(title, (400 - title.get_width() // 2, 50))

        # Draw team labels
        left_lbl = font.render('LEFT', True, (100, 150, 255))  # noqa: FBT003
        right_lbl = font.render('RIGHT', True, (255, 150, 100))  # noqa: FBT003
        screen.blit(left_lbl, (150 - left_lbl.get_width() // 2, 120))
        screen.blit(right_lbl, (650 - right_lbl.get_width() // 2, 120))

        # Draw players
        y = 180
        for pid, sel in self.team_selections.items():
            team = sel['team']
            confirmed = sel['confirmed']
            is_me = pid == self.my_player_id
            x = 150 if team == 'left' else 650 if team == 'right' else 400
            color = (255, 255, 100) if is_me else (200, 200, 200)
            if confirmed:
                color = (100, 255, 100)
            label = f'{pid}' + (' (YOU)' if is_me else '') + (' [OK]' if confirmed else '')
            txt = font_small.render(label, True, color)  # noqa: FBT003
            screen.blit(txt, (x - txt.get_width() // 2, y))
            y += 50

        # Instructions
        if self.my_confirmed:
            instr = 'Waiting for others...'
        elif self.my_team is None:
            instr = 'Press LEFT or RIGHT to select team'
        else:
            instr = 'Press ENTER to confirm'
        instr_txt = font_small.render(instr, True, (180, 180, 180))  # noqa: FBT003
        screen.blit(instr_txt, (400 - instr_txt.get_width() // 2, 450))

    def _draw_game(self, _screen: pygame.Surface) -> None:
        """Draw the game state.

        Updates car and ball positions from the server game state and renders
        the game using the PlayingGame instance.

        Args:
            _screen: The pygame surface (unused, rendering done via PlayingGame).
        """
        if not self.gamestate.players:
            return

        new_state = gamestate_to_lg(self.gamestate, self.game_playing.cars, self.game_playing.ball)

        for i, sprite in enumerate(self.game_playing.cars):
            server_car = cast('CarSprite', new_state[i])

            sprite.position.x = server_car.position.x
            sprite.position.y = server_car.position.y

            sprite.heading = server_car.heading
            sprite.speed = server_car.speed

        # Update ball
        server_ball = new_state[4]
        self.game_playing.ball.pos.x = server_ball.pos.x
        self.game_playing.ball.pos.y = server_ball.pos.y
        self.game_playing.ball.rect.center = (round(server_ball.pos.x), round(server_ball.pos.y))

        self.game_playing.timer = self.timer
        # Update score
        self.game_playing.score['left'] = self.gamestate.score.left
        self.game_playing.score['right'] = self.gamestate.score.right

        # Draw
        self.game_playing.draw_game()
        # add draw rectangle function here if necesarry

    def setup_screen_instance(self) -> None:
        """Setup the current screen instance based on state."""
        screens = {
            ClientState.MENU: HomeScreen,
            ClientState.CONNECTING: HostScreen,
            ClientState.WAITING_FOR_PLAYERS: LobbyScreen,
            ClientState.ALL_PLAYERS_CONNECTED: LobbyScreen,
            ClientState.PLAYING: GameScreen,
            ClientState.PAUSED: GameScreen,
            ClientState.SETTINGS: SettingsScreen,
        }

        cls = screens.get(self.state)
        if cls is None:
            err = f'No such screen: {self.state}'
            raise KeyError(err)
        self.screen_instance = cls(self)

    def get_number_of_players(self) -> int:
        """Return the number of players connected."""
        return self.player_count

    def go_to(self, state: str) -> None:
        """Change the current screen/state."""
        if state == 'home':
            self.state = ClientState.MENU
        elif state in {'host', 'join'}:
            self.state = ClientState.CONNECTING
        elif state == 'lobby':
            self.client.signal_connect()
            self.state = ClientState.WAITING_FOR_PLAYERS
        elif state == 'settings':
            self.state = ClientState.SETTINGS
        elif state == 'game':
            if self.state == ClientState.ALL_PLAYERS_CONNECTED:
                self.state = ClientState.PLAYING
        else:
            err = f'No such state: {state}'
            raise KeyError(err)
        self.setup_screen_instance()

    def check_paused_state(self) -> None:
        """Check and update the paused state based on the current screen."""
        if self.state == ClientState.PLAYING:
            game_screen = self.screen_instance
            assert isinstance(game_screen, GameScreen)
            if game_screen.is_paused():
                self.state = ClientState.PAUSED
        elif self.state == ClientState.PAUSED:
            game_screen = self.screen_instance
            assert isinstance(game_screen, GameScreen)
            if not game_screen.is_paused():
                self.state = ClientState.PLAYING

    def run_game_loop(self) -> None:
        """Run the game loop on the main thread.

        Initializes pygame, creates the display, and runs the main game loop
        at 60 FPS. The loop processes messages, handles input, and draws the
        current state until the stop event is set.
        """
        pygame.init()
        pygame.display.set_icon(self.game_playing.game_icon)
        screen = pygame.display.set_mode((1000, 800))
        pygame.display.set_caption('Rocket Rally Client')
        clock = pygame.time.Clock()
        self.go_to('home')  # Setup initial screen instance

        try:
            while not self.client.stop_event.is_set():
                # Process messages and input
                self.process_messages()
                self.process_input()
                # PAUSED STATE CHECK DISABLED FOR MVP
                # self.check_paused_state()  # noqa: ERA001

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
