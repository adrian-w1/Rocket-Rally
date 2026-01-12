# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Lobby screen for team/user management."""

from collections.abc import Callable

import pygame

from .constants import BLACK, BUTTON_COLOR
from .screen import GameLogicProtocol, Screen
from .widgets import Button


class LobbyScreen(Screen):
    """Lobby screen showing Team A and Team B, available users in middle."""

    def __init__(self, app: GameLogicProtocol) -> None:
        """Initialize the LobbyScreen with teams, users, and buttons."""
        super().__init__(app)
        self.title_font = pygame.font.SysFont(None, 60)
        self.label_font = pygame.font.SysFont(None, 40)
        self.user_font = pygame.font.SysFont(None, 28)

        # Users in lobby (starts with placeholder or from hostscreen input)
        self.available_users: list[str] = []
        self.team_a: list[str] = []
        self.team_b: list[str] = []
        self.selected_user: str | None = None
        self.dragging_user: str | None = None
        self.drag_offset: tuple[int, int] = (0, 0)

        # Bottom buttons (inside dialog, above bottom)
        btn_y = self.box_rect.y + self.box_rect.height - 80

        self.ready_btn = Button(
            rect=(self.box_rect.x + 50, btn_y, 180, 50),
            text='Ready',
            font=self.label_font,
            # callback=self.on_ready,  # noqa: ERA001
            # Ruff disabled, later to be refactored
            # @Florian: After server is ready to habdle ready state,
            # we should also add the functionality here to send ready signal to server here.
            callback=self.on_start,
            bg_color=BUTTON_COLOR,
        )
        # Only READY button for MVP
        """
        self.start_btn = Button(
            rect=(self.box_rect.x + self.box_rect.width // 2 - 90, btn_y, 180, 50),
            text='Start Game',
            font=self.label_font,
            callback=self.on_start,
            bg_color=BUTTON_COLOR,
        )
        """

        self.exit_btn = Button(
            rect=(self.box_rect.x + self.box_rect.width - 230, btn_y, 180, 50),
            text='Exit',
            font=self.label_font,
            callback=self.on_exit,
            bg_color=BUTTON_COLOR,
        )

    def on_ready(self) -> None:
        """Handle the Ready button press."""
        print('Ready button pressed')

    def on_start(self) -> None:
        """Handle the Start Game button press."""
        print(f'Start Game: Team A={self.team_a}, Team B={self.team_b}')
        # Start the actual game screen (HUD with timer/score)
        self.app.go_to('game')

    def on_exit(self) -> None:
        """Handle the Exit button press."""
        self.app.go_to('home')

    def handle_event(self, event: pygame.event.Event) -> None:
        """Handle drag-and-drop and button events by delegating to helpers."""
        # Check button clicks
        self.ready_btn.handle_event(event)
        # Only READY button for MVP
        # self.start_btn.handle_event(event)  # noqa: ERA001
        self.exit_btn.handle_event(event)

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._handle_mouse_down(event.pos)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self._handle_mouse_up(event.pos)

    def _handle_mouse_down(self, pos: tuple[int, int]) -> None:
        """Try to start dragging a user from any of the three lists."""
        # Try available users (middle)
        if self._try_pick_user_from_list(
            self.available_users,
            pos,
            lambda i: (self.box_rect.centerx - 80, self.box_rect.y + 130 + i * 40),
        ):
            return

        # Try Team A users (left)
        if self._try_pick_user_from_list(
            self.team_a,
            pos,
            lambda i: (self.box_rect.x + 30, self.box_rect.y + 130 + i * 40),
        ):
            return

        # Try Team B users (right)
        self._try_pick_user_from_list(
            self.team_b,
            pos,
            lambda i: (self.box_rect.x + self.box_rect.width - 190, self.box_rect.y + 130 + i * 40),
        )

    def _try_pick_user_from_list(
        self, lst: list[str], pos: tuple[int, int], pos_func: Callable[[int], tuple[int, int]]
    ) -> bool:
        """Return True and start dragging if a user in lst is under pos (removing it from lst)."""
        for i, user in enumerate(lst):
            user_x, user_y = pos_func(i)
            user_rect = pygame.Rect(user_x, user_y, 160, 35)
            if user_rect.collidepoint(pos):
                self.dragging_user = user
                self.drag_offset = (pos[0] - user_rect.x, pos[1] - user_rect.y)
                lst.remove(user)
                return True
        return False

    def _handle_mouse_up(self, pos: tuple[int, int]) -> None:
        """Handle dropping the currently dragged user into the correct list/area."""
        if not self.dragging_user:
            return

        # Determine drop zones relative to dialog box
        left_bound = self.box_rect.x + self.box_rect.width // 3
        right_bound = self.box_rect.x + 2 * (self.box_rect.width // 3)
        user = self.dragging_user

        if pos[0] < left_bound:
            # Dropped on Team A area (left)
            if user in self.available_users:
                self.available_users.remove(user)
            self.team_a.append(user)
        elif pos[0] > right_bound:
            # Dropped on Team B area (right)
            if user in self.available_users:
                self.available_users.remove(user)
            self.team_b.append(user)
        elif user not in self.available_users:
            self.available_users.append(user)

        self.dragging_user = None

    def _draw_user_list(
        self, surface: pygame.Surface, users: list[str], x: int, color: tuple[int, int, int]
    ) -> None:
        """Draw a list of users at the specified x position inside the dialog."""
        for i, user in enumerate(users):
            if user == self.dragging_user:
                continue
            y = self.box_rect.y + 130 + i * 40
            user_rect = pygame.Rect(x, y, 160, 35)
            pygame.draw.rect(surface, color, user_rect)
            pygame.draw.rect(surface, BLACK, user_rect, 1)
            user_surf = self.user_font.render(
                user,
                True,  # noqa: FBT003
                BLACK,
            )
            user_rect_center = user_surf.get_rect(center=user_rect.center)
            surface.blit(user_surf, user_rect_center)

    def _draw_dragging_user(self, surface: pygame.Surface) -> None:
        """Draw the user currently being dragged at the mouse position."""
        if not self.dragging_user:
            return
        mouse_pos = pygame.mouse.get_pos()
        drag_rect = pygame.Rect(
            mouse_pos[0] - self.drag_offset[0],
            mouse_pos[1] - self.drag_offset[1],
            160,
            35,
        )
        pygame.draw.rect(surface, (150, 150, 255), drag_rect)
        pygame.draw.rect(surface, BLACK, drag_rect, 2)
        user_surf = self.user_font.render(
            self.dragging_user,
            True,  # noqa: FBT003
            BLACK,
        )
        user_rect_center = user_surf.get_rect(center=drag_rect.center)
        surface.blit(user_surf, user_rect_center)

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the lobby screen with Team A/B and available users."""
        super().draw(surface)

        # Get current number of players from game logic
        num_players = self.app.get_number_of_players()

        # Update available users based on number of players
        self.available_users = [f'Player {i + 1}' for i in range(max(0, num_players))]

        # Remove players already in teams
        for player in self.team_a + self.team_b:
            if player in self.available_users:
                self.available_users.remove(player)

        # Title
        title_surf = self.title_font.render(
            'LOBBY',
            True,  # noqa: FBT003
            BLACK,
        )
        title_rect = title_surf.get_rect(center=(self.box_rect.centerx, self.box_rect.y + 30))
        surface.blit(title_surf, title_rect)

        # Team A label (inside dialog, left)
        team_a_lbl = self.label_font.render(
            'Team A',
            True,  # noqa: FBT003
            BLACK,
        )
        surface.blit(team_a_lbl, (self.box_rect.x + 50, self.box_rect.y + 70))

        # Team B label (inside dialog, right, symmetric)
        team_b_lbl = self.label_font.render(
            'Team B',
            True,  # noqa: FBT003
            BLACK,
        )
        tb_x = self.box_rect.x + self.box_rect.width - 50
        tb_y = self.box_rect.y + 70
        team_b_rect = team_b_lbl.get_rect(topright=(tb_x, tb_y))
        surface.blit(team_b_lbl, team_b_rect)

        # Draw available users (middle)
        available_x = self.box_rect.centerx - 80
        self._draw_user_list(
            surface,
            self.available_users,
            available_x,
            (255, 255, 255),
        )

        # Draw Team A users
        team_a_x = self.box_rect.x + 30
        self._draw_user_list(surface, self.team_a, team_a_x, (200, 255, 200))

        # Draw Team B users
        team_b_x = self.box_rect.x + self.box_rect.width - 190
        self._draw_user_list(surface, self.team_b, team_b_x, (255, 200, 200))

        # Draw dragging user at mouse position
        self._draw_dragging_user(surface)

        # Draw buttons
        self.ready_btn.draw(surface)
        # Only READY button for MVP
        # self.start_btn.draw(surface)  # noqa: ERA001
        self.exit_btn.draw(surface)
