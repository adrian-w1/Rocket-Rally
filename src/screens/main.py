import pygame
import sys
import constants
from homescreen import HomeScreen
from hostscreen import HostScreen
from joinscreen import JoinScreen
from lobbyscreen import LobbyScreen


class App:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Rocket Rally")
        self.screen = pygame.display.set_mode((constants.WIDTH, constants.HEIGHT))
        self.clock = pygame.time.Clock()

        # We only provide a minimal Menu/Home screen for now
        self.screens = {
            "home": HomeScreen(self),
            "host": HostScreen(self),
            "join": JoinScreen(self),
            "lobby": LobbyScreen(self),
        }
        self.current = self.screens["home"]

    def go_to(self, name):
        self.current = self.screens[name]

    def run(self):
        while True:
            dt = self.clock.tick(60) / 1000.0

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                self.current.handle_event(event)

            self.current.update(dt)
            self.current.draw(self.screen)
            pygame.display.flip()


if __name__ == "__main__":
    app = App()
    app.run()
