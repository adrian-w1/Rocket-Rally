import sys
import os
# Add project root directory to sys.path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

import pygame
import sys
import src.screens.constants as constants
import src.screens.homescreen as homescreen
import src.screens.hostscreen as hostscreen
import src.screens.joinscreen as joinscreen
import src.screens.lobbyscreen as lobbyscreen
import src.screens.settingsscreen as settingsscreen
import src.screens.gamescreen as gamescreen


class App:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption("Rocket Rally")
        self.window = pygame.display.set_mode((constants.WIDTH, constants.HEIGHT))
        self.clock = pygame.time.Clock()

        # Keep screen classes and instantiate a fresh instance on navigation
        self.screens = {
            'home': homescreen.HomeScreen,
            'host': hostscreen.HostScreen,
            'join': joinscreen.JoinScreen,
            'lobby': lobbyscreen.LobbyScreen,
            'settings': settingsscreen.SettingsScreen,
            'game': gamescreen.GameScreen,
        }

        # instantiate the initial screen
        self.current_screen = self.screens['home'](self)

    def go_to(self, name: str) -> None:
        """Navigate to `name` by creating a fresh screen instance.

        This ensures screens start with default state each time.
        """
        cls = self.screens.get(name)
        if cls is None:
            raise KeyError(f'No such screen: {name}')
        self.current_screen = cls(self)

    def run(self) -> None:
        while True:
            dt = self.clock.tick(60) / 1000.0

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                self.current_screen.handle_event(event)

            self.current_screen.update(dt)
            self.current_screen.draw(self.window)
            pygame.display.flip()

if __name__ == "__main__":
    app = App()
    app.run()
