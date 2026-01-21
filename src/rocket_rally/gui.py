# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""GUI for Rocket Rally Game."""

from __future__ import annotations

import importlib.resources
import math
<<<<<<< HEAD
from typing import TYPE_CHECKING
=======
from importlib.resources.abc import Traversable
>>>>>>> 9f9678d (Add video background to menu screen and tests for it)

import PIL.Image
import pygame
from moviepy.editor import VideoFileClip

from rocket_rally import logic as lg

if TYPE_CHECKING:
    from rocket_rally.message_format import TeamType


class VideoNotFoundError(FileNotFoundError):
    """Exception raised when a specific video file is missing."""

    def __init__(self, resource: object) -> None:
        """Initialize the error with the missing resource path."""
        super().__init__(f'Video not found: {resource}')


class VideoProcessingError(RuntimeError):
    """Exception raised for errors during video processing (codecs, resizing)."""

    def __init__(self, resource: object) -> None:
        """Initialize the error with the problematic resource and a hint."""
        message = (
            f'Failed to process video file: {resource}. '
            'Check your codecs and Pillow version compatibility.'
        )
        super().__init__(message)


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

        assets = importlib.resources.files('rocket_rally') / 'assets'

        def load_img(name: str, folder: str = '') -> pygame.Surface:
            path = assets / folder / name
            return pygame.image.load(str(path)).convert_alpha()

        self._load_menu_video(assets)

        self.field_image = self.create_image(load_img('field.png'), 1.0)
        self.field_height = self.field_image.get_height()
        self.field_width = self.field_image.get_width()
        self.loading_bg = self.create_image(load_img('loading_screen.png'), 1.0)
        self.lobby_bg = load_img('lobby.png')
        self.game_icon = load_img('game_icon.png')
        self.ball_image = self.create_image(load_img('ball.png'), 0.06)
        self.boost_image = self.create_image(load_img('boost.png'), 0.02)

        car_colors = ['blue.png', 'orange.png'] * 2
        self.car_images = [self.create_image(load_img(color, 'cars'), 0.03) for color in car_colors]

        # muss auf server passieren !!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
        self.start_positions = [
            (int(self.screen_width * x_factor), int(self.screen_height * y_factor))
            for y_factor in [0.25, 0.75]
            for x_factor in [0.25, 0.75]
        ]

        mid_x, mid_y = self.screen_width // 2, self.screen_height // 2

        self.x_middle = (self.screen_width - self.field_width) // 2
        self.y_middle = (self.screen_height - self.field_height) // 2
        self.ball_start_position = (mid_x, mid_y)
        self.start_angles_cars = [0.0, math.pi] * 2
        self.timer = (0, 0)
        self.score = {'left': 0, 'right': 0}

        self.walls = lg.create_screen_walls(self.screen_width, self.screen_height)
        self.boosts = lg.create_initial_boosts(self.boost_image)
        self.goals = lg.create_goals(self.screen_width, self.screen_height)
        self.ball = lg.BallSprite(x=mid_x, y=mid_y, image=self.ball_image)

        self.car_group: pygame.sprite.Group[lg.CarSprite] = pygame.sprite.Group()
        for img, (x, y), heading in zip(
            self.car_images, self.start_positions, self.start_angles_cars, strict=True
        ):
            car = lg.CarSprite(x, y, img)
            car.heading = heading
            car.update_from_pos()
            self.car_group.add(car)

    @staticmethod
    def _ensure_pillow_compatibility() -> None:
        """Fixes compatibility between MoviePy and newer Pillow versions."""
        if not hasattr(PIL.Image, 'ANTIALIAS'):
            PIL.Image.ANTIALIAS = PIL.Image.LANCZOS

    def _load_menu_video(self, assets: Traversable) -> None:
        """Initializes the menu video and sets its duration.

        This method ensures Pillow compatibility, checks for the existence
        of the video file, and attempts to load it using MoviePy.

        Args:
            assets (Traversable): The asset directory containing the video.

        Raises:
            VideoNotFoundError: If the 'menu.mov' file does not exist.
            VideoProcessingError: If the video file is corrupted or
                incompatible with the current codecs/Pillow version.
        """
        self._ensure_pillow_compatibility()

        video_resource = assets / 'menu.mov'
        if not video_resource.is_file():
            raise VideoNotFoundError(video_resource)

        try:
            with importlib.resources.as_file(video_resource) as local_path:
                clip = (
                    VideoFileClip(str(local_path))
                    .without_audio()
                    .resize((self.screen_width, self.screen_height))
                )

                self.menu_video = clip
                self.video_duration = getattr(clip, 'duration', 0.0)

        except (OSError, AttributeError) as err:
            raise VideoProcessingError(video_resource) from err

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

    def draw_game(self, my_player_id: str | None = None) -> None:
        """Renders the current game state to the screen.

        This method handles the layered drawing process: it clears the screen,
        calculates the vertical centering for the field, and draws all game
        entities in the correct stacking order.

        Args:
            my_player_id: The player ID of the local player (e.g., 'p1') to draw indicator.
        """
        self.field_height = self.field_image.get_height()

        self.screen.fill('gray')

        self.screen.blit(self.field_image, (0, self.y_middle))
        self.screen.blit(self.ball_image, self.ball.rect)
        self.car_group.draw(self.screen)
        self._draw_player_indicator(my_player_id)
        minutes, seconds = self.timer
        timer_text = f'{minutes:02d}:{seconds:02d}'
        antialias = True

        font = pygame.font.Font(None, 48)
        score_text = f'{self.score["left"]} : {self.score["right"]}'
        text_surface = font.render(score_text, 1, (255, 255, 255))
        self.screen.blit(text_surface, (self.screen_width // 2 - text_surface.get_width() // 2, 20))

        text_surface = font.render(timer_text, antialias, (255, 255, 255))
        self.screen.blit(text_surface, (10, 10))

        for b in self.boosts:
            if b.active:
                self.screen.blit(self.boost_image, b.rect)

        self._draw_player_boost(my_player_id)

    def _draw_player_indicator(self, my_player_id: str | None) -> None:
        """Draw a small triangle above the player's own car.

        Args:
            my_player_id: The player ID (e.g., 'p1') or None if not set.
        """
        # this function was written by AI
        if my_player_id is None or not my_player_id.startswith('p'):
            return
        idx = int(my_player_id[1]) - 1
        cars = list(self.car_group.sprites())
        if not 0 <= idx < len(cars):
            return
        car = cars[idx]
        color = (255, 50, 50)  # Red indicator
        # Fixed radius circle around car center; triangle at top of circle
        radius, size = 50, 8
        cx, tip_y = round(car.position.x), round(car.position.y) - radius
        points = [(cx - size, tip_y - size), (cx + size, tip_y - size), (cx, tip_y)]
        pygame.draw.polygon(self.screen, color, points)

    def _draw_player_boost(self, my_player_id: str | None) -> None:
        if my_player_id is None or not my_player_id.startswith('p'):
            return
        idx = int(my_player_id[1]) - 1
        cars = list(self.car_group.sprites())
        if not 0 <= idx < len(cars):
            return
        car = cars[idx]
        if car.boost_amount:
            # Note: placeholder for @Adrian
            self.screen.blit(self.boost_image, (600, 700))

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

    def update_car_colors(self, player_teams: dict[str, TeamType]) -> None:
        """Update car images based on team assignments.

        Assigns blue color to left team players and orange to right team players.

        Args:
            player_teams: Mapping of player_id (p1, p2, etc.) to team ('left' or 'right').
        """
        cars = list(self.car_group.sprites())
        for i, car in enumerate(cars):
            player_id = f'p{i + 1}'
            team = player_teams.get(player_id)
            if team == 'left':
                car.image = self.car_images[0]  # blue
            elif team == 'right':
                car.image = self.car_images[1]  # orange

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
