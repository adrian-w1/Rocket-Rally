# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Home screen with main menu."""

import sys

import pygame

from .constants import BLACK
from .screen import GameLogicProtocol, Screen
from .widgets import Button


class HomeScreen(Screen):
    """Minimal, modular menu screen."""

    def __init__(self, app: GameLogicProtocol) -> None:
        """Initialize the HomeScreen with menu options and buttons."""
        super().__init__(app)
        self.title_font = pygame.font.SysFont(None, 80)
        self.option_font = pygame.font.SysFont(None, 40)

        self.options = [
            # HOST A GAME OPTION DISABLED FOR MVP, server is separate now,
            # players only join to games.
            # ('Host a game', lambda: app.go_to('host')),  # noqa: ERA001
            ('Join game', lambda: app.go_to('lobby')),
            ('Settings', lambda: app.go_to('settings')),
            ('Quit', self.quit_game),
        ]

        self.buttons = []

        start_y = self.box_rect.y + 200
        spacing = 75
        for i, (text, callback) in enumerate(self.options):
            rect = pygame.Rect(0, 0, 250, 60)
            rect.centerx = self.box_rect.centerx
            rect.y = start_y + i * spacing
            self.buttons.append(
                Button(rect, text, self.option_font, callback, bg_color=(255, 255, 255))
            )

    def quit_game(self) -> None:
        """Quit the game and exit the application."""
        pygame.quit()
        sys.exit()

    def handle_event(self, event: pygame.event.Event) -> None:
        """Handle events for the home screen buttons."""
        for b in self.buttons:
            b.handle_event(event)

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the home screen UI."""
        super().draw(surface)
        title_surf = self.title_font.render(
            'MENU',
            True,  # noqa: FBT003
            BLACK,
        )
        title_rect = title_surf.get_rect(center=(self.box_rect.centerx, self.box_rect.y + 100))
        surface.blit(title_surf, title_rect)

        for b in self.buttons:
            b.draw(surface)
