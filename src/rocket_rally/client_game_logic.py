# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Game Logic."""

from __future__ import annotations

import queue
from enum import Enum, auto
from typing import TYPE_CHECKING, cast

import pygame

from rocket_rally.gamestate import (
    Gamestate,
    GamestateDict,
    SimpleBall,
    gamestate_from_dict,
    gamestate_to_lg,
)
from rocket_rally.gui import PlayingGame

if TYPE_CHECKING:
    from rocket_rally.logic import CarSprite

    from .client import GameClient


class ClientState(Enum):
    """Client state machine states.

    According to FSM in Issue #22.
    """

    # Using auto as the value does not matter for us
    # See https://docs.python.org/3/howto/enum.html
    MENU = auto()
    CONNECTING = auto()
    WAITING_FOR_PLAYERS = auto()
    PLAYING = auto()


class GameLogic:
    """Game Logic class handling the game loop, input, and drawing."""

    def __init__(self, client: GameClient) -> None:
        """Initialize the game logic."""
        self.client = client  # this is important for the stop event
        self.gamestate = Gamestate({}, SimpleBall(), 0)
        self.state = ClientState.MENU
        self.player_count = 0  # Current number of players in lobby, initialized to 0
        self.game_playing = PlayingGame()
        self._previous_state = self.state

    def process_messages(self) -> None:
        """Process all pending messages from the server."""
        try:
            while True:
                msg = self.client.receive_queue.get_nowait()
                self._handle_message(msg)
        except queue.Empty:
            pass

    def _handle_message(self, msg: dict[str, object]) -> None:
        """Handle a single message based on current state."""
        msg_type = msg.get('type')
        # if one player disconnects, we will reset EVERYONE to the menu
        # NOTE: we can change this later to only reset the disconnected player
        # NOTE: this is only for the MVP
        if msg_type == 'disconnected':
            self._reset_to_menu()
            return
        # Otherwise do different things depending on state
        if self.state == ClientState.CONNECTING:
            self._handle_connecting_state(msg_type, msg)
        elif self.state == ClientState.WAITING_FOR_PLAYERS:
            self._handle_waiting_state(msg_type, msg)
        elif self.state == ClientState.PLAYING:
            self._handle_playing_state(msg_type, msg)

    def _reset_to_menu(self) -> None:
        """Reset client state to menu."""
        self.state = ClientState.MENU
        self.player_count = 0
        # NOTE: it is important that we reset this here, we have seen otherwise weird behavior
        self.gamestate = Gamestate({}, SimpleBall(), 0)

    def _handle_connecting_state(self, msg_type: object, msg: dict[str, object]) -> None:
        """Handle messages in CONNECTING state."""
        if msg_type == 'waiting':
            self.state = ClientState.WAITING_FOR_PLAYERS
            player_count = msg.get('player_count')
            self.player_count = int(player_count) if isinstance(player_count, (int, float)) else 0
        elif msg_type == 'game_start':
            # 4th player joins and game starts immediately
            self.state = ClientState.PLAYING

    def _handle_waiting_state(self, msg_type: object, msg: dict[str, object]) -> None:
        """Handle messages in WAITING_FOR_PLAYERS state."""
        if msg_type == 'waiting':
            # additionally, we receive the player count with the waiting message
            # AI suggested this for better UX and we liked the idea
            player_count = msg.get('player_count')
            self.player_count = int(player_count) if isinstance(player_count, (int, float)) else 0
        elif msg_type == 'game_start':
            self.state = ClientState.PLAYING
        elif msg_type == 'game_over':
            self._reset_to_menu()
            self.client.signal_disconnect()

    def _handle_playing_state(self, msg_type: object, msg: dict[str, object]) -> None:
        """Handle messages in PLAYING state."""
        if msg_type == 'state' and isinstance(msg.get('players'), dict):
            # AI suggested the following lines as the smartest way to do it with the cast function
            msg_no_type = {k: v for k, v in msg.items() if k != 'type'}
            self.gamestate = gamestate_from_dict(cast('GamestateDict', msg_no_type))
        elif msg_type == 'game_over':
            self._reset_to_menu()
            self.client.signal_disconnect()

    def process_input(self) -> None:
        """Process input events based on current state."""
        for event in pygame.event.get():
            # First check the exit always
            if event.type == pygame.QUIT:
                self.client.stop_event.set()
                return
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

        # Only process movement input during PLAYING state
        if self.state == ClientState.PLAYING:
            self._process_movement_input()

    def _process_movement_input(self) -> None:
        """Process movement input during gameplay."""
        # NOTE: @adrian & @daniel, hier könnt ihr das später überarbeiten
        dx, dy = 0, 0
        keys = pygame.key.get_pressed()
        if keys[pygame.K_a]:
            dx = -1
        if keys[pygame.K_d]:
            dx = 1
        if keys[pygame.K_w]:
            dy = -1
        if keys[pygame.K_s]:
            dy = 1

        if dx != 0 or dy != 0:
            self.client.put_to_send_queue({'type': 'input', 'dx': dx, 'dy': dy})

    def draw(self, screen: pygame.Surface) -> None:
        """Draw based on current state."""
        if self.state == ClientState.MENU:
            self._draw_menu(screen)
        elif self.state == ClientState.CONNECTING:
            self._draw_connecting(screen)
        elif self.state == ClientState.WAITING_FOR_PLAYERS:
            self._draw_waiting(screen)
        elif self.state == ClientState.PLAYING:
            self._draw_game(screen)

        pygame.display.flip()

    def _draw_menu(self, screen: pygame.Surface) -> None:
        """Draw the menu screen."""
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
        """Draw the connecting screen."""
        screen.fill((0, 0, 0))
        # THIS WAS DONE BY AI (for now)
        # NOTE: @doruk & adrian pls improve the design and add some options perhaps
        font = pygame.font.Font(None, 48)
        text = font.render('Connecting...', True, (255, 255, 255))  # noqa: FBT003
        screen.blit(text, (400 - text.get_width() // 2, 280))

    def _draw_waiting(self, screen: pygame.Surface) -> None:
        """Draw the waiting for players screen."""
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

    def _draw_game(self, _screen: pygame.Surface) -> None:
        """Draw the game state."""
        new_state = gamestate_to_lg(self.gamestate,self.game_playing.cars, self.game_playing.ball)

        for i, sprite in enumerate(self.game_playing.cars):
            server_car = cast('CarSprite', new_state[i])

            # Update physics vectors
            sprite.position.x = server_car.position.x
            sprite.position.y = server_car.position.y

            # Update heading (rotation)
            sprite.heading = server_car.heading
            image_index = int(sprite.heading / sprite.min_angle) % len(sprite.rot_img)
            sprite.image = sprite.rot_img[image_index]

            # Update rect
            sprite.rect.center = (round(sprite.position.x), round(sprite.position.y))

        # Update ball
        server_ball = new_state[4]
        self.game_playing.ball.pos.x = server_ball.pos.x
        self.game_playing.ball.pos.y = server_ball.pos.y
        self.game_playing.ball.rect.center = (
            round(server_ball.pos.x),
            round(server_ball.pos.y)
        )

        # Draw
        self.game_playing.draw_game()


    def run_game_loop(self) -> None:
        """Run the game loop on the main thread."""
        pygame.init()
        screen = pygame.display.set_mode((800, 600))
        pygame.display.set_caption('Rocket Rally Client')
        clock = pygame.time.Clock()

        try:
            while not self.client.stop_event.is_set():
                # Process messages and input
                self.process_messages()
                self.process_input()

                if (self._previous_state != ClientState.PLAYING) and self.state == ClientState.PLAYING:
                    self.game_playing.init_window()

                self._previous_state = self.state

                # Draw current state
                self.draw(screen)

                # Maintain 60 FPS
                clock.tick(60)
        finally:
            pygame.quit()
            self.client.stop_event.set()
