import pygame
import src.screens.constants as constants
from typing import Protocol

class AppProtocol(Protocol):
    def go_to(self, name: str) -> None: ...


class Screen:
    def __init__(self, app: AppProtocol) -> None:
        self.app = app
        box_width = 800
        box_height = 600
        self.box_rect = pygame.Rect(
            (constants.WIDTH - box_width) // 2,
            (constants.HEIGHT - box_height) // 2,
            box_width,
            box_height,
        )

    def handle_event(self, event: pygame.event.Event) -> None:
        pass

    def update(self, dt: float) -> None:
        pass

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(constants.BG_COLOR)
        pygame.draw.rect(surface, constants.BLACK, self.box_rect, 2)
