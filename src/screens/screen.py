import pygame
from constants import WIDTH, HEIGHT, BG_COLOR, BLACK

class Screen:
    def __init__(self, app):
        self.app = app
        box_width = 800
        box_height = 600
        self.box_rect = pygame.Rect(
            (WIDTH - box_width) // 2,
            (HEIGHT - box_height) // 2,
            box_width,
            box_height,
        )

    def handle_event(self, event):
        pass

    def update(self, dt):
        pass

    def draw(self, surface):
        surface.fill(BG_COLOR)
        pygame.draw.rect(surface, BLACK, self.box_rect, 2)
