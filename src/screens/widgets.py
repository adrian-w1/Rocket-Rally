# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""UI widgets: Button and TextInput for pygame."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable

import pygame

from .constants import BLACK, BUTTON_COLOR, BUTTON_HOVER


class Button:
    """A clickable button widget for pygame.

    Attributes;
    ----------
    rect : pygame.Rect
        Position and size of the button.
    text : str
        Label text rendered on the button.
    font : pygame.font.Font
        Font used to render the label.
    callback : Callable[[], None]
        Function called when the button is clicked.
    bg_color : tuple[int, int, int]
        Background color of the button.
    """

    def __init__(
        self,
        rect: pygame.Rect | tuple[int, int, int, int],
        text: str,
        font: pygame.font.Font,
        callback: Callable[[], None],
        bg_color: tuple[int, int, int] = BUTTON_COLOR,
    ) -> None:
        """Initialize a Button widget."""
        self.rect = pygame.Rect(rect)
        self.text = text
        self.font = font
        self.callback = callback
        self.bg_color = bg_color

    def handle_event(self, event: pygame.event.Event) -> None:
        """Handle mouse click events for the button."""
        if (
            event.type == pygame.MOUSEBUTTONDOWN
            and event.button == 1
            and self.rect.collidepoint(event.pos)
        ):
            self.callback()

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the button on the given surface."""
        mouse_pos = pygame.mouse.get_pos()
        color = BUTTON_HOVER if self.rect.collidepoint(mouse_pos) else self.bg_color

        pygame.draw.rect(surface, color, self.rect)
        pygame.draw.rect(surface, BLACK, self.rect, 1)

        text_surf = self.font.render(
            self.text,
            True,  # noqa: FBT003
            BLACK,
        )
        text_rect = text_surf.get_rect(center=self.rect.center)
        surface.blit(text_surf, text_rect)


class TextInput:
    """Simple TextInput widget for pygame.

    - Click to focus.
    - Type to enter text. Backspace removes characters.
    - Press Enter to unfocus (optional behavior).
    """

    def __init__(
        self,
        rect: pygame.Rect | tuple[int, int, int, int],
        font: pygame.font.Font,
        placeholder: str = '',
        max_length: int = 32,
        bg_color: tuple[int, int, int] = (255, 255, 255),
    ) -> None:
        """Initialize a TextInput widget."""
        self.rect = pygame.Rect(rect)
        self.font = font
        self.text = ''
        self.active = False
        self.placeholder = placeholder
        self.max_length = max_length
        self.bg_color = bg_color
        self.border_color = BLACK
        self.placeholder_color = (150, 150, 150)
        self.text_color = BLACK

    def handle_event(self, event: pygame.event.Event) -> None:
        """Handle mouse and keyboard events for the text input."""
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.active = self.rect.collidepoint(event.pos)

        if event.type == pygame.KEYDOWN and self.active:
            if event.key == pygame.K_BACKSPACE:
                self.text = self.text[:-1]
            elif event.key == pygame.K_RETURN:
                # Unfocus on Enter
                self.active = False
            elif event.unicode and len(event.unicode) == 1 and len(self.text) < self.max_length:
                # Only append printable single characters
                self.text += event.unicode

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the text input on the given surface."""
        # background
        pygame.draw.rect(surface, self.bg_color, self.rect)
        # border (highlight when active)
        border_col = BUTTON_HOVER if self.active else self.border_color
        pygame.draw.rect(surface, border_col, self.rect, 2)

        # text or placeholder
        if self.text:
            display_text = self.text
            color = self.text_color
        else:
            display_text = self.placeholder
            color = self.placeholder_color

        text_surf = self.font.render(
            display_text,
            True,  # noqa: FBT003
            color,
        )
        text_rect = text_surf.get_rect(midleft=(self.rect.x + 8, self.rect.centery))
        surface.blit(text_surf, text_rect)

        # caret
        if self.active:
            caret_x = text_rect.right + 2
            caret_top = self.rect.y + 8
            caret_bottom = self.rect.y + self.rect.height - 8
            pygame.draw.line(
                surface, self.text_color, (caret_x, caret_top), (caret_x, caret_bottom), 2
            )
