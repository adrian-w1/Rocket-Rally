# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Game Logic."""

from __future__ import annotations

import queue
from enum import Enum, auto
from typing import TYPE_CHECKING, Protocol

import pygame

if TYPE_CHECKING:
    import threading


class GameClientProtocol(Protocol):
    """Protocol defining the interface GameLogic expects from GameClient."""

    receive_queue: queue.Queue[dict[str, object]]
    stop_event: threading.Event

    def request_connection(self) -> None:
        """Request connection to server."""
        ...

    def put_to_send_queue(self, data: dict[str, object]) -> None:
        """Put data to the send queue."""
        ...


class ClientState(Enum):
    """Client state machine states."""

    MENU = auto()
    CONNECTING = auto()
    WAITING_FOR_PLAYERS = auto()
    PLAYING = auto()


class GameLogic:
    """Game Logic class handling the game loop, input, and drawing."""

    def __init__(self, client: GameClientProtocol) -> None:
        """Initialize the game logic."""
        self.client = client
        self.world_state: dict[str, list[int]] = {}
        self.state = ClientState.MENU
        self.player_count = 0
        self.font: pygame.font.Font | None = None

    def process_logic(self) -> None:
        """Process game logic updates based on current state."""
        try:
            while True:
                msg = self.client.receive_queue.get_nowait()
                msg_type = msg.get('type')

                if msg_type == 'waiting':
                    self.state = ClientState.WAITING_FOR_PLAYERS
                    self.player_count = msg.get('player_count', 0)  # type: ignore[assignment]
                elif msg_type == 'game_start':
                    self.state = ClientState.PLAYING
                elif msg_type == 'state' and isinstance(msg.get('players'), dict):
                    self.world_state = msg['players']  # type: ignore[assignment]
                elif msg_type in ('game_over', 'disconnected'):
                    self.state = ClientState.MENU
                    self.world_state = {}
        except queue.Empty:
            pass

    def process_input(self) -> None:
        """Process input events based on current state."""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.client.stop_event.set()
                return

            # When in menu and user presses enter, request connection
            if (
                self.state == ClientState.MENU
                and event.type == pygame.KEYDOWN
                and event.key == pygame.K_RETURN
            ):
                self.state = ClientState.CONNECTING
                self.client.request_connection()

        if self.state == ClientState.PLAYING:
            dx, dy = 0, 0
            keys = pygame.key.get_pressed()
            if keys[pygame.K_LEFT]:
                dx = -1
            if keys[pygame.K_RIGHT]:
                dx = 1
            if keys[pygame.K_UP]:
                dy = -1
            if keys[pygame.K_DOWN]:
                dy = 1

            if dx != 0 or dy != 0:
                self.client.put_to_send_queue({'type': 'input', 'dx': dx, 'dy': dy})

    def draw(self, screen: pygame.Surface) -> None:
        """Draw based on current state."""
        screen.fill((0, 0, 0))

        if self.font is None:
            self.font = pygame.font.Font(None, 48)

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
        """Draw the main menu."""
        assert self.font is not None
        title = self.font.render('ROCKET RALLY', True, (255, 255, 255))  # noqa: FBT003
        prompt = self.font.render('Press ENTER to Play', True, (200, 200, 200))  # noqa: FBT003
        screen.blit(title, (screen.get_width() // 2 - title.get_width() // 2, 200))
        screen.blit(prompt, (screen.get_width() // 2 - prompt.get_width() // 2, 300))

    def _draw_connecting(self, screen: pygame.Surface) -> None:
        """Draw connecting screen."""
        assert self.font is not None
        text = self.font.render('Connecting to server...', True, (255, 255, 0))  # noqa: FBT003
        screen.blit(text, (screen.get_width() // 2 - text.get_width() // 2, 250))

    def _draw_waiting(self, screen: pygame.Surface) -> None:
        """Draw waiting for players screen."""
        assert self.font is not None
        text = self.font.render(
            f'Waiting for players... ({self.player_count}/4)', True, (0, 255, 255)  # noqa: FBT003
        )
        screen.blit(text, (screen.get_width() // 2 - text.get_width() // 2, 250))

    def _draw_game(self, screen: pygame.Surface) -> None:
        """Draw the game state."""
        for p_id, pos in self.world_state.items():
            color = (0, 255, 0) if p_id else (255, 0, 0)
            pygame.draw.circle(screen, color, (int(pos[0]), int(pos[1])), 10)

    def run_game_loop(self) -> None:
        """Run the game loop on the main thread."""
        pygame.init()
        screen = pygame.display.set_mode((800, 600))
        pygame.display.set_caption('Rocket Rally Client')
        clock = pygame.time.Clock()

        try:
            while not self.client.stop_event.is_set():
                self.process_logic()
                self.process_input()
                self.draw(screen)
                clock.tick(60)
        finally:
            pygame.quit()
            self.client.stop_event.set()
