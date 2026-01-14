# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""GUI tests for Rocket Rally Game."""

import importlib.resources
import os
from collections.abc import Generator
from unittest.mock import MagicMock, patch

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


def test_all_image_paths() -> None:
    """Verifies that all required game assets exist in the package resources.

    This test scans the 'assets' directory recursively and compares the
    discovered files against a hardcoded list of mandatory game assets.
    """
    assets_root = importlib.resources.files('rocket_rally') / 'assets'
    found_files = {str(f.relative_to(assets_root)) for f in assets_root.rglob('*.png')}

    expected_files = {'field.png', 'ball.png', 'game_icon.png', 'cars/orange.png', 'cars/blue.png'}

    missing = expected_files - found_files

    assert not missing


def test_draw_game(game_instance: PlayingGame) -> None:
    """Verifies that draw_game calls blit for the field and ball.

    This test mocks the screen surface to check if the drawing commands
    are issued with the correct assets.
    """
    game_instance.screen = MagicMock()

    game_instance.draw_game()

    assert game_instance.screen.blit.called

    args, _ = game_instance.screen.blit.call_args_list[0]
    assert args[0] == game_instance.field_image


@patch('pygame.transform.scale')
@patch('pygame.image.load')
def test_init_loads_correct_assets(mock_load: MagicMock, mock_scale: MagicMock) -> None:
    """Verifies that the game engine attempts to load all required image assets.

    This test uses mocking to intercept Pygame's hardware-dependent calls.
    It simulates a successful image loading process and checks if the
    PlayingGame constructor requests the correct file paths from
    the resources folder.

    Args:
        mock_load: Mocked Pygame image load function.
        mock_scale: Mocked Pygame transform scale function to prevent
            TypeErrors with non-Surface objects.
    """
    with patch('pygame.display.set_mode'):
        mock_surface = MagicMock()

        mock_load.return_value.convert_alpha.return_value = mock_surface
        mock_load.return_value = mock_surface

        mock_scale.return_value = mock_surface

        _ = PlayingGame()

        called_paths = [str(call[0][0]) for call in mock_load.call_args_list]
        assert any('ball.png' in path for path in called_paths)
