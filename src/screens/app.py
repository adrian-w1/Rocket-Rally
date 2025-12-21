# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Main App."""

import sys

import pygame

from .constants import HEIGHT, WIDTH
from .gamescreen import GameScreen
from .homescreen import HomeScreen
from .hostscreen import HostScreen
from .joinscreen import JoinScreen
from .lobbyscreen import LobbyScreen
from .settingsscreen import SettingsScreen


class App:
    """Main application class to manage screens and the main loop."""

    def __init__(self) -> None:
        """Initialize the main application and set up the window and screens."""
        pygame.init()
        pygame.display.set_caption('Rocket Rally')
        self.window = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()

        # Keep screen classes and instantiate a fresh instance on navigation
        self.screens = {
            'home': HomeScreen,
            'host': HostScreen,
            'join': JoinScreen,
            'lobby': LobbyScreen,
            'settings': SettingsScreen,
            'game': GameScreen,
        }

        # instantiate the initial screen
        self.current_screen = self.screens['home'](self)

    def go_to(self, name: str) -> None:
        """Navigate to a screen by name, creating a fresh instance.

        This ensures screens start with default state each time.
        """
        cls = self.screens.get(name)
        if cls is None:
            err = f'No such screen: {name}'
            raise KeyError(err)
        self.current_screen = cls(self)

    def run(self) -> None:
        """Main application loop: handle events, update, and draw."""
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
