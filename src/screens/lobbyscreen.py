import pygame
from screen import Screen
from widgets import Button
from constants import WIDTH, HEIGHT, BG_COLOR, BLACK, BUTTON_COLOR


class LobbyScreen(Screen):
    """Lobby screen showing Team A and Team B, available users in middle."""

    def __init__(self, app):
        super().__init__(app)
        self.title_font = pygame.font.SysFont(None, 60)
        self.label_font = pygame.font.SysFont(None, 40)
        self.user_font = pygame.font.SysFont(None, 28)

        # Users in lobby (starts with placeholder or from hostscreen input)
        self.available_users = ['User 1', 'User 2', 'User 3', 'User 4']
        self.team_a = []
        self.team_b = []
        self.selected_user = None
        self.dragging_user = None
        self.drag_offset = (0, 0)

        # Bottom buttons
        self.ready_btn = Button(
            rect=(100, HEIGHT - 100, 200, 60),
            text='Ready',
            font=self.label_font,
            callback=self.on_ready,
            bg_color=BUTTON_COLOR,
        )

        self.start_btn = Button(
            rect=(WIDTH // 2 - 100, HEIGHT - 100, 200, 60),
            text='Start Game',
            font=self.label_font,
            callback=self.on_start,
            bg_color=BUTTON_COLOR,
        )

        self.exit_btn = Button(
            rect=(WIDTH - 300, HEIGHT - 100, 200, 60),
            text='Exit',
            font=self.label_font,
            callback=self.on_exit,
            bg_color=BUTTON_COLOR,
        )

    def on_ready(self):
        print('Ready button pressed')

    def on_start(self):
        print(f'Start Game: Team A={self.team_a}, Team B={self.team_b}')
        self.app.go_to('home')

    def on_exit(self):
        self.app.go_to('home')

    def handle_event(self, event):
        # Check button clicks
        self.ready_btn.handle_event(event)
        self.start_btn.handle_event(event)
        self.exit_btn.handle_event(event)

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            # Check available users (middle)
            for i, user in enumerate(self.available_users):
                user_rect = pygame.Rect(WIDTH // 2 - 80, 150 + i * 40, 160, 35)
                if user_rect.collidepoint(pos):
                    self.dragging_user = user
                    self.drag_offset = (pos[0] - user_rect.x, pos[1] - user_rect.y)
                    break

            # Check Team A users (left)
            for i, user in enumerate(self.team_a):
                user_rect = pygame.Rect(100, 150 + i * 40, 160, 35)
                if user_rect.collidepoint(pos):
                    self.dragging_user = user
                    self.drag_offset = (pos[0] - user_rect.x, pos[1] - user_rect.y)
                    self.team_a.remove(user)
                    break

            # Check Team B users (right)
            for i, user in enumerate(self.team_b):
                user_rect = pygame.Rect(WIDTH - 260, 150 + i * 40, 160, 35)
                if user_rect.collidepoint(pos):
                    self.dragging_user = user
                    self.drag_offset = (pos[0] - user_rect.x, pos[1] - user_rect.y)
                    self.team_b.remove(user)
                    break

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.dragging_user:
            pos = event.pos
            # Check if dropped on Team A area (left)
            if pos[0] < WIDTH // 3:
                if self.dragging_user in self.available_users:
                    self.available_users.remove(self.dragging_user)
                self.team_a.append(self.dragging_user)
            # Check if dropped on Team B area (right)
            elif pos[0] > 2 * WIDTH // 3:
                if self.dragging_user in self.available_users:
                    self.available_users.remove(self.dragging_user)
                self.team_b.append(self.dragging_user)
            else:
                # Dropped in middle, add back to available
                if self.dragging_user not in self.available_users:
                    self.available_users.append(self.dragging_user)

            self.dragging_user = None

    def draw(self, surface):
        super().draw(surface)

        # Title
        title_surf = self.title_font.render('LOBBY', True, BLACK)
        title_rect = title_surf.get_rect(center=(WIDTH // 2, 30))
        surface.blit(title_surf, title_rect)

        # Team A label
        team_a_lbl = self.label_font.render('Team A', True, BLACK)
        surface.blit(team_a_lbl, (80, 110))

        # Team B label
        team_b_lbl = self.label_font.render('Team B', True, BLACK)
        surface.blit(team_b_lbl, (WIDTH - 250, 110))

        # Draw available users (middle)
        for i, user in enumerate(self.available_users):
            if user == self.dragging_user:
                continue  # Skip, draw at mouse pos later
            user_rect = pygame.Rect(WIDTH // 2 - 80, 150 + i * 40, 160, 35)
            color = (255, 255, 255)
            pygame.draw.rect(surface, color, user_rect)
            pygame.draw.rect(surface, BLACK, user_rect, 1)
            user_surf = self.user_font.render(user, True, BLACK)
            user_rect_center = user_surf.get_rect(center=user_rect.center)
            surface.blit(user_surf, user_rect_center)

        # Draw Team A users
        for i, user in enumerate(self.team_a):
            if user == self.dragging_user:
                continue  # Skip, draw at mouse pos later
            user_rect = pygame.Rect(100, 150 + i * 40, 160, 35)
            pygame.draw.rect(surface, (200, 255, 200), user_rect)
            pygame.draw.rect(surface, BLACK, user_rect, 1)
            user_surf = self.user_font.render(user, True, BLACK)
            user_rect_center = user_surf.get_rect(center=user_rect.center)
            surface.blit(user_surf, user_rect_center)

        # Draw Team B users
        for i, user in enumerate(self.team_b):
            if user == self.dragging_user:
                continue  # Skip, draw at mouse pos later
            user_rect = pygame.Rect(WIDTH - 260, 150 + i * 40, 160, 35)
            pygame.draw.rect(surface, (255, 200, 200), user_rect)
            pygame.draw.rect(surface, BLACK, user_rect, 1)
            user_surf = self.user_font.render(user, True, BLACK)
            user_rect_center = user_surf.get_rect(center=user_rect.center)
            surface.blit(user_surf, user_rect_center)

        # Draw dragging user at mouse position
        if self.dragging_user:
            mouse_pos = pygame.mouse.get_pos()
            drag_rect = pygame.Rect(
                mouse_pos[0] - self.drag_offset[0],
                mouse_pos[1] - self.drag_offset[1],
                160,
                35,
            )
            pygame.draw.rect(surface, (150, 150, 255), drag_rect)
            pygame.draw.rect(surface, BLACK, drag_rect, 2)
            user_surf = self.user_font.render(self.dragging_user, True, BLACK)
            user_rect_center = user_surf.get_rect(center=drag_rect.center)
            surface.blit(user_surf, user_rect_center)

        # Draw buttons
        self.ready_btn.draw(surface)
        self.start_btn.draw(surface)
        self.exit_btn.draw(surface)

    def update(self, dt):
        pass
