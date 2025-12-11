from constants import WIDTH, HEIGHT, BG_COLOR, BLACK
import pygame
from screen import Screen
class SettingsScreen(Screen):
    """Settings screen placeholder."""

    def __init__(self, app):
        super().__init__(app)
        self.title_font = pygame.font.SysFont(None, 80)

    def handle_event(self, event):
        pass
    def draw(self, surface):
        super().draw(surface)
        title_surf = self.title_font.render("SETTINGS", True, BLACK)
        title_rect = title_surf.get_rect(center=(self.box_rect.centerx, self.box_rect.y + 60))
        surface.blit(title_surf, title_rect)