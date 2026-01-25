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
        super().__init__(game_logic, playing_game)

        self.playing_game = playing_game
        self.x_middle = playing_game.x_middle
        self.y_middle = playing_game.y_middle
        self.font = playing_game.font

        self.screen_width = getattr(playing_game, 'screen_width', 1200)

        if playing_game and hasattr(playing_game, 'loading_bg'):
            self.loading_bg = playing_game.loading_bg

        self.font_title = pygame.font.Font(self.font, 120)
        self.font_button = pygame.font.Font(self.font, 56)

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
        video_rendered = False

        video = getattr(self.playing_game, 'menu_video', None)
        if video is not None:
            try:
                now = pygame.time.get_ticks() / 1000.0
                video_time = now % self.playing_game.video_duration
                frame = video.get_frame(video_time)

                frame_surf = pygame.surfarray.make_surface(frame.swapaxes(0, 1)).convert()

                screen.fill(self.bg_color)
                screen.blit(frame_surf, (self.x_middle, 0))
                video_rendered = True

            except (RuntimeError, ValueError, AttributeError):
                video_rendered = False

        if not video_rendered:
            bg = getattr(self.playing_game, 'loading_bg', None)

            if bg and isinstance(bg, pygame.Surface):
                screen.blit(bg, (self.x_middle, self.y_middle))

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
