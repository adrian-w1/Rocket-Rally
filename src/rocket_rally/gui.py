# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""GUI for Rocket Rally Game."""

import importlib.resources
import math

import pygame

from rocket_rally import logic as lg


class PlayingGame:
    """Orchestrates the main game loop and resource management.

    This class is responsible for initializing the Pygame environment,
    loading graphical assets, and setting up the initial state of game
    entities like cars, the ball, and the playing field.

    Attributes:
        screen (pygame.Surface): The main display window.
        screen_width (int): Horizontal resolution of the game window.
        screen_height (int): Vertical resolution of the game window.
        field_image (pygame.Surface): The scaled background image.
        ball (BallSprite): The active ball instance with physics properties.
        car_group (pygame.sprite.Group): A collection containing all CarSprite instances.
        walls (pygame.sprite.Group): Static wall boundaries for collision.
        goals (pygame.sprite.Group): Goal zones for score detection.
    """

    def __init__(self) -> None:
        """Initializes the game window, loads assets, and spawns all sprites.

        This constructor sets up the Pygame display, resolves file paths
        for textures using importlib, and calculates starting positions
        for both cars and the ball. It also initializes the physics
        groups for walls and goals.
        """
        pygame.init()

        self.info = pygame.display.Info()
        self.screen_width: int = 1200
        self.screen_height: int = 800
        self.screen = pygame.display.set_mode((self.screen_width, self.screen_height))
        self.field_image = self.create_image(
            pygame.image.load(
                str(importlib.resources.files('rocket_rally') / 'assets' / 'field.png')
            ).convert_alpha(),
            1,
        )

        icon_path = importlib.resources.files('rocket_rally') / 'assets' / 'game_icon.png'
        self.game_icon = pygame.image.load(str(icon_path)).convert_alpha()

        image_paths = [
            importlib.resources.files('rocket_rally') / 'assets' / 'cars' / 'orange.png',
            importlib.resources.files('rocket_rally') / 'assets' / 'cars' / 'blue.png',
        ] * 2

        self.ball_image = self.create_image(
            pygame.image.load(
                str(importlib.resources.files('rocket_rally') / 'assets' / 'ball.png')
            ),
            0.06,
        )

        self.car_images = [
            self.create_image(pygame.image.load(str(path)).convert_alpha(), 0.03)
            for path in image_paths
        ]
        # muss auf server passieren !!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
        self.start_positions = [
            (self.screen_width // 4, self.screen_height // 4),
            (3 * self.screen_width // 4, self.screen_height // 4),
            (self.screen_width // 4, 3 * self.screen_height // 4),
            (3 * self.screen_width // 4, 3 * self.screen_height // 4),
        ]

        self.start_angles_cars = [
            0.0,
            math.pi,
            0.0,
            math.pi,
        ]

        self.ball_start_position = [(self.screen_width // 2, self.screen_height // 2)]

        # initialize walls

        self.walls = lg.create_screen_walls(self.screen_width, self.screen_height)

        # initalize goals

        self.goals = lg.create_goals(self.screen_width, self.screen_height)

        # initialize ball

        self.ball = lg.BallSprite(
            x=self.screen_width // 2, y=self.screen_height // 2, image=self.ball_image
        )

        # initialize cars

        self.cars = []

        for img, (x, y), heading in zip(
            self.car_images, self.start_positions, self.start_angles_cars, strict=True
        ):
            car = lg.CarSprite(x, y, img)

            car.heading = heading

            car.update_from_pos()

            self.cars.append(car)

        self.car_group = pygame.sprite.Group(self.cars)

        self.timer = (0, 0)
        self.font = pygame.font.SysFont(None, 48)
        # goal counter
        self.score = {
            'left': 0,
            'right': 0,
        }

    def create_image(self, image: pygame.Surface, size: float) -> pygame.Surface:
        """Resizes a pygame image proportionally based on screen width.

        This method calculates the new width as a fraction of the total screen width
        and scales the height automatically to maintain the original aspect ratio.

        Args:
            image: The pygame Surface object that needs to be resized.
            size: A float representing the ratio of the screen width.

        Returns:
            A new pygame.Surface containing the scaled image.
        """
        window_width = self.screen_width

        image_width = int(window_width * size)
        image_height = int(image.get_height() * (image_width / image.get_width()))

        return pygame.transform.scale(image, (image_width, image_height))

    def draw_game(self) -> None:
        """Renders the current game state to the screen.

        This method handles the layered drawing process: it clears the screen,
        calculates the vertical centering for the field, and draws all game
        entities in the correct stacking order.
        """
        self.field_height = self.field_image.get_height()

        y_pos = (self.screen_height - self.field_height) // 2

        self.screen.fill('gray')

        self.screen.blit(self.field_image, (0, y_pos))
        self.screen.blit(self.ball_image, self.ball.rect)
        self.car_group.draw(self.screen)
        minutes, seconds = self.timer
        timer_text = f'{minutes:02d}:{seconds:02d}'
        antialias = True
        text_surface = self.font.render(timer_text, antialias, (255, 255, 255))
        self.screen.blit(text_surface, (10, 10))

        # Draw score temporary, make better later
        font = pygame.font.Font(None, 48)
        score_text = f'{self.score["left"]} : {self.score["right"]}'
        text_surface = font.render(score_text, 1, (255, 255, 255))
        self.screen.blit(text_surface, (self.screen_width // 2 - text_surface.get_width() // 2, 20))

    def draw_rectangles(self) -> None:
        """Draw rectangles of sprite entities and walls.

        Use function in server game logic to draw walls, goals and rectangles.

        """
        pygame.draw.rect(self.screen, (0, 255, 0), self.ball.rect, 2)

        for c in self.car_group:
            pygame.draw.rect(self.screen, (255, 0, 0), c.rect, 2)

        for wall in self.walls:
            pygame.draw.rect(self.screen, (255, 0, 0), wall.rect, 2)

        self.walls.draw(self.screen)
        for g in self.goals:
            g.draw(self.screen)

    def init_window(self) -> None:
        """Initializes the display surface and renders the initial background state.

        This method creates the Pygame window using the predefined dimensions,
        applies the base background color, and draws the initial wall layout
        along with their visual bounding boxes for layout verification.
        """
        self.screen = pygame.display.set_mode((self.screen_width, self.screen_height))
        self.screen.fill('gray')
        self.walls.draw(self.screen)
        for wall in self.walls:
            pygame.draw.rect(self.screen, (255, 0, 0), wall.rect, 2)
