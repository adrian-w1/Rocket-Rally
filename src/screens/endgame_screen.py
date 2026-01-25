# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Endgame screen for game over state."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from .base_screen import BaseScreen

if TYPE_CHECKING:
    from rocket_rally.client_game_logic import GameLogic
    from rocket_rally.gui import PlayingGame


class EndgameScreen(BaseScreen):
    """Endgame screen displaying final score and menu options."""

    def __init__(self, game_logic: GameLogic, playing_game: PlayingGame) -> None:
        """Initialize the endgame screen.

        Args:
            game_logic: Reference to the GameLogic instance.
            playing_game: Reference to the GUI instance.
        """
        super().__init__(game_logic, playing_game)
        self.playing_game = playing_game
        self.y_middle = playing_game.y_middle
        self.end_blue_won = playing_game.end_blue_won
        self.end_orange_won = playing_game.end_orange_won
        self.end_tie = playing_game.end_tie
        self.font = playing_game.font

        self.antialiasing = True

        self.font_title = pygame.font.Font(self.font, 100)
        self.font_score = pygame.font.Font(self.font, 80)
        self.font_button = pygame.font.Font(self.font, 48)
        self.font_hint = pygame.font.Font(self.font, 36)

        # Dark color scheme
        self.bg_color = (20, 20, 30)
        self.title_color = (240, 240, 250)
        self.score_color = (255, 215, 0)  # Gold color
        self.winner_color = (100, 255, 100)  # Green for winner
        self.button_color = (240, 240, 250)
        self.button_hover_color = (200, 200, 210)
        self.text_color = (10, 10, 20)
        self.hint_color = (180, 180, 200)

        # Button dimensions
        self.button_width = 400
        self.button_height = 70
        self.button_spacing = 20

        # Create button rectangles
        center_x = 600  # Center for 1200px width
        start_y = 580

        self.menu_button = pygame.Rect(
            center_x - self.button_width // 2, start_y, self.button_width, self.button_height
        )

        self.quit_button = pygame.Rect(
            center_x - self.button_width // 2,
            start_y + self.button_height + self.button_spacing,
            self.button_width,
            self.button_height,
        )

    def handle_click(self, pos: tuple[int, int]) -> None:
        """Handle mouse click on endgame buttons.

        Args:
            pos: Mouse position (x, y).
        """
        if self.menu_button.collidepoint(pos):
            self.game_logic.reset_to_menu()
        elif self.quit_button.collidepoint(pos):
            self.game_logic.client.stop_event.set()

    def draw(self, screen: pygame.Surface) -> None:
        """Draw the endgame screen.

        Args:
            screen: The pygame surface to draw on.
        """
        screen.fill(self.bg_color)

        # Draw final score
        score_left = self.game_logic.gamestate.score.left
        score_right = self.game_logic.gamestate.score.right

        # Draw winner text (left=blue, right=orange)
        if score_left > score_right:
            score_display = f'{score_left} - {score_right}'
            screen.blit(self.end_blue_won, (0, -320))
        elif score_right > score_left:
            score_display = f'{score_right} - {score_left}'
            screen.blit(self.end_orange_won, (0, -320))
        else:
            score_display = f'{score_left} - {score_right}'
            screen.blit(self.end_tie, (0, -320))

        score_text = self.font_score.render(score_display, self.antialiasing, self.score_color)
        screen.blit(score_text, (600 - score_text.get_width() // 2, 130))
        # Draw title
        title = self.font_title.render('GAME OVER', self.antialiasing, self.title_color)
        screen.blit(title, (600 - title.get_width() // 2, 0))

        # it seems picture is too crowded
        """
        winner = self.font_button.render(winner_text, True, self.winner_color)  # noqa: FBT003
        screen.blit(winner, (600 - winner.get_width() // 2, 0))
        """

        # Get mouse position for hover effect
        mouse_pos = pygame.mouse.get_pos()

        # Draw buttons
        for button, text in [
            (self.menu_button, 'Return to Menu'),
            (self.quit_button, 'Quit'),
        ]:
            # Button background with hover effect
            color = self.button_hover_color if button.collidepoint(mouse_pos) else self.button_color
            pygame.draw.rect(screen, color, button)
            pygame.draw.rect(screen, (50, 50, 60), button, 3)  # Border

            # Button text
            text_surf = self.font_button.render(text, self.antialiasing, self.text_color)
            text_rect = text_surf.get_rect(center=button.center)
            screen.blit(text_surf, text_rect)
