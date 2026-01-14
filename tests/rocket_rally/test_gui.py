# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""GUI tests for Rocket Rally Game."""

import os
from collections.abc import Generator

import pygame
import pytest

from rocket_rally.gui import PlayingGame
from rocket_rally.logic import BallSprite


@pytest.fixture
def game_instance() -> Generator[PlayingGame, None, None]:
    """Provides a headless instance of the PlayingGame for testing.

    Initializes pygame with a dummy video driver to prevent windows from
    opening during automated tests. After the test completes, it
    automatically shuts down pygame to free resources.
    """
    os.environ['SDL_VIDEODRIVER'] = 'dummy'
    pygame.init()

    game = PlayingGame()

    yield game

    pygame.quit()


def test_create_image_scaling(game_instance: PlayingGame) -> None:
    """Verifies that the image scaling calculation is correct.

    Checks if the method correctly scales a surface based on the screen width
    and the provided size factor.

    Example:
        With a screen_width of 1200 and a size of 0.1, the expected
        resulting width is 120 pixels.
    """
    image_width = 100
    image_height = 100
    test_surface = pygame.Surface((image_width, image_height))

    scaling = 0.1
    scaled_image = game_instance.create_image(test_surface, scaling)

    expected_width = int(game_instance.screen_width * scaling)

    expected_height = expected_width

    assert scaled_image.get_width() == expected_width
    assert scaled_image.get_height() == expected_height


def test_initial_car_positions(game_instance: PlayingGame) -> None:
    """Verifies that all cars are spawned at their defined start positions.

    Compares the full list of actual car rectangle centers against the
    expected start_positions defined in the game instance.
    """
    actual_positions = [car.rect.center for car in game_instance.cars]

    assert actual_positions == game_instance.start_positions


def test_number_of_entities(game_instance: PlayingGame) -> None:
    """Verifies that all game entities are initialized with the correct counts.

    This test ensures that the game world starts with the expected number of
    functional elements, including the walls, cars,
    goals, and ball.
    """
    assert len(game_instance.walls) == 12
    assert len(game_instance.cars) == 4
    assert len(game_instance.goals) == 2

    assert len(game_instance.car_group) == 4
    for car in game_instance.cars:
        assert car in game_instance.car_group

    assert isinstance(game_instance.ball, BallSprite)


def test_image_type(game_instance: PlayingGame) -> None:
    """Verifies that all required game assets are loaded as pygame Surfaces.

    This test ensures that the image files were found, read, and converted
    successfully into pygame surfaces during initialization.
    """
    assert isinstance(game_instance.ball_image, pygame.Surface)
    assert isinstance(game_instance.field_image, pygame.Surface)

    assert isinstance(game_instance.car_images, list)
    assert len(game_instance.car_images) == 4

    for img in game_instance.car_images:
        assert isinstance(img, pygame.Surface)
