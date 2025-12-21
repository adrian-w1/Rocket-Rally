# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Join screen for entering username and server."""

import pygame

from .constants import BLACK, GREEN, RED
from .screen import AppProtocol, Screen
from .widgets import Button, TextInput


class JoinScreen(Screen):
    """Join screen for entering username and server.

    This screen provides text inputs for a username and a server name and
    buttons to return to the home screen or to join a game. It holds the
    input widgets and action buttons used by the join UI.
    """

    def __init__(self, app: AppProtocol) -> None:
        """Initialize the JoinScreen with input fields and buttons."""
        super().__init__(app)
        # Minimal Join screen with two text inputs (username, server)
        self.title_font = pygame.font.SysFont(None, 50)
        self.option_font = pygame.font.SysFont(None, 30)

        self.options = [
            ('Return', (-300, -250), lambda: app.go_to('home'), RED),
            ('Join', (0, 250), lambda: app.go_to('home'), GREEN),
        ]

        # Text inputs
        input_w, input_h = 360, 44
        self.username_input: TextInput = TextInput(
            rect=(self.box_rect.x + 200, self.box_rect.y + 120, input_w, input_h),
            font=self.option_font,
            placeholder='Username',
        )

        self.server_input: TextInput = TextInput(
            rect=(self.box_rect.x + 200, self.box_rect.y + 190, input_w, input_h),
            font=self.option_font,
            placeholder='Server name',
        )

        self.buttons = []
        for text, location, callback, color in self.options:
            rect = pygame.Rect(0, 0, 120, 50)
            rect.centerx = self.box_rect.centerx + location[0]
            rect.centery = self.box_rect.centery + location[1]
            self.buttons.append(Button(rect, text, self.option_font, callback, bg_color=color))

    def handle_event(self, event: pygame.event.Event) -> None:
        """Handle events for input fields and buttons."""
        # inputs first
        self.username_input.handle_event(event)
        self.server_input.handle_event(event)
        # then buttons
        for b in self.buttons:
            b.handle_event(event)

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the join screen UI."""
        super().draw(surface)

        title_surf = self.title_font.render('JOIN A GAME',
                                            True, # noqa: FBT003
                                            BLACK)
        title_rect = title_surf.get_rect(center=(self.box_rect.centerx, self.box_rect.y + 50))
        surface.blit(title_surf, title_rect)

        # labels and inputs
        label_font = self.option_font
        user_lbl = label_font.render('Username:',
                                     True, # noqa: FBT003
                                     BLACK)
        server_lbl = label_font.render('Server name:',
                                       True, # noqa: FBT003
                                       BLACK)
        surface.blit(user_lbl, (self.box_rect.x + 40, self.box_rect.y + 130))
        surface.blit(server_lbl, (self.box_rect.x + 40, self.box_rect.y + 200))

        self.username_input.draw(surface)
        self.server_input.draw(surface)

        for b in self.buttons:
            b.draw(surface)

    def update(self, dt: float) -> None:
        """Update the join screen state (placeholder)."""
