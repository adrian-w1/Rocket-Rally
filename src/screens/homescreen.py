import pygame
import sys
from screen import Screen
from constants import WIDTH, HEIGHT, BG_COLOR, BLACK
from widgets import Button


class HomeScreen(Screen):
    """Minimal, modular menu screen.

    This screen only renders a menu and provides quit/placeholder actions.
    """

    def __init__(self, app):
        super().__init__(app)
        self.title_font = pygame.font.SysFont(None, 80)
        self.option_font = pygame.font.SysFont(None, 40)

        self.options = [
            ("Host a game", lambda: app.go_to("host")),
            ("Join game", lambda: print("Join selected (placeholder)")),
            ("Settings", lambda: print("Settings selected (placeholder)")),
            ("Quit", self.quit_game),
        ]

        self.buttons = []
        box_width = 600
        box_height = 400
        self.box_rect = pygame.Rect(
            (WIDTH - box_width) // 2,
            (HEIGHT - box_height) // 2,
            box_width,
            box_height,
        )

        start_y = self.box_rect.y + 140
        spacing = 60
        for i, (text, callback) in enumerate(self.options):
            rect = pygame.Rect(0, 0, 250, 45)
            rect.centerx = self.box_rect.centerx
            rect.y = start_y + i * spacing
            self.buttons.append(Button(rect, text, self.option_font, callback, bg_color=(255, 255, 255)))

    def quit_game(self):
        pygame.quit()
        sys.exit()

    def handle_event(self, event):
        for b in self.buttons:
            b.handle_event(event)

    def draw(self, surface):
        surface.fill(BG_COLOR)

        # outer box
        pygame.draw.rect(surface, BLACK, self.box_rect, 2)

        title_surf = self.title_font.render("MENU", True, BLACK)
        title_rect = title_surf.get_rect(center=(self.box_rect.centerx, self.box_rect.y + 60))
        surface.blit(title_surf, title_rect)

        for b in self.buttons:
            b.draw(surface)
