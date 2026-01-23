# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Lobby screen for connecting, waiting, and team selection states."""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

import pygame

from rocket_rally.client_state import ClientState

from .base_screen import BaseScreen

if TYPE_CHECKING:
    from rocket_rally.client_game_logic import GameLogic
    from rocket_rally.gui import PlayingGame


class PlayerBoxConfig(NamedTuple):
    """Configuration for drawing a player box."""

    x: int
    y: int
    width: int
    height: int


class PlayerCounts(NamedTuple):
    """Counts of players in each team category."""

    left: int
    right: int
    unassigned: int


class LobbyScreen(BaseScreen):
    """Lobby screen showing team areas and players."""

    def __init__(self, game_logic: GameLogic, playing_game: PlayingGame) -> None:
        """Initialize the lobby screen.

        Args:
            game_logic: Reference to the GameLogic instance.
            playing_game: Reference to the GUI instance.
        """
        super().__init__(game_logic)

        self.playing_game = playing_game
        self.x_middle = playing_game.x_middle
        self.y_middle = playing_game.y_middle

        if playing_game and hasattr(playing_game, 'loading_bg'):
            self.loading_bg = playing_game.loading_bg

        if playing_game and hasattr(playing_game, 'lobby_bg'):
            self.lobby_bg = playing_game.lobby_bg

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
        self.ready_button = pygame.Rect(350, 700, self.button_width, self.button_height)
        self.exit_button = pygame.Rect(650, 700, self.button_width, self.button_height)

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
                self.game_logic.client.put_to_send_queue({'type': 'team_confirm'})
        elif self.exit_button.collidepoint(pos):
            self.game_logic.reset_to_menu()
            self.game_logic.client.signal_disconnect()

    def draw(self, screen: pygame.Surface) -> None:
        """Draw the lobby screen based on current state.

        Args:
            screen: The pygame surface to draw on.
        """
        screen.fill(self.bg_color)

        if self.game_logic.state == ClientState.CONNECTING:
            self._draw_connecting(screen)
        elif self.game_logic.state == ClientState.WAITING_FOR_PLAYERS:
            self._draw_waiting(screen)
        elif self.game_logic.state == ClientState.TEAM_SELECTION:
            # Draw title for lobby
            title = self.font_title.render('LOBBY', True, self.text_color)  # noqa: FBT003 TODO
            bg = getattr(self, 'lobby_bg', None)
            if bg:
                # -310: good heuristic value to align background
                screen.blit(bg, (0, -310))

            screen.blit(title, (400 - title.get_width() // 2, 50))
            self._draw_lobby_content(screen)

    def _draw_connecting(self, screen: pygame.Surface) -> None:
        """Draw the connecting message.

        Args:
            screen: The pygame surface to draw on.
        """
        bg = getattr(self, 'loading_bg', None)
        if bg:
            screen.blit(bg, (self.x_middle, self.y_middle))

        text = self.font_label.render('Connecting...', True, self.text_color)  # noqa: FBT003 TODO
        text_rect = text.get_rect(center=(600, 400))
        screen.blit(text, text_rect)

    def _draw_waiting(self, screen: pygame.Surface) -> None:
        """Draw the waiting for players message.

        Args:
            screen: The pygame surface to draw on.
        """
        bg = getattr(self, 'loading_bg', None)
        if bg:
            screen.blit(bg, (self.x_middle, self.y_middle))

        player_count = self.game_logic.player_count
        text = self.font_label.render(
            f'Waiting for players... ({player_count}/4)',
            True,  # noqa: FBT003 TODO
            self.text_color,
        )
        text_rect = text.get_rect(center=(600, 400))
        screen.blit(text, text_rect)

    def _draw_lobby_content(self, screen: pygame.Surface) -> None:
        """Draw the lobby with teams and players.

        Args:
            screen: The pygame surface to draw on.
        """
        self._draw_team_labels(screen)
        self._draw_players(screen)
        self._draw_buttons(screen)

    def _draw_team_labels(self, screen: pygame.Surface) -> None:
        """Draw team labels.

        Args:
            screen: The pygame surface to draw on.
        """
        team_a_label = self.font_label.render('Blue Team', True, self.text_color)  # noqa: FBT003 TODO
        screen.blit(team_a_label, (200, 120))

        team_b_label = self.font_label.render('Orange Team', True, self.text_color)  # noqa: FBT003 TODO
        screen.blit(team_b_label, (760, 120))

    def _draw_players(self, screen: pygame.Surface) -> None:
        """Draw all players in their respective teams.

        Args:
            screen: The pygame surface to draw on.
        """
        player_box_width = 200
        player_box_height = 50
        player_spacing = 10
        start_y = 180

        left_count = 0
        right_count = 0
        unassigned_count = 0

        for player_id, selection in self.game_logic.team_selections.items():
            team = selection['team']
            confirmed = selection['confirmed']
            is_me = player_id == self.game_logic.my_player_id

            counts = PlayerCounts(left_count, right_count, unassigned_count)
            x, y, updated_counts = self._calculate_player_position(
                team,
                counts,
                start_y,
                player_box_height,
                player_spacing,
            )
            left_count, right_count, unassigned_count = updated_counts

            box_config = PlayerBoxConfig(x, y, player_box_width, player_box_height)
            self._draw_player_box(screen, player_id, is_me, confirmed, box_config)

    def _calculate_player_position(
        self,
        team: str | None,
        counts: PlayerCounts,
        start_y: int,
        box_height: int,
        spacing: int,
    ) -> tuple[int, int, PlayerCounts]:
        """Calculate player box position based on team.

        Args:
            team: Team assignment ('left', 'right', or None).
            counts: Current player counts for each team.
            start_y: Starting Y position.
            box_height: Height of player box.
            spacing: Spacing between boxes.

        Returns:
            Tuple of (x, y, updated_counts).
        """
        if team == 'left':
            return (
                200,
                start_y + counts.left * (box_height + spacing),
                PlayerCounts(counts.left + 1, counts.right, counts.unassigned),
            )
        if team == 'right':
            return (
                700,
                start_y + counts.right * (box_height + spacing),
                PlayerCounts(counts.left, counts.right + 1, counts.unassigned),
            )
        return (
            450,
            start_y + counts.unassigned * (box_height + spacing),
            PlayerCounts(counts.left, counts.right, counts.unassigned + 1),
        )

    def _draw_player_box(
        self,
        screen: pygame.Surface,
        player_id: str,
        is_me: bool,  # noqa: FBT001
        confirmed: bool,  # noqa: FBT001
        config: PlayerBoxConfig,
    ) -> None:
        """Draw a single player box.

        Args:
            screen: The pygame surface to draw on.
            player_id: Player identifier.
            is_me: Whether this is the current player.
            confirmed: Whether player is ready.
            config: Box position and dimensions.
        """
        player_name = f'{player_id} (YOU)' if is_me else player_id
        box_rect = pygame.Rect(config.x, config.y, config.width, config.height)
        box_color = (100, 200, 100) if confirmed else self.player_box_color

        pygame.draw.rect(screen, box_color, box_rect)
        pygame.draw.rect(screen, self.player_box_border, box_rect, 2)

        player_text = self.font_player.render(player_name, True, (10, 10, 20))  # noqa: FBT003 TODO
        text_rect = player_text.get_rect(center=box_rect.center)
        screen.blit(player_text, text_rect)

    def _draw_buttons(self, screen: pygame.Surface) -> None:
        """Draw ready and exit buttons.

        Args:
            screen: The pygame surface to draw on.
        """
        mouse_pos = pygame.mouse.get_pos()
        self._draw_ready_button(screen, mouse_pos)
        self._draw_exit_button(screen, mouse_pos)

    def _draw_ready_button(self, screen: pygame.Surface, mouse_pos: tuple[int, int]) -> None:
        """Draw the ready button.

        Args:
            screen: The pygame surface to draw on.
            mouse_pos: Current mouse position.
        """
        can_ready = self.game_logic.my_team is not None and not self.game_logic.my_confirmed
        if can_ready:
            ready_hover = self.ready_button.collidepoint(mouse_pos)
            ready_color = self.button_hover_color if ready_hover else self.button_color
        else:
            ready_color = (60, 60, 70)

        pygame.draw.rect(screen, ready_color, self.ready_button)
        pygame.draw.rect(screen, (50, 50, 60), self.ready_button, 3)

        if self.game_logic.my_confirmed:
            ready_text = self.font_label.render('Ready!', True, (100, 200, 100))  # noqa: FBT003
        else:
            ready_text = self.font_label.render('Ready', True, self.button_text_color)  # noqa: FBT003
        ready_text_rect = ready_text.get_rect(center=self.ready_button.center)
        screen.blit(ready_text, ready_text_rect)

    def _draw_exit_button(self, screen: pygame.Surface, mouse_pos: tuple[int, int]) -> None:
        """Draw the exit button.

        Args:
            screen: The pygame surface to draw on.
            mouse_pos: Current mouse position.
        """
        exit_hover = self.exit_button.collidepoint(mouse_pos)
        exit_color = self.button_hover_color if exit_hover else self.button_color
        pygame.draw.rect(screen, exit_color, self.exit_button)
        pygame.draw.rect(screen, (50, 50, 60), self.exit_button, 3)
        exit_text = self.font_label.render('Exit', True, self.button_text_color)  # noqa: FBT003
        exit_text_rect = exit_text.get_rect(center=self.exit_button.center)
        screen.blit(exit_text, exit_text_rect)
