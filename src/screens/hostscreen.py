import pygame
from screen import Screen
from widgets import Button
from constants import WIDTH, HEIGHT, BG_COLOR, BLACK, RED, GREEN

class HostScreen(Screen):
    def __init__(self, app):
        super().__init__(app)
        # Placeholder for HostScreen implementation
        self.title_font = pygame.font.SysFont(None, 50)
        self.option_font = pygame.font.SysFont(None, 20)

        self.options = [
            ("Return", (-250, -150), lambda: app.go_to("home"), RED),  # red
            ("Start", (0, 150), lambda: app.go_to("home"), GREEN),  # green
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

        for text, location, callback, color in self.options:
            rect = pygame.Rect(0, 0, 70, 30)
            rect.centerx = self.box_rect.centerx + location[0]
            rect.centery = self.box_rect.centery + location[1]
            self.buttons.append(Button(rect, text, self.option_font, callback, bg_color=color))

    
    def handle_event(self, event):
        for b in self.buttons:
            b.handle_event(event)

    def draw(self, surface):
        surface.fill(BG_COLOR)  # Just a placeholder background
        pygame.draw.rect(surface, BLACK, self.box_rect, 2)

        title_surf = self.title_font.render("HOST A GAME", True, BLACK)
        title_rect = title_surf.get_rect(center=(self.box_rect.centerx, self.box_rect.y + 50))
        surface.blit(title_surf, title_rect)

        for b in self.buttons:
            b.draw(surface)

    def update(self, dt):
        pass