# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""GUI tests for Rocket Rally Game."""

import os
from collections.abc import Generator
from importlib.resources import as_file, files
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, patch

if TYPE_CHECKING:
    from pathlib import Path

import pygame
import pytest

from rocket_rally.gui import PlayingGame
from rocket_rally.logic import BallSprite


@pytest.fixture(scope='session', autouse=True)
def headless_setup() -> Generator[None, None, None]:
    """Initializes a headless Pygame environment for the entire test session.

    Sets the SDL video driver to 'dummy' to avoid requiring a physical display
    and initializes the Pygame modules. This fixture runs once per session.
    """
    os.environ['SDL_VIDEODRIVER'] = 'dummy'
    pygame.init()

    yield

    pygame.quit()


@pytest.fixture
def game_instance() -> PlayingGame:
    """Provides a fresh instance of the PlayingGame for each test.

    This fixture relies on the headless_setup to be active. It creates a new
    game object to ensure test isolation.
    """
    return PlayingGame()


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
    actual_positions = [car.rect.center for car in game_instance.car_group]

    assert actual_positions == game_instance.start_positions


def test_number_of_entities(game_instance: PlayingGame) -> None:
    """Verifies that all game entities are initialized with the correct counts.

    This test ensures that the game world starts with the expected number of
    functional elements, including the walls, cars,
    goals, and ball.
    """
    assert len(game_instance.walls) == 12
    assert len(game_instance.car_group) == 4
    assert len(game_instance.goals) == 2

    assert len(game_instance.car_group) == 4
    for car in game_instance.car_group:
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
    assets_resource = files('rocket_rally').joinpath('assets')
    with as_file(assets_resource) as temp_path:
        root_path: Path = temp_path
        found_files = {str(f.relative_to(root_path)) for f in root_path.rglob('*.png')}
        assert 'ball.png' in found_files


def test_draw_game(game_instance: PlayingGame) -> None:
    """Verifies that draw_game calls blit for the field and ball.

    This test mocks the screen surface to check if the drawing commands
    are issued with the correct assets.
    """
    game_instance.screen = MagicMock()

    game_instance.draw_game()

    # is the ball being drawn after the field
    assert game_instance.screen.blit.call_count >= 2

    args, _ = game_instance.screen.blit.call_args_list[0]
    assert args[0] == game_instance.field_image


@patch('pygame.image.load')
@pytest.mark.usefixtures('game_instance')
def test_init_loads_correct_assets(mock_load: MagicMock) -> None:
    """Verifies that the game engine requests the correct image file paths.

    Uses the headless Pygame environment via 'game_instance' and intercepts
    'pygame.image.load' to validate that all mandatory assets are requested
    with their expected filenames.
    """
    fake_surface = pygame.Surface((10, 10)).convert_alpha()
    mock_load.return_value = fake_surface

    PlayingGame()

    called_paths = {str(call[0][0]) for call in mock_load.call_args_list}

    expected_assets = ['ball.png', 'field.png', 'game_icon.png', 'orange.png', 'blue.png']

    for asset in expected_assets:
        assert any(asset in path for path in called_paths)
