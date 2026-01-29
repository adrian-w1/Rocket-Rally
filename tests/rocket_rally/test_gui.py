# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""GUI tests for Rocket Rally Game."""

import os
from collections.abc import Generator
from importlib.resources import as_file, files
from pathlib import Path
from unittest.mock import MagicMock, patch

import pygame
import pytest

from rocket_rally.gui import PlayingGame
from rocket_rally.logic import BallSprite


@pytest.fixture(scope='session', autouse=True)
def headless_setup() -> Generator[None, None, None]:
    """Configures Pygame to run without a GUI (headless) for CI/CD environments.

    Sets environment variables to use dummy drivers for video and audio,
    initializing Pygame and a minimal display surface to allow testing
    of GUI-related logic on servers without a monitor.

    Yields:
        None: This fixture does not return a value but sets up the global state.
    """
    os.environ['SDL_VIDEODRIVER'] = 'dummy'
    os.environ['SDL_AUDIODRIVER'] = 'dummy'

    pygame.init()

    pygame.display.set_mode((1, 1))

    yield
    pygame.quit()


@pytest.fixture
def game_instance() -> PlayingGame:
    """Creates a game instance for testing without an actual video window.

    Mocks the menu video loading and the display setup to ensure the
    PlayingGame instance can be initialized and tested in a headless
    environment.

    Returns:
        PlayingGame: A pre-configured instance of the game with mocked GUI components.
    """
    with (
        patch('rocket_rally.gui.PlayingGame._load_menu_video'),
        patch('pygame.display.set_mode', return_value=pygame.Surface((1200, 800))),
    ):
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
        found_files = {str(f.relative_to(root_path)) for f in root_path.rglob('*')}
        mandatory_assets = [
            'ball.png',
            'boost.png',
            'boost_display.png',
            'score_template.png',
            'backgrounds/field.png',
            'backgrounds/blue_won.png',
            'backgrounds/orange_won.png',
            'backgrounds/tie.png',
            'backgrounds/loading_screen.png',
            'backgrounds/lobby.png',
            'backgrounds/menu.mov',
            'cars/blue.png',
            'cars/orange.png',
            'cars/blue_3d.png',
            'cars/orange_3d.png',
            'Anta-Regular.ttf',
            'Jersey25-Regular.ttf',
        ]

        for asset in mandatory_assets:
            assert asset in found_files, f'Missing mandatory asset: {asset}'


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

    # PlayingGame and pygame.image.load conversion works
    for asset in expected_assets:
        assert any(asset in path for path in called_paths)


@patch('rocket_rally.gui.PlayingGame._load_menu_video')
def test_fast_gui_init(mock_load: MagicMock) -> None:
    """Verifies that basic GUI parameters are set correctly when video loading is bypassed.

    Allows for fast testing of the GUI's basic state.

    Args:
        mock_load: Mock representing the internal video loading method.
    """
    mock_load.return_value = None

    game = PlayingGame()

    assert game.screen_width == 1200
    assert game.screen_height == 800


def test_init_triggers_video_loading_method() -> None:
    """Ensures that the video loading sequence is initiated during game startup.

    This test acts as a structural guard to guarantee that the '__init__' method
    of 'PlayingGame' contains the necessary call to start the menu video
    import process.
    """
    with patch('rocket_rally.gui.PlayingGame._load_menu_video') as mock_load:
        PlayingGame()

        assert mock_load.called
        assert mock_load.call_count == 1


@patch('pygame.mask.from_surface')
@patch('rocket_rally.gui.importlib.resources.as_file')
@patch('rocket_rally.gui.importlib.resources.files')
@patch('rocket_rally.gui.VideoFileClip')
def test_init_video_integration(
    mock_video_class: MagicMock,
    mock_files: MagicMock,
    mock_as_file: MagicMock,
    mock_mask_from_surface: MagicMock,
) -> None:
    """Tests the full integration of menu video loading during game initialization.

    This test verifies that the 'PlayingGame' class correctly resolves the video path
    using importlib, handles the context manager for the file resource, applies
    preprocessing (resize, audio removal), and finally assigns the correct
    duration to the game instance.

    Args:
        mock_video_class: Mock for moviepy's VideoFileClip class.
        mock_files: Mock for importlib.resources.files path resolution.
        mock_as_file: Mock for the importlib resource context manager.
        mock_mask_from_surface: Mock for pygame.mask.from_surface to handle mock surfaces.
    """
    mock_mask_from_surface.return_value = MagicMock(spec=pygame.mask.Mask)
    mock_path = MagicMock()
    mock_path.__truediv__.return_value = mock_path
    mock_path.name = 'fake_path.mov'

    mock_files.return_value.joinpath.return_value = mock_path

    mock_as_file.return_value.__enter__.return_value = Path('fake_path.mov')

    mock_clip = MagicMock()
    mock_clip.duration = 42.5

    mock_clip.without_audio.return_value = mock_clip
    mock_clip.resize.return_value = mock_clip
    mock_video_class.return_value = mock_clip

    with (
        patch('pygame.display.set_mode'),
        patch('pygame.image.load') as mock_load,
        patch('pygame.display.Info'),
        patch('pygame.font.Font'),
        patch('rocket_rally.gui.PlayingGame.create_image') as mock_create,
    ):
        fake_surface = pygame.Surface((10, 10))
        mock_load.return_value = fake_surface
        mock_create.return_value = fake_surface

        game = PlayingGame()

        assert game.video_duration == 42.5
        assert game.menu_video == mock_clip
        assert mock_video_class.called


def test_draw_game_logic_integration(game_instance: PlayingGame) -> None:
    """Verifies HUD rendering logic including timer inversion, scores, and boost."""
    game = game_instance
    mock_screen = MagicMock()
    game.screen = mock_screen
    game.timer = (1, 30)
    game.score = {'left': 2, 'right': 1}

    game.score_font = MagicMock()
    game.alarm_font = MagicMock()
    game.score_template = MagicMock()
    game.score_template.get_width.return_value = 100

    mock_car = MagicMock()
    mock_car.boost_amount = 10
    game.car_group = MagicMock()
    game.car_group.sprites.return_value = [mock_car]

    game.boost_display = MagicMock()
    game.boost_display.get_rect.return_value = pygame.Rect(500, 700, 200, 100)
    game.boost_image = MagicMock()
    game.boost_image.get_rect.return_value = pygame.Rect(0, 0, 20, 20)

    game.ball = MagicMock()
    game.ball.rect = pygame.Rect(0, 0, 10, 10)

    with (
        patch.object(game, '_draw_player_indicator'),
        patch.object(game, '_draw_boost_display'),
    ):
        game.draw_game(my_player_id='p1')

    expected_time_string = '03:30'
    antialias = True

    # time inversion works?
    game.score_font.render.assert_any_call(expected_time_string, antialias, (255, 255, 255))

    # number conversion to string and right color?
    game.score_font.render.assert_any_call('2', antialias, (25, 220, 255))
    game.score_font.render.assert_any_call('1', antialias, (255, 161, 0))

    assert game.screen.blit.called, 'Nothing was rendered on the screen.'

    # if boost_image is inside of call_args_list -> True
    boost_rendered = any(call[0][0] == game.boost_image for call in game.screen.blit.call_args_list)
    assert boost_rendered, 'Boost icon was not rendered.'


def test_update_car_colors_logic(game_instance: PlayingGame) -> None:
    """Verifies team-based car texture assignment."""
    game = game_instance

    mock_car_1 = MagicMock()
    mock_car_2 = MagicMock()
    game.car_group = MagicMock()
    game.car_group.sprites.return_value = [mock_car_1, mock_car_2]

    blue_image = MagicMock()
    orange_image = MagicMock()
    game.car_images = [blue_image, orange_image]

    with patch('pygame.mask.from_surface', return_value=MagicMock()):
        game.update_car_colors({'p1': 'left', 'p2': 'right'})

    assert mock_car_1.image == blue_image
    assert mock_car_2.image == orange_image
