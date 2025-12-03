from constants import WIDTH, HEIGHT, BG_COLOR, BLACK
import pygame
from screen import Screen
class SettingsScreen(Screen):
    """Settings screen placeholder."""

    def __init__(self, app):
        super().__init__(app)
        self.title_font = pygame.font.SysFont(None, 80)

        box_width = 600
        box_height = 400
        self.box_rect = pygame.Rect(
            (WIDTH - box_width) // 2,
            (HEIGHT - box_height) // 2,
            box_width,
            box_height,
        )

    def handle_event(self, event):
        pass
    def draw(self, surface):
        surface.fill(BG_COLOR)  # Just a placeholder background
        pygame.draw.rect(surface, BLACK, self.box_rect, 2)

        title_surf = self.title_font.render("SETTINGS", True, BLACK)
        title_rect = title_surf.get_rect(center=(self.box_rect.centerx, self.box_rect.y + 60))
        surface.blit(title_surf, title_rect)