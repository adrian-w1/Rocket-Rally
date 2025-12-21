# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Settings screen with a return button."""

from __future__ import annotations

import pygame

from .constants import BLACK
from .screen import AppProtocol, Screen
from .widgets import Button


class SettingsScreen(Screen):
    """Settings screen placeholder with a single Return button."""

    def __init__(self, app: AppProtocol) -> None:
        """Initialize the SettingsScreen with a return button."""
        super().__init__(app)
        self.title_font = pygame.font.SysFont(None, 80)
        self.label_font = pygame.font.SysFont(None, 36)

        # Return button placed inside the dialog (bottom-right)
        btn_y = self.box_rect.y + self.box_rect.height - 80
        self.return_btn = Button(
            rect=(self.box_rect.x + self.box_rect.width - 230, btn_y, 180, 50),
            text='Return',
            font=self.label_font,
            callback=self.on_return,
            bg_color=(200, 200, 200),
        )

    def on_return(self) -> None:
        """Go back to the home screen."""
        self.app.go_to('home')

    def handle_event(self, event: pygame.event.Event) -> None:
        """Handle events for the return button."""
        # Forward events to the return button
        self.return_btn.handle_event(event)

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the settings screen UI."""
        super().draw(surface)
        title_surf = self.title_font.render('SETTINGS',
                                           True, # noqa: FBT003
                                           BLACK)
        title_rect = title_surf.get_rect(center=(self.box_rect.centerx, self.box_rect.y + 60))
        surface.blit(title_surf, title_rect)

        # Draw return button
        self.return_btn.draw(surface)
