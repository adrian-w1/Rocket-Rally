# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Screen."""

import pygame
from .constants import BLACK, BG_COLOR, WIDTH, HEIGHT
from typing import Protocol

class AppProtocol(Protocol):
    def go_to(self, name: str) -> None: ...


class Screen:
    def __init__(self, app: AppProtocol) -> None:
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
        pass

    def update(self, dt: float) -> None:
        pass

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(BG_COLOR)
        pygame.draw.rect(surface, BLACK, self.box_rect, 2)
