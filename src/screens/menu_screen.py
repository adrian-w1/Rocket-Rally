# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Menu screen for the client."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from rocket_rally.client_state import ClientState

from .base_screen import BaseScreen

if TYPE_CHECKING:
    from rocket_rally.client_game_logic import GameLogic
    from rocket_rally.gui import PlayingGame


class MenuScreen(BaseScreen):
    """Menu screen displaying title and menu buttons."""

    def __init__(self, game_logic: GameLogic, playing_game: PlayingGame) -> None:
        """Initialize the menu screen.

        Args:
            game_logic: Reference to the GameLogic instance.
            playing_game: Reference to PlayingGame instance for images.
        """
        super().__init__(game_logic)

        self.playing_game = playing_game

        self.loading_bg = None
        self.y_middle = 0
        self.x_middle = 0
        if playing_game and hasattr(playing_game, 'loading_bg'):
            self.loading_bg = playing_game.loading_bg
        if hasattr(playing_game, 'y_middle'):
            self.y_middle = playing_game.y_middle
        if hasattr(playing_game, 'x_middle'):
            self.x_middle = playing_game.x_middle

        self.font_title = pygame.font.Font(None, 120)
        self.font_button = pygame.font.Font(None, 56)

        # Dark color scheme
        self.bg_color = (20, 20, 30)
        self.button_color = (240, 240, 250)
        self.button_hover_color = (200, 200, 210)
        self.text_color = (10, 10, 20)
        self.title_color = (240, 240, 250)

        # Button dimensions
        self.button_width = 400
        self.button_height = 80
        self.button_spacing = 25

        # Create button rectangles
        center_x = 600  # Center for 1200px width
        start_y = 320

        self.join_button = pygame.Rect(
            center_x - self.button_width // 2, start_y, self.button_width, self.button_height
        )

        self.settings_button = pygame.Rect(
            center_x - self.button_width // 2,
            start_y + self.button_height + self.button_spacing,
            self.button_width,
            self.button_height,
        )

        self.quit_button = pygame.Rect(
            center_x - self.button_width // 2,
            start_y + 2 * (self.button_height + self.button_spacing),
            self.button_width,
            self.button_height,
        )

    def handle_click(self, pos: tuple[int, int]) -> None:
        """Handle mouse click on menu buttons.

        Args:
            pos: Mouse position (x, y).
        """
        if self.join_button.collidepoint(pos):
            self.game_logic.state = ClientState.CONNECTING
            self.game_logic.client.signal_connect()
        elif self.settings_button.collidepoint(pos):
            print('Settings button clicked')
        elif self.quit_button.collidepoint(pos):
            self.game_logic.client.stop_event.set()

    def draw(self, screen: pygame.Surface) -> None:
        """Draw the menu screen.

        Args:
            screen: The pygame surface to draw on.
        """
        screen.fill(self.bg_color)
        if self.loading_bg:
            screen.blit(self.loading_bg, (0, self.y_middle))
        else:
            # Fallback
            pygame.draw.rect(screen, (30, 40, 50), (0, self.y_middle, 1280, 800))

        # Draw title
        title = self.font_title.render('ROCKET RALLY', True, self.title_color)  # noqa: FBT003
        screen.blit(title, (600 - title.get_width() // 2, 150))

        # Get mouse position for hover effect
        mouse_pos = pygame.mouse.get_pos()

        # Draw buttons
        for button, text in [
            (self.join_button, 'Join game'),
            (self.settings_button, 'Settings'),
            (self.quit_button, 'Quit'),
        ]:
            # Button background with hover effect
            color = self.button_hover_color if button.collidepoint(mouse_pos) else self.button_color
            pygame.draw.rect(screen, color, button)
            pygame.draw.rect(screen, (50, 50, 60), button, 4)  # Border

            # Button text
            text_surf = self.font_button.render(text, True, self.text_color)  # noqa: FBT003 TODO
            text_rect = text_surf.get_rect(center=button.center)
            screen.blit(text_surf, text_rect)
