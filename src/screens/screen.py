# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Base Screen class and AppProtocol."""

import pygame
from .constants import BLACK, WIDTH, HEIGHT, BG_COLOR
from typing import Any, Protocol

class AppProtocol(Protocol):
    def go_to(self, name: str) -> None: ...


class Screen:
    def __init__(self, app: AppProtocol) -> None:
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
        pass

    def update(self, dt: float) -> None:
        """Update the screen state (to be overridden by subclasses)."""
        pass

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the screen background and dialog box."""
        surface.fill(BG_COLOR)
        pygame.draw.rect(surface, BLACK, self.box_rect, 2)
