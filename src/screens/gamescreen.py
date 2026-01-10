# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Game screen with HUD, timer, pause, and score display."""

from __future__ import annotations

import pygame

from .constants import BLACK, BUTTON_COLOR
from .screen import GameLogicProtocol, Screen
from .widgets import Button


class GameScreen(Screen):
    """Main game screen with HUD: score, timer and a pause area.

    - Shows score as "0-0" centered at the top of the dialog box.
    - Shows a running timer at the top-right (MM:SS).
    - Shows a small pause area (button) at top-left; toggles pause state.
    """

    def __init__(self, app: GameLogicProtocol) -> None:
        """Initialize the GameScreen with HUD, timer, and pause controls."""
        super().__init__(app)
        self.title_font = pygame.font.SysFont(None, 64)
        self.hud_font = pygame.font.SysFont(None, 48)

        # Simple score state
        self.team_a_score = 0
        self.team_b_score = 0

        # Timer state (milliseconds)
        self.start_ticks = pygame.time.get_ticks()
        self.paused = False
        self.pause_start = 0
        self.paused_accum = 0

        # Pause button in dialog (small)
        btn_y = self.box_rect.y + 10
        self.pause_btn = Button(
            rect=(self.box_rect.x + 20, btn_y, 60, 40),
            text='II',
            font=self.hud_font,
            callback=self.toggle_pause,
            bg_color=BUTTON_COLOR,
        )

        # Pause-menu buttons (centered) - created but only used when paused
        menu_w, menu_h = 220, 260
        menu_x = self.box_rect.centerx - menu_w // 2
        menu_y = self.box_rect.centery - menu_h // 2

        self.menu_rect = pygame.Rect(menu_x, menu_y, menu_w, menu_h)

        self.resume_btn = Button(
            rect=(menu_x + 30, menu_y + 28, menu_w - 60, 48),
            text='Resume',
            font=self.hud_font,
            callback=self.toggle_pause,
            bg_color=(255, 255, 255),
        )

        self.restart_btn = Button(
            rect=(menu_x + 30, menu_y + 28 + 80, menu_w - 60, 48),
            text='Restart',
            font=self.hud_font,
            callback=self._restart,
            bg_color=(255, 255, 255),
        )

        self.quit_btn = Button(
            rect=(menu_x + 30, menu_y + 28 + 160, menu_w - 60, 48),
            text='Quit',
            font=self.hud_font,
            callback=self._quit_to_home,
            bg_color=(255, 255, 255),
        )

    def toggle_pause(self) -> None:
        """Toggle paused state and track pause timing."""
        if not self.paused:
            self.paused = True
            self.pause_start = pygame.time.get_ticks()
        else:
            self.paused = False
            self.paused_accum += pygame.time.get_ticks() - self.pause_start

    def is_paused(self) -> bool:
        """Return whether the game is currently paused."""
        return self.paused

    def handle_event(self, event: pygame.event.Event) -> None:
        """Route events to pause controls or pause-menu buttons when paused."""
        # always allow clicking the small pause button
        self.pause_btn.handle_event(event)

        # when paused, forward events to the menu buttons
        if self.paused:
            self.resume_btn.handle_event(event)
            self.restart_btn.handle_event(event)
            self.quit_btn.handle_event(event)

    def update(self, dt: float) -> None:
        """Update game state (placeholder)."""
        _ = dt

    def _format_time(self, ms: int) -> str:
        """Format milliseconds as MM:SS string."""
        seconds = ms // 1000
        m = seconds // 60
        s = seconds % 60
        return f'{m:02d}:{s:02d}'

    def draw(self, surface: pygame.Surface) -> None:
        """Render HUD and pause menu when active."""
        super().draw(surface)

        # Draw HUD: pause at left, score center, timer right
        # Pause button
        self.pause_btn.draw(surface)

        # Score centered at top inside dialog
        score_text = f'{self.team_a_score}-{self.team_b_score}'
        score_surf = self.title_font.render(
            score_text,
            True,  # noqa: FBT003
            BLACK,
        )
        score_rect = score_surf.get_rect(center=(self.box_rect.centerx, self.box_rect.y + 30))
        surface.blit(score_surf, score_rect)

        # Timer at top-right inside dialog
        now = pygame.time.get_ticks()
        elapsed = now - self.start_ticks - self.paused_accum
        if self.paused:
            # freeze elapsed while paused
            elapsed = self.pause_start - self.start_ticks - self.paused_accum

        time_s = self._format_time(max(0, int(elapsed)))
        time_surf = self.hud_font.render(
            time_s,
            True,  # noqa: FBT003
            BLACK,
        )
        time_rect = time_surf.get_rect(
            topright=(
                self.box_rect.x + self.box_rect.width - 20,
                self.box_rect.y + 18,
            )
        )
        surface.blit(time_surf, time_rect)

        # If paused, draw a translucent backdrop and the pause menu
        if self.paused:
            # translucent full-screen overlay
            overlay = pygame.Surface(
                (surface.get_width(), surface.get_height()), flags=pygame.SRCALPHA
            )
            overlay.fill((0, 0, 0, 120))
            surface.blit(overlay, (0, 0))

            # menu background (rounded rect-like)
            pygame.draw.rect(surface, (240, 240, 240), self.menu_rect, border_radius=8)

            # draw the buttons
            self.resume_btn.draw(surface)
            self.restart_btn.draw(surface)
            self.quit_btn.draw(surface)

    def _restart(self) -> None:
        """Restart the game: reset timer and scores."""
        self.start_ticks = pygame.time.get_ticks()
        self.paused = False
        self.pause_start = 0
        self.paused_accum = 0
        self.team_a_score = 0
        self.team_b_score = 0

    def _quit_to_home(self) -> None:
        """Quit to home screen."""
        self.app.go_to('home')
