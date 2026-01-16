# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Menu screen for the client."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from .base_screen import BaseScreen

if TYPE_CHECKING:
    from rocket_rally.client_game_logic import GameLogic


class MenuScreen(BaseScreen):
    """Menu screen displaying title and prompt to start."""

    def __init__(self, game_logic: GameLogic) -> None:
        """Initialize the menu screen.

        Args:
            game_logic: Reference to the GameLogic instance.
        """
        super().__init__(game_logic)
        self.font_large = pygame.font.Font(None, 74)
        self.font_small = pygame.font.Font(None, 36)

    def draw(self, screen: pygame.Surface) -> None:
        """Draw the menu screen.

        Args:
            screen: The pygame surface to draw on.
        """
        screen.fill((0, 0, 0))

        title = self.font_large.render("Rocket Rally", True, (255, 255, 255))
        prompt = self.font_small.render("Press ENTER to Play", True, (200, 200, 200))

        screen.blit(title, (400 - title.get_width() // 2, 200))
        screen.blit(prompt, (400 - prompt.get_width() // 2, 350))
