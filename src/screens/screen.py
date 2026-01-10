# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Base Screen class and GameLogicProtocol."""

from __future__ import annotations

from typing import Protocol

import pygame

from .constants import BG_COLOR, BLACK, HEIGHT, WIDTH


class GameLogicProtocol(Protocol):
    """Protocol for game logic interface."""

    def go_to(self, name: str) -> None:
        """Switch to the given screen/state."""

    def get_number_of_players(self) -> int:
        """Return the number of players connected."""


class Screen:
    """Base class for different screens in the application."""

    def __init__(self, app: GameLogicProtocol) -> None:
        """Initialize the base Screen with a reference to the app and dialog box rect."""
        self.app = app
        box_width = 800
        box_height = 600
        self.box_rect = pygame.Rect(
            (WIDTH - box_width) // 2,
            (HEIGHT - box_height) // 2,
            box_width,
            box_height,
        )

    def handle_event(self, event: pygame.event.Event) -> None:
        """Handle a pygame event (to be overridden by subclasses)."""

    def update(self, dt: float) -> None:
        """Update the screen state (to be overridden by subclasses)."""

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the screen background and dialog box."""
        surface.fill(BG_COLOR)
        pygame.draw.rect(surface, BLACK, self.box_rect, 2)
