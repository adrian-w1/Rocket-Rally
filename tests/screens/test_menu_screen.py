# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Unit tests for MenuScreen."""

from unittest.mock import MagicMock, patch

import pygame
import pytest

from rocket_rally.client_state import ClientState
from screens.menu_screen import MenuScreen


@pytest.fixture
def mock_game_logic() -> MagicMock:
    """Create a mock GameLogic instance."""
    game_logic = MagicMock()
    game_logic.state = ClientState.MENU
    game_logic.client = MagicMock()
    return game_logic


@pytest.fixture
def menu_screen(mock_game_logic: MagicMock) -> MenuScreen:
    """Create a MenuScreen instance with mocked game logic."""
    pygame.init()
    mock_playing_game = MagicMock()
    mock_playing_game.font = None

    mock_playing_game.x_middle = 600
    mock_playing_game.y_middle = 400
    mock_playing_game.screen_width = 1200

    fake_surface = pygame.Surface((10, 10))
    mock_playing_game.loading_bg = fake_surface
    mock_playing_game.lobby_bg = fake_surface
    return MenuScreen(mock_game_logic, mock_playing_game)


def test_menu_screen_initialization(menu_screen: MenuScreen, mock_game_logic: MagicMock) -> None:
    """Test MenuScreen initializes correctly."""
    assert menu_screen.game_logic == mock_game_logic
    assert menu_screen.join_button is not None
    assert menu_screen.settings_button is not None
    assert menu_screen.quit_button is not None


def test_join_button_click(menu_screen: MenuScreen, mock_game_logic: MagicMock) -> None:
    """Test clicking Join button transitions to CONNECTING state."""
    # Click join button (center of button)
    click_pos = menu_screen.join_button.center
    menu_screen.handle_click(click_pos)

    # Verify state changed to CONNECTING
    assert mock_game_logic.state == ClientState.CONNECTING
    # Verify client.signal_connect was called
    mock_game_logic.client.signal_connect.assert_called_once()


def test_settings_button_click(menu_screen: MenuScreen) -> None:
    """Test clicking Settings button."""
    # Click settings button (center of button)
    click_pos = menu_screen.settings_button.center

    with patch('builtins.print') as mock_print:
        menu_screen.handle_click(click_pos)
        # Settings currently just prints a message
        mock_print.assert_called_once_with('Settings button clicked')


def test_quit_button_click(menu_screen: MenuScreen, mock_game_logic: MagicMock) -> None:
    """Test clicking Quit button sets stop event."""
    # Click quit button (center of button)
    click_pos = menu_screen.quit_button.center
    menu_screen.handle_click(click_pos)

    # Verify stop event was set
    mock_game_logic.client.stop_event.set.assert_called_once()


def test_click_outside_buttons(menu_screen: MenuScreen, mock_game_logic: MagicMock) -> None:
    """Test clicking outside buttons does nothing."""
    # Click at position that's not on any button
    menu_screen.handle_click((0, 0))

    # Verify state didn't change
    assert mock_game_logic.state == ClientState.MENU
    # Verify no client methods were called
    mock_game_logic.client.signal_connect.assert_not_called()
    mock_game_logic.client.stop_event.set.assert_not_called()


def test_draw_menu_screen(menu_screen: MenuScreen) -> None:
    """Test drawing menu screen doesn't raise errors."""
    screen = pygame.Surface((800, 600))

    # Should not raise any exceptions
    menu_screen.draw(screen)


def test_draw_video_fallback(menu_screen: MenuScreen) -> None:
    """Verify that the fallback background is drawn when video is missing or fails."""
    screen = pygame.Surface((1200, 800))

    menu_screen.playing_game.menu_video = None

    menu_screen.draw(screen)

    mock_video = MagicMock()

    # this line is from an LLM, rest self coded
    mock_video.get_frame.side_effect = RuntimeError('Video broken')
    menu_screen.playing_game.menu_video = mock_video
    menu_screen.playing_game.video_duration = 10.0

    menu_screen.draw(screen)

    assert mock_video.get_frame.called
