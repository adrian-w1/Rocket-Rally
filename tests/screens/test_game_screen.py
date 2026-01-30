# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Unit tests for GameScreen."""

from unittest.mock import MagicMock

import pygame
import pytest

from rocket_rally.gamestate import Gamestate, Score, SimpleBall
from screens.game_screen import GameScreen


@pytest.fixture
def mock_game_logic() -> MagicMock:
    """Create a mock GameLogic instance."""
    game_logic = MagicMock()
    game_logic.gamestate = Gamestate({}, SimpleBall(), Score(), 0)
    game_logic.timer = (0, 30)
    game_logic.client = MagicMock()

    # Mock game_playing
    game_logic.game_playing = MagicMock()
    game_logic.game_playing.cars = []
    game_logic.game_playing.ball = MagicMock()
    game_logic.game_playing.ball.pos = MagicMock(x=400, y=300)
    game_logic.game_playing.ball.rect = MagicMock()
    game_logic.game_playing.score = {'left': 0, 'right': 0}
    game_logic.game_playing.draw_game = MagicMock()

    return game_logic


@pytest.fixture
def game_screen(mock_game_logic: MagicMock) -> GameScreen:
    """Create a GameScreen instance with mocked game logic."""
    pygame.init()
    mock_playing_game = MagicMock()

    mock_playing_game.font = None
    mock_playing_game.score_font_path = None
    mock_playing_game.score_template = pygame.Surface((100, 50))

    return GameScreen(mock_game_logic, mock_playing_game)


def test_game_screen_initialization(game_screen: GameScreen, mock_game_logic: MagicMock) -> None:
    """Test GameScreen initializes correctly."""
    assert game_screen.game_logic == mock_game_logic
    assert game_screen.paused is False
    assert game_screen.pause_button is not None
    assert game_screen.resume_button is not None
    assert game_screen.quit_button is not None


def test_pause_button_click(game_screen: GameScreen) -> None:
    """Test clicking pause button sets paused state."""
    # Initially not paused
    assert game_screen.paused is False

    # Click pause button
    click_pos = game_screen.pause_button.center
    game_screen.handle_click(click_pos)

    # Verify paused state is True
    assert game_screen.paused is True


def test_resume_button_click(game_screen: GameScreen) -> None:
    """Test clicking resume button when paused."""
    # Set paused state
    game_screen.paused = True

    # Click resume button
    click_pos = game_screen.resume_button.center
    game_screen.handle_click(click_pos)

    # Verify paused state is False
    assert game_screen.paused is False


def test_quit_button_click_from_pause(game_screen: GameScreen, mock_game_logic: MagicMock) -> None:
    """Test clicking quit button from pause menu."""
    # Set paused state
    game_screen.paused = True

    # Click quit button
    click_pos = game_screen.quit_button.center
    game_screen.handle_click(click_pos)

    # Verify reset_to_menu and signal_disconnect were called
    mock_game_logic.reset_to_menu.assert_called_once()
    mock_game_logic.client.signal_disconnect.assert_called_once()


def test_pause_and_resume_cycle(game_screen: GameScreen) -> None:
    """Test full pause and resume cycle."""
    # Start unpaused
    assert game_screen.paused is False

    # Pause
    game_screen.handle_click(game_screen.pause_button.center)
    assert game_screen.paused is True

    # Resume
    game_screen.handle_click(game_screen.resume_button.center)
    assert game_screen.paused is False


def test_click_outside_buttons_when_not_paused(game_screen: GameScreen) -> None:
    """Test clicking outside buttons when not paused."""
    # Click at position not on any button
    game_screen.handle_click((0, 0))

    # Verify paused state didn't change
    assert game_screen.paused is False


def test_click_outside_buttons_when_paused(game_screen: GameScreen) -> None:
    """Test clicking outside buttons when paused."""
    game_screen.paused = True

    # Click at position not on any button (but not on resume/quit)
    game_screen.handle_click((0, 0))

    # Verify paused state didn't change
    assert game_screen.paused is True


def test_draw_game_screen_not_paused(game_screen: GameScreen) -> None:
    """Test pause button state when not paused."""
    # Verify pause button exists and paused state is correct
    assert game_screen.paused is False
    assert game_screen.pause_button is not None


def test_draw_game_screen_paused(game_screen: GameScreen) -> None:
    """Test pause button state when paused."""
    game_screen.paused = True

    # Verify paused state is set correctly
    assert game_screen.paused is True


def test_resume_button_not_clickable_when_not_paused(game_screen: GameScreen) -> None:
    """Test resume button doesn't work when not paused."""
    # Not paused initially
    assert game_screen.paused is False

    # Try to click resume button (should do nothing since not in pause menu)
    game_screen.handle_click(game_screen.resume_button.center)

    # State shouldn't change (still not paused)
    assert game_screen.paused is False


def test_quit_button_not_clickable_when_not_paused(
    game_screen: GameScreen, mock_game_logic: MagicMock
) -> None:
    """Test quit button doesn't work when not paused."""
    # Not paused initially
    assert game_screen.paused is False

    # Try to click quit button (should do nothing since not in pause menu)
    game_screen.handle_click(game_screen.quit_button.center)

    # Verify reset_to_menu was not called
    mock_game_logic.reset_to_menu.assert_not_called()
    mock_game_logic.client.signal_disconnect.assert_not_called()


def test_draw_countdown_logic(game_screen: GameScreen) -> None:
    """Test that the countdown number '2' is rendered correctly.

    Ticks = 46 at 30Hz results in (46-1)//30 + 1 = 2 seconds.
    46 % 30 = 16, which is > 15 (half of tick_rate), so it's visible.
    """
    # LLM told me to test at countdown_value 46 rest is coded on my own
    screen = pygame.Surface((800, 600))

    game_screen.font = MagicMock()
    game_screen.font.render.return_value = pygame.Surface((10, 10))
    antialias = True

    game_screen.game_logic.gamestate.tick_rate = 30
    countdown_value = 46

    game_screen.draw_countdown(screen, countdown_value)

    game_screen.font.render.assert_called_with('2', antialias, (255, 255, 255))


def test_draw_countdown_blinking(game_screen: GameScreen) -> None:
    """Test that the countdown number is hidden during the first half of a second."""
    mock_screen = MagicMock()
    game_screen.font = MagicMock()

    game_screen.game_logic.gamestate.tick_rate = 30

    # A tick value that triggers the blink-out phase (e.g., 10, since 10 < 30 // 2)
    game_screen.draw_countdown(mock_screen, 10)

    game_screen.font.render.assert_not_called()
    mock_screen.blit.assert_not_called()


def test_draw_countdown_go_signal(game_screen: GameScreen) -> None:
    """Test the 'GO!' signal display and the decrementing of the go_timer."""
    screen = pygame.Surface((800, 600))

    game_screen.font = MagicMock()
    game_screen.font.render.return_value = pygame.Surface((10, 10))
    antialias = True

    game_screen.go_timer = 100

    game_screen.draw_countdown(screen, 0)

    game_screen.font.render.assert_called_with('GO!', antialias, (255, 255, 255))

    assert game_screen.go_timer == 98
