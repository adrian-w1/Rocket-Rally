# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Base screen class for client game screens."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pygame

    from rocket_rally.client_game_logic import GameLogic


class BaseScreen:
    """Base class for all client screens."""

    def __init__(self, game_logic: GameLogic) -> None:
        """Initialize the base screen.

        Args:
            game_logic: Reference to the GameLogic instance.
        """
        self.game_logic = game_logic

    def draw(self, screen: pygame.Surface) -> None:
        """Draw the screen.

        Args:
            screen: The pygame surface to draw on.
        """
        raise NotImplementedError
