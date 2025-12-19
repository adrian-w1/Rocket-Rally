import pygame
import constants

class Screen:
    def __init__(self, app) -> None:
        self.app = app
        box_width = 800
        box_height = 600
        self.box_rect = pygame.Rect(
            (constants.WIDTH - box_width) // 2,
            (constants.HEIGHT - box_height) // 2,
            box_width,
            box_height,
        )

    def handle_event(self, event) -> None:
        pass

    def update(self, dt) -> None:
        pass

    def draw(self, surface) -> None:
        surface.fill(constants.BG_COLOR)
        pygame.draw.rect(surface, constants.BLACK, self.box_rect, 2)
