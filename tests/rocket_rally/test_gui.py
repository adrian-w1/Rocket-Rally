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
    """Initializes a headless Pygame environment for automated testing.

    Configures SDL environment variables to use dummy drivers, allowing
    GUI logic to be tested in CI/CD environments without a physical display.
    """
    # LLM generated
    os.environ['SDL_VIDEODRIVER'] = 'dummy'
    os.environ['SDL_AUDIODRIVER'] = 'dummy'

    pygame.init()

    pygame.display.set_mode((1, 1))

    yield
    pygame.quit()


@pytest.fixture
def game_instance() -> PlayingGame:
    """Provides a PlayingGame instance with mocked video and display."""
    # LLM generated
    with (
        patch('rocket_rally.gui.PlayingGame._load_menu_video'),
        patch('pygame.display.set_mode', return_value=pygame.Surface((1200, 800))),
    ):
        return PlayingGame()


# This time came up by myself with this fixture
@pytest.fixture
def hud_mocks(game_instance: PlayingGame) -> PlayingGame:
    """Pre-configures game instance with Mocks for HUD testing."""
    game_instance.alarm_font = MagicMock()
    game_instance.score_template = MagicMock(spec=pygame.Surface)
    game_instance.score_template.get_width.return_value = 100

    game_instance.boost_display = MagicMock(spec=pygame.Surface)
    game_instance.boost_display.get_rect.return_value = pygame.Rect(500, 700, 200, 100)

    game_instance.boost_image = MagicMock(spec=pygame.Surface)
    game_instance.boost_image.get_rect.return_value = pygame.Rect(0, 0, 20, 20)

    return game_instance


# LLM's suggestion when I asked to make a fixture for test_video_loading_handles_missing_file
@pytest.fixture
def mock_game_environment() -> Generator[tuple[pygame.Surface, MagicMock], None, None]:
    """Context manager fixture to mock all external Pygame and IO dependencies."""
    dummy_surface = pygame.Surface((1, 1))
    with (
        patch('pygame.display.set_mode', return_value=dummy_surface),
        patch('pygame.image.load', return_value=dummy_surface),
        patch('pygame.font.Font'),
        patch('rocket_rally.gui.VideoFileClip') as mock_video,
    ):
        yield dummy_surface, mock_video


@patch('rocket_rally.gui.PlayingGame._load_menu_video')
def test_gui_default_dimensions_and_video_bypass(mock_load: MagicMock) -> None:
    """Ensures screen dimensions are correct even if video loading is skipped."""
    mock_load.return_value = None

    game = PlayingGame()

    assert game.screen_width == 1200
    assert game.screen_height == 800

    assert game.mid_x == 600
    assert game.mid_y == 400


# LLM's suggestion to avoid hardcoding every file name
def test_assets_folder_structure() -> None:
    """Verifies that the assets folder contains the expected subdirectories and files."""
    assets_path = files('rocket_rally') / 'assets'

    for folder in ['backgrounds', 'cars']:
        assert (assets_path / folder).is_dir()

    with as_file(assets_path) as local_assets_path:
        all_files = list(Path(local_assets_path).rglob('*'))

    extensions = {f.suffix for f in all_files}

    assert '.png' in extensions
    assert '.ttf' in extensions
    assert len(all_files) >= 18


@patch('pygame.image.load')
def test_init_loads_correct_assets(mock_load: MagicMock) -> None:
    """Verifies that PlayingGame requests all mandatory image files during init."""
    fake_surface = pygame.Surface((10, 10)).convert_alpha()
    mock_load.return_value = fake_surface

    PlayingGame()
    # LLM often suggested using call_args_list. This time it was copypasted.
    # LLM suggested exchanging every call[0][0] to call.args[0] for better readability
    called_paths = {str(call.args[0]) for call in mock_load.call_args_list}

    expected_assets = [
        'ball.png',
        'field.png',
        'boost.png',
        'blue.png',
        'orange.png',
        'score_template.png',
        'loading_screen.png',
    ]

    # PlayingGame and pygame.image.load conversion works
    for asset in expected_assets:
        assert any(asset in path for path in called_paths)


def test_image_type(game_instance: PlayingGame) -> None:
    """Verifies that all required game assets are loaded as pygame Surfaces."""
    surfaces = {
        'field': game_instance.field_image,
        'ball': game_instance.ball_image,
        'lobby_bg': game_instance.lobby_bg,
        'boost': game_instance.boost_image,
        'score_template': game_instance.score_template,
    }
    for name, instance in surfaces.items():  # LLM told me to use .items()
        assert isinstance(instance, pygame.Surface), f"{name} isn't a pygame surface."

    assert isinstance(game_instance.car_images, list)
    assert len(game_instance.car_images) == 4

    for img in game_instance.car_images:
        assert isinstance(img, pygame.Surface)


# LLM's suggestion to improve old test
def test_video_loading_handles_missing_file(
    mock_game_environment: tuple[pygame.Surface, MagicMock],
) -> None:
    """Verifies that the game remains stable if the video file is missing."""
    _, _ = mock_game_environment

    with patch('pathlib.Path.is_file', return_value=False):
        game = PlayingGame()

    assert game.menu_video is None
    assert game.video_duration == 0


# the previous test was a good but fragile happy path test from an LLM that helped me to integrate
# the video into the menu but I didnt really understand it. This a cleaner but still LLM generated
# test that is now much more intuitive.
def test_init_video_integration(
    mock_game_environment: tuple[pygame.Surface, MagicMock],
) -> None:
    """Tests the full video loading path using the environment fixture."""
    _, mock_video_class = mock_game_environment

    mock_clip = MagicMock()
    mock_clip.duration = 42.5
    mock_clip.without_audio.return_value = mock_clip
    mock_clip.resize.return_value = mock_clip
    mock_video_class.return_value = mock_clip

    with (
        patch('rocket_rally.gui.importlib.resources.files') as mock_files,
        patch('rocket_rally.gui.importlib.resources.as_file') as mock_as_file,
        patch('pathlib.Path.is_file', return_value=True),
    ):
        mock_path = MagicMock()
        mock_files.return_value.__truediv__.return_value.__truediv__.return_value = mock_path
        mock_as_file.return_value.__enter__.return_value = Path('fake_path.mov')

        game = PlayingGame()

        assert game.video_duration == 42.5
        assert game.menu_video == mock_clip
        mock_clip.resize.assert_called_once()


def test_create_image_scaling(game_instance: PlayingGame) -> None:
    """Verifies full menu video pipeline from path resolution to object assignment."""
    test_surface = pygame.Surface((200, 100))

    scaling = 0.5
    scaled_image = game_instance.create_image(test_surface, scaling)

    expected_width = int(game_instance.screen_width * scaling)

    expected_height = int(expected_width * (100 / 200))

    assert scaled_image.get_width() == expected_width
    assert scaled_image.get_height() == expected_height


def test_initial_car_positions(game_instance: PlayingGame) -> None:
    """Verifies that all cars are spawned at their defined start positions."""
    actual_positions = [car.rect.center for car in game_instance.car_group]

    assert actual_positions == game_instance.start_positions


def test_car_heading(game_instance: PlayingGame) -> None:
    """Verifies that all cars are initialized with the correct rotation angles."""
    cars = game_instance.car_group.sprites()

    actual_headings = [car.heading for car in cars]
    assert actual_headings == game_instance.start_angles_cars


def test_number_of_entities(game_instance: PlayingGame) -> None:
    """Verifies that all game entities are initialized with the correct counts."""
    expected_outer_walls = 2
    expected_side_walls = 4
    expected_goal_back_walls = 2
    expected_corner_blocks = 4

    expected_total_walls = (
        expected_outer_walls
        + expected_side_walls
        + expected_goal_back_walls
        + expected_corner_blocks
    )

    expected_goals_count = 2
    players_per_team = 2
    teams_count = 2
    expected_total_cars = players_per_team * teams_count
    expected_boosts = 4

    assert len(game_instance.walls) == expected_total_walls
    assert len(game_instance.goals) == expected_goals_count
    assert isinstance(game_instance.ball, BallSprite)

    cars = game_instance.car_group.sprites()
    assert len(cars) == expected_total_cars

    assert len(game_instance.boosts) == expected_boosts

    unique_positions = {car.rect.center for car in cars}
    assert len(unique_positions) == expected_total_cars


def test_update_car_colors_logic(game_instance: PlayingGame) -> None:
    """Verifies team-based assignment of pre-rotated car textures and collision masks."""
    game = game_instance

    car1 = MagicMock()
    car2 = MagicMock()

    game.car_group = MagicMock()
    game.car_group.sprites.return_value = [car1, car2]

    b_img = MagicMock(spec=pygame.Surface)
    b_msk = MagicMock(spec=pygame.mask.Mask)
    o_img = MagicMock(spec=pygame.Surface)
    o_msk = MagicMock(spec=pygame.mask.Mask)

    game.blue_car_rotations = ([b_img], [b_msk])
    game.orange_car_rotations = ([o_img], [o_msk])

    game.update_car_colors({'p1': 'left', 'p2': 'right'})

    assert car1.rot_img == [b_img]
    assert car1.rot_masks == [b_msk]
    car1.choose_correct_image.assert_called_once()

    assert car2.rot_img == [o_img]
    assert car2.rot_masks == [o_msk]
    car2.choose_correct_image.assert_called_once()


def test_draw_order_field_before_ball(game_instance: PlayingGame) -> None:
    """Verifies that draw_game calls blit for the field and ball."""
    game_instance.screen = MagicMock()
    game_instance.draw_game()

    # this time own idea to use call_args_list
    blit_objects = [call.args[0] for call in game_instance.screen.blit.call_args_list]

    assert game_instance.field_image in blit_objects
    assert game_instance.ball.image in blit_objects

    field_idx = blit_objects.index(game_instance.field_image)
    ball_idx = blit_objects.index(game_instance.ball.image)

    assert field_idx < ball_idx


def test_draw_game_hud_logic(hud_mocks: PlayingGame) -> None:
    """Verifies HUD rendering including timer inversion and score formatting."""
    game = hud_mocks
    game.screen = MagicMock()
    game.timer = (1, 30)
    game.score = {'left': 2, 'right': 1}
    game.score_font = MagicMock()

    game.ball = MagicMock(rect=pygame.Rect(0, 0, 10, 10))
    mock_car = MagicMock(boost_amount=10)
    game.car_group = MagicMock()
    game.car_group.sprites.return_value = [mock_car]

    with (
        patch.object(game, '_draw_player_indicator'),
        patch.object(game, '_draw_boost_display'),
    ):
        game.draw_game(my_player_id='p1')

    antialias = True

    # LLM suggestion to use cast was 'ugly', found solution
    game.score_font.render.assert_any_call('03:30', antialias, (255, 255, 255))
    game.score_font.render.assert_any_call('2', antialias, (25, 220, 255))

    blit_objects = [call.args[0] for call in game.screen.blit.call_args_list]
    assert game.boost_image in blit_objects
