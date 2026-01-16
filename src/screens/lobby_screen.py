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
    """Lobby screen showing team areas and players."""

    def __init__(self, game_logic: GameLogic) -> None:
        """Initialize the lobby screen.

        Args:
            game_logic: Reference to the GameLogic instance.
        """
        super().__init__(game_logic)
        self.font_title = pygame.font.Font(None, 100)
        self.font_label = pygame.font.Font(None, 48)
        self.font_player = pygame.font.Font(None, 36)
        
        # Dark color scheme
        self.bg_color = (20, 20, 30)
        self.text_color = (240, 240, 250)
        self.player_box_color = (240, 240, 250)
        self.player_box_border = (50, 50, 60)
        self.button_color = (80, 80, 90)
        self.button_hover_color = (100, 100, 110)
        self.button_text_color = (240, 240, 250)
        
        # Button dimensions
        self.button_width = 200
        self.button_height = 60
        
        # Create button rectangles
        self.ready_button = pygame.Rect(150, 530, self.button_width, self.button_height)
        self.exit_button = pygame.Rect(450, 530, self.button_width, self.button_height)
        
        # Player ready states (track which players are ready)
        self.ready_states: dict[str, bool] = {}

    def handle_click(self, pos: tuple[int, int]) -> None:
        """Handle mouse click on lobby buttons.

        Args:
            pos: Mouse position (x, y).
        """
        if self.ready_button.collidepoint(pos):
            # Confirm team selection (ready)
            if self.game_logic.my_team is not None:
                self.game_logic.client.put_to_send_queue({"type": "team_confirm"})
        elif self.exit_button.collidepoint(pos):
            from rocket_rally.client_game_logic import ClientState
            self.game_logic._reset_to_menu()
            self.game_logic.client.signal_disconnect()

    def draw(self, screen: pygame.Surface) -> None:
        """Draw the lobby screen based on current state.

        Args:
            screen: The pygame surface to draw on.
        """
        screen.fill(self.bg_color)

        from rocket_rally.client_game_logic import ClientState

        if self.game_logic.state == ClientState.CONNECTING:
            self._draw_connecting(screen)
        elif self.game_logic.state == ClientState.WAITING_FOR_PLAYERS:
            self._draw_waiting(screen)
        elif self.game_logic.state == ClientState.TEAM_SELECTION:
            # Draw title for lobby
            title = self.font_title.render("LOBBY", True, self.text_color)
            screen.blit(title, (400 - title.get_width() // 2, 50))
            self._draw_lobby_content(screen)

    def _draw_connecting(self, screen: pygame.Surface) -> None:
        """Draw the connecting message.

        Args:
            screen: The pygame surface to draw on.
        """
        text = self.font_label.render("Connecting...", True, self.text_color)
        screen.blit(text, (400 - text.get_width() // 2, 280))

    def _draw_waiting(self, screen: pygame.Surface) -> None:
        """Draw the waiting for players message.

        Args:
            screen: The pygame surface to draw on.
        """
        player_count = self.game_logic.player_count
        text = self.font_label.render(
            f"Waiting for players... ({player_count}/4)",
            True,
            self.text_color,
        )
        screen.blit(text, (400 - text.get_width() // 2, 280))

    def _draw_lobby_content(self, screen: pygame.Surface) -> None:
        """Draw the lobby with teams and players.

        Args:
            screen: The pygame surface to draw on.
        """
        # Draw Team A label
        team_a_label = self.font_label.render("Team A", True, self.text_color)
        screen.blit(team_a_label, (120, 120))

        # Draw Team B label
        team_b_label = self.font_label.render("Team B", True, self.text_color)
        screen.blit(team_b_label, (600, 120))

        # Draw players based on their team selection
        player_box_width = 200
        player_box_height = 50
        player_spacing = 10
        start_y = 180
        
        # Track how many players in each team for positioning
        left_count = 0
        right_count = 0
        unassigned_count = 0

        for player_id, selection in self.game_logic.team_selections.items():
            team = selection["team"]
            confirmed = selection["confirmed"]
            is_me = player_id == self.game_logic.my_player_id
            
            # Determine position based on team
            if team == "left":
                x = 100
                y = start_y + left_count * (player_box_height + player_spacing)
                left_count += 1
            elif team == "right":
                x = 500
                y = start_y + right_count * (player_box_height + player_spacing)
                right_count += 1
            else:
                # Unassigned - show in center
                x = 300
                y = start_y + unassigned_count * (player_box_height + player_spacing)
                unassigned_count += 1
            
            # Determine player display name
            player_name = player_id
            if is_me:
                player_name = f"{player_name} (YOU)"
            
            # Create player box
            box_rect = pygame.Rect(x, y, player_box_width, player_box_height)
            
            # Choose color based on ready state
            if confirmed:
                box_color = (100, 200, 100)  # Green when ready
            else:
                box_color = self.player_box_color  # White when not ready
            
            # Draw player box
            pygame.draw.rect(screen, box_color, box_rect)
            pygame.draw.rect(screen, self.player_box_border, box_rect, 2)
            
            # Draw player name
            text_color = (10, 10, 20)
            player_text = self.font_player.render(player_name, True, text_color)
            text_rect = player_text.get_rect(center=box_rect.center)
            screen.blit(player_text, text_rect)

        # Draw buttons
        mouse_pos = pygame.mouse.get_pos()
        
        # Ready button - only enabled if user has selected a team
        can_ready = self.game_logic.my_team is not None and not self.game_logic.my_confirmed
        if can_ready:
            ready_color = self.button_hover_color if self.ready_button.collidepoint(mouse_pos) else self.button_color
        else:
            ready_color = (60, 60, 70)  # Disabled color
        
        pygame.draw.rect(screen, ready_color, self.ready_button)
        pygame.draw.rect(screen, (50, 50, 60), self.ready_button, 3)
        
        # Change button text based on ready state
        if self.game_logic.my_confirmed:
            ready_text = self.font_label.render("Ready!", True, (100, 200, 100))
        else:
            ready_text = self.font_label.render("Ready", True, self.button_text_color)
        ready_text_rect = ready_text.get_rect(center=self.ready_button.center)
        screen.blit(ready_text, ready_text_rect)
        
        # Exit button
        exit_color = self.button_hover_color if self.exit_button.collidepoint(mouse_pos) else self.button_color
        pygame.draw.rect(screen, exit_color, self.exit_button)
        pygame.draw.rect(screen, (50, 50, 60), self.exit_button, 3)
        exit_text = self.font_label.render("Exit", True, self.button_text_color)
        exit_text_rect = exit_text.get_rect(center=self.exit_button.center)
        screen.blit(exit_text, exit_text_rect)
