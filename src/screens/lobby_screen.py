# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Lobby screen for connecting, waiting, and team selection states."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from .base_screen import BaseScreen

if TYPE_CHECKING:
    from rocket_rally.client_game_logic import GameLogic


class LobbyScreen(BaseScreen):
    """Lobby screen showing connecting, waiting, or team selection states."""

    def __init__(self, game_logic: GameLogic) -> None:
        """Initialize the lobby screen.

        Args:
            game_logic: Reference to the GameLogic instance.
        """
        super().__init__(game_logic)
        self.font = pygame.font.Font(None, 48)
        self.font_small = pygame.font.Font(None, 32)

    def draw(self, screen: pygame.Surface) -> None:
        """Draw the lobby screen based on current state.

        Args:
            screen: The pygame surface to draw on.
        """
        screen.fill((0, 0, 0))

        from rocket_rally.client_game_logic import ClientState

        if self.game_logic.state == ClientState.CONNECTING:
            self._draw_connecting(screen)
        elif self.game_logic.state == ClientState.WAITING_FOR_PLAYERS:
            self._draw_waiting(screen)
        elif self.game_logic.state == ClientState.TEAM_SELECTION:
            self._draw_team_selection(screen)

    def _draw_connecting(self, screen: pygame.Surface) -> None:
        """Draw the connecting screen.

        Args:
            screen: The pygame surface to draw on.
        """
        text = self.font.render("Connecting...", True, (255, 255, 255))
        screen.blit(text, (400 - text.get_width() // 2, 280))

    def _draw_waiting(self, screen: pygame.Surface) -> None:
        """Draw the waiting for players screen.

        Args:
            screen: The pygame surface to draw on.
        """
        player_count = self.game_logic.player_count
        text = self.font.render(
            f"Waiting for players... ({player_count}/4)",
            True,
            (255, 255, 255),
        )
        screen.blit(text, (400 - text.get_width() // 2, 280))

    def _draw_team_selection(self, screen: pygame.Surface) -> None:
        """Draw the team selection screen.

        Args:
            screen: The pygame surface to draw on.
        """
        screen.fill((30, 30, 30))

        title = self.font.render("Select Your Team", True, (255, 255, 255))
        screen.blit(title, (400 - title.get_width() // 2, 50))

        # Draw team labels
        left_lbl = self.font.render("LEFT", True, (100, 150, 255))
        right_lbl = self.font.render("RIGHT", True, (255, 150, 100))
        screen.blit(left_lbl, (150 - left_lbl.get_width() // 2, 120))
        screen.blit(right_lbl, (650 - right_lbl.get_width() // 2, 120))

        # Draw players
        y = 180
        for pid, sel in self.game_logic.team_selections.items():
            team = sel["team"]
            confirmed = sel["confirmed"]
            is_me = pid == self.game_logic.my_player_id
            x = 150 if team == "left" else 650 if team == "right" else 400
            color = (255, 255, 100) if is_me else (200, 200, 200)
            if confirmed:
                color = (100, 255, 100)
            label = f"{pid}" + (" (YOU)" if is_me else "") + (" [OK]" if confirmed else "")
            txt = self.font_small.render(label, True, color)
            screen.blit(txt, (x - txt.get_width() // 2, y))
            y += 50

        # Instructions
        if self.game_logic.my_confirmed:
            instr = "Waiting for others..."
        elif self.game_logic.my_team is None:
            instr = "Press LEFT or RIGHT to select team"
        else:
            instr = "Press ENTER to confirm"
        instr_txt = self.font_small.render(instr, True, (180, 180, 180))
        screen.blit(instr_txt, (400 - instr_txt.get_width() // 2, 450))
