# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""GUI for Rocket Rally Game."""

from __future__ import annotations

import importlib.resources
import math
from typing import TYPE_CHECKING

import pygame
from moviepy.editor import VideoFileClip  # type: ignore[import-untyped]
from PIL import Image

from rocket_rally import logic as lg

if TYPE_CHECKING:
    from importlib.resources.abc import Traversable

    from rocket_rally.message_format import TeamType


class PlayingGame:
    """Orchestrates the main game loop, resource management, and sprite state.

    Attributes:
        screen: The main display surface.
        screen_width: Horizontal window resolution.
        screen_height: Vertical window resolution.
        field_image: The scaled background surface.
        ball: The active ball sprite instance.
        car_group: Container for all car sprite instances.
        walls: Physics groups for boundary collision.
        goals: Detection zones for scoring.
    """

    def __init__(self) -> None:
        """Initializes the display, loads all assets, and spawns game entities.

        Sets up the Pygame environment, resolves resource paths, scales textures,
        and defines the initial physics state for cars, balls, and boundaries.
        """
        pygame.init()

        self.info = pygame.display.Info()
        self.screen_width: int = 1200
        self.screen_height: int = 800
        self.screen = pygame.display.set_mode((self.screen_width, self.screen_height))

        self.mid_x = self.screen_width // 2
        self.mid_y = self.screen_height // 2

        assets = importlib.resources.files('rocket_rally') / 'assets'
        self._init_assets(assets)
        self._load_menu_video(assets)

        self._init_game_metrics()

        self._init_entities()

    def _init_assets(self, assets: Traversable) -> None:
        """Loads and scales all graphical and font resources."""

        def load_img(name: str, folder: str = '') -> pygame.Surface:
            path = assets / folder / name
            return pygame.image.load(str(path)).convert_alpha()

        # Backgrounds
        self.field_image = self.create_image(load_img('field.png', 'backgrounds'), 1.0)
        self.field_width, self.field_height = self.field_image.get_size()
        self.loading_bg = self.create_image(load_img('loading_screen.png', 'backgrounds'), 1.0)
        self.lobby_bg = self.create_image(load_img('lobby.png', 'backgrounds'), 1.0)

        # End Screens
        self.end_blue_won = self.create_image(load_img('blue_won.png', 'backgrounds'), 1.0)
        self.end_orange_won = self.create_image(load_img('orange_won.png', 'backgrounds'), 1.0)
        self.end_tie = self.create_image(load_img('tie.png', 'backgrounds'), 1.0)

        # Fonts
        self.score_font_path = str(assets / 'Jersey25-Regular.ttf')
        self.score_font = pygame.font.Font(self.score_font_path, 50)
        self.alarm_font = pygame.font.Font(self.score_font_path, 60)
        self.font = str(assets / 'Anta-Regular.ttf')

        # Objects & UI
        self.score_template = self.create_image(load_img('score_template.png'), 0.25)
        self.game_icon = load_img('game_icon.png')
        self.ball_image = self.create_image(load_img('ball.png'), 0.06)
        self.boost_image = self.create_image(load_img('boost.png'), 0.05)
        self.boost_display = self.create_image(load_img('boost_display.png'), 0.18)

        # Cars
        self.blue_3d_car = self.create_image(load_img('blue_3d.png', 'cars'), 0.1)
        self.orange_3d_car = self.create_image(load_img('orange_3d.png', 'cars'), 0.1)
        self.blue_car = self.create_image(load_img('blue.png', 'cars'), 0.03)
        self.orange_car = self.create_image(load_img('orange.png', 'cars'), 0.03)
        self.car_images = [self.blue_car, self.blue_car, self.blue_car, self.blue_car]

        # Pre-generate rotated images for both car colors
        self.blue_car_rotations = self._generate_rotations(self.blue_car)
        self.orange_car_rotations = self._generate_rotations(self.orange_car)

    def _generate_rotations(
        self, base_image: pygame.Surface, rotations: int = 360
    ) -> tuple[list[pygame.Surface], list[pygame.mask.Mask]]:
        """Generate pre-rotated images and masks for a car.

        Args:
            base_image: The base car image to rotate.
            rotations: Number of rotation steps (default 360 for 1-degree precision).

        Returns:
            Tuple of (rotated_images, rotated_masks).
        """
        rot_img = []
        rot_masks = []
        min_angle_deg = 360.0 / rotations

        # this was done with AI as I (Flo) do not knowpygame so well
        for i in range(rotations):
            rotated_image = pygame.transform.rotozoom(
                base_image,
                360.0 - 90.0 - (i * min_angle_deg),
                1.0,
            )
            rot_img.append(rotated_image)
            rot_masks.append(pygame.mask.from_surface(rotated_image))

        return rot_img, rot_masks

    def _init_game_metrics(self) -> None:
        """Sets up initial positions, timers, and score counters."""
        self.x_middle = (self.screen_width - self.field_width) // 2
        self.y_middle = (self.screen_height - self.field_height) // 2

        self.start_positions = [
            (int(self.screen_width * x), int(self.screen_height * y))
            for y in [0.25, 0.75]
            for x in [0.25, 0.75]
        ]

        self.ball_start_position = (self.mid_x, self.mid_y)
        self.start_angles_cars = [0.0, math.pi] * 2
        self.timer = (0, 0)
        self.score = {'left': 0, 'right': 0}

    def _init_entities(self) -> None:
        """Initializes physics objects and sprite groups."""
        self.walls = lg.create_screen_walls(self.screen_width, self.screen_height)
        self.boosts = lg.create_initial_boosts(self.boost_image)
        self.goals = lg.create_goals(self.screen_width, self.screen_height)
        self.ball = lg.BallSprite(x=self.mid_x, y=self.mid_y, image=self.ball_image)

        self.car_group: pygame.sprite.Group[lg.CarSprite] = pygame.sprite.Group()
        for img, pos, heading in zip(
            self.car_images, self.start_positions, self.start_angles_cars, strict=True
        ):
            car = lg.CarSprite(pos[0], pos[1], img)
            car.heading = heading
            car.update_from_pos()
            self.car_group.add(car)

    @staticmethod
    def _ensure_pillow_compatibility() -> None:
        """Fixes compatibility between MoviePy and newer Pillow versions."""
        # LLM generated
        if not hasattr(Image, 'ANTIALIAS'):
            Image.ANTIALIAS = Image.Resampling.LANCZOS  # type: ignore[attr-defined]

    def _load_menu_video(self, assets: Traversable) -> None:
        """Loads the background video file and initializes its duration and scaling.

        Args:
            assets: The resource path containing the video assets.
        """
        # LLM generated
        self._ensure_pillow_compatibility()

        video_resource = assets / 'backgrounds' / 'menu.mov'
        if not video_resource.is_file():
            self.menu_video = None
            self.video_duration = 0
            return
        try:
            with importlib.resources.as_file(video_resource) as local_path:
                clip = (
                    VideoFileClip(str(local_path))
                    .without_audio()
                    .resize((self.screen_width, self.screen_height))
                )

                self.menu_video = clip
                self.video_duration = getattr(clip, 'duration', 0)

        except (OSError, AttributeError, RuntimeError) as err:
            print(f'Could not load menu video ({err}).')

    def create_image(self, image: pygame.Surface, size: float) -> pygame.Surface:
        """Scales a surface proportionally based on a fraction of the screen width."""
        window_width = self.screen_width

        image_width = int(window_width * size)
        image_height = int(image.get_height() * (image_width / image.get_width()))

        return pygame.transform.scale(image, (image_width, image_height))

    def draw_game(self, my_player_id: str | None = None) -> None:
        """Coordinates the layered rendering of the game field, UI, and sprites.

        Args:
            my_player_id: Optional ID to highlight the local player's car.
        """
        self.screen.fill('gray')
        self.screen.blit(self.field_image, (0, self.y_middle))

        self._draw_score()
        self._draw_player_indicator(my_player_id)

        self._draw_boost_display()
        self._draw_player_boost(my_player_id)

        self.screen.blit(self.ball_image, self.ball.rect)
        self.car_group.draw(self.screen)
        self._draw_player_boost(my_player_id)

        for b in self.boosts:
            if b.active:
                self.screen.blit(self.boost_image, b.rect)

    def _draw_score(self) -> None:
        """Renders the game HUD including scores and the countdown timer.

        Calculates the remaining match time, applies conditional formatting
        for the alarm phase, and draws the scores and timer onto the HUD template.
        """
        server_minutes, server_seconds = self.timer
        minutes, seconds = self._invert_count_down(server_minutes, server_seconds)

        timer_text = f'{minutes:02d}:{seconds:02d}'
        blue_score_text = str(self.score['left'])
        orange_score_text = str(self.score['right'])

        current_font, time_color = self._highlight_count_down(minutes, seconds)
        antialias = True

        blue_surf = self.score_font.render(blue_score_text, antialias, (25, 220, 255))
        orange_surf = self.score_font.render(orange_score_text, antialias, (255, 161, 0))
        time_surf = current_font.render(timer_text, antialias, time_color)

        center_x = self.screen_width // 2
        template_x = self.mid_x - self.score_template.get_width() // 2

        time_x = center_x - time_surf.get_width() // 2
        blue_x = center_x - 110 - blue_surf.get_width() // 2
        orange_x = center_x + 110 - orange_surf.get_width() // 2

        time_y = 10 - (time_surf.get_height() - self.score_font.get_height()) // 2

        self.screen.blit(self.score_template, (template_x, 0))
        self.screen.blit(blue_surf, (blue_x, 10))
        self.screen.blit(orange_surf, (orange_x, 10))
        self.screen.blit(time_surf, (time_x, time_y))

    def _invert_count_down(self, server_minutes: int, server_seconds: int) -> tuple[int, int]:
        """Calculates remaining time from elapsed server time (5 min total)."""
        # implemented LLM's idea how to invert displayed time
        elapsed_seconds = server_minutes * 60 + server_seconds
        total_duration = 5 * 60
        remaining_total = max(0, total_duration - elapsed_seconds)

        return remaining_total // 60, remaining_total % 60

    def _highlight_count_down(
        self, minutes: int, seconds: int
    ) -> tuple[pygame.font.Font, tuple[int, int, int]]:
        """Returns the font and color based on the current countdown phase."""
        is_red_phase = ((minutes == 1 and seconds == 0) or (minutes == 0 and seconds < 31)) and (
            seconds % 2 == 0
        )

        if is_red_phase:
            return self.alarm_font, (255, 0, 0)

        return self.score_font, (255, 255, 255)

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
        """Renders the boost icon for the local player."""
        if my_player_id is None or not my_player_id.startswith('p'):
            return
        idx = int(my_player_id[1]) - 1
        cars = list(self.car_group.sprites())
        if not 0 <= idx < len(cars):
            return
        car = cars[idx]
        if car.boost_amount:
            display_rect = self.boost_display.get_rect(center=(600, 760))

            icon_rect = self.boost_image.get_rect(
                midright=(display_rect.right - 5, display_rect.centery)
            )

            self.screen.blit(self.boost_image, icon_rect)

    def _draw_boost_display(self) -> None:
        """Renders the static boost HUD background and text label."""
        display_rect = self.boost_display.get_rect(center=(600, 760))
        self.screen.blit(self.boost_display, display_rect)

        antialias = True

        text_surf = self.score_font.render('boost', antialias, (255, 255, 255))
        text_rect = text_surf.get_rect(midleft=(display_rect.left + 15, display_rect.centery))
        self.screen.blit(text_surf, text_rect)

    def draw_rectangles(self) -> None:
        """Draws debug bounding boxes for all game entities and static obstacles.

        Visualizes the hitboxes of the ball, cars, walls, and goals to verify
        collision logic and positioning.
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
        """Assigns car textures based on the current team assignments.

        Args:
            player_teams: Dictionary mapping player IDs to 'left' or 'right' teams.
        """
        cars = list(self.car_group.sprites())
        for i, car in enumerate(cars):
            player_id = f'p{i + 1}'
            team = player_teams.get(player_id)

            # Swap to pre-generated rotation set for the team color
            if team == 'left':
                car.rot_img, car.rot_masks = self.blue_car_rotations
            else:
                car.rot_img, car.rot_masks = self.orange_car_rotations

            # Update current image and mask based on heading
            image_index = int(car.heading / car.min_angle) % len(car.rot_img)
            car.image = car.rot_img[image_index]
            car.mask = car.rot_masks[image_index]

    def init_window(self) -> None:
        """Initializes the Pygame window and renders the static base layer.

        Sets the display mode and draws the initial background and wall layout
        for system verification.
        """
        self.screen = pygame.display.set_mode((self.screen_width, self.screen_height))
        self.screen.fill('gray')
        self.walls.draw(self.screen)
        for wall in self.walls:
            pygame.draw.rect(self.screen, (255, 0, 0), wall.rect, 2)
