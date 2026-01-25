# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Unit tests for EndgameScreen."""

from unittest.mock import MagicMock

import pygame
import pytest

from rocket_rally.client_state import ClientState
from rocket_rally.gamestate import Score
from screens.endgame_screen import EndgameScreen


@pytest.fixture
def mock_game_logic() -> MagicMock:
    """Create a mock GameLogic instance."""
    game_logic = MagicMock()
    game_logic.state = ClientState.GAME_OVER
    game_logic.client = MagicMock()
    game_logic.gamestate = MagicMock()
    game_logic.gamestate.score = Score(left=3, right=2)
    return game_logic


@pytest.fixture
def endgame_screen(mock_game_logic: MagicMock) -> EndgameScreen:
    """Create an EndgameScreen instance with mocked game logic."""
    pygame.init()
    mock_playing_game = MagicMock()

    mock_playing_game.font = None
    mock_playing_game.y_middle = 300

    fake_img = pygame.Surface((1200, 800))

    mock_playing_game.end_blue_won = fake_img
    mock_playing_game.end_orange_won = fake_img
    mock_playing_game.end_tie = fake_img

    return EndgameScreen(mock_game_logic, mock_playing_game)


def test_endgame_screen_initialization(
    endgame_screen: EndgameScreen, mock_game_logic: MagicMock
) -> None:
    """Test EndgameScreen initializes correctly."""
    assert endgame_screen.game_logic == mock_game_logic
    assert endgame_screen.menu_button is not None
    assert endgame_screen.quit_button is not None
    assert endgame_screen.font_title is not None
    assert endgame_screen.font_score is not None


def test_menu_button_click(endgame_screen: EndgameScreen, mock_game_logic: MagicMock) -> None:
    """Test clicking menu button calls reset_to_menu."""
    # Click menu button (center of button)
    click_pos = endgame_screen.menu_button.center
    endgame_screen.handle_click(click_pos)

    # Verify reset_to_menu was called
    mock_game_logic.reset_to_menu.assert_called_once()


def test_quit_button_click(endgame_screen: EndgameScreen, mock_game_logic: MagicMock) -> None:
    """Test clicking quit button sets stop event."""
    # Click quit button (center of button)
    click_pos = endgame_screen.quit_button.center
    endgame_screen.handle_click(click_pos)

    # Verify stop event was set
    assert mock_game_logic.client.stop_event.set.called


def test_draw_endgame_screen(endgame_screen: EndgameScreen) -> None:
    """Test drawing the endgame screen."""
    screen = pygame.display.set_mode((1200, 800))

    # Should not raise any exceptions
    endgame_screen.draw(screen)


def test_draw_with_team_a_winning(
    endgame_screen: EndgameScreen, mock_game_logic: MagicMock
) -> None:
    """Test drawing when Team A wins."""
    mock_game_logic.gamestate.score = Score(left=5, right=2)
    screen = pygame.display.set_mode((1200, 800))

    # Should not raise any exceptions
    endgame_screen.draw(screen)


def test_draw_with_team_b_winning(
    endgame_screen: EndgameScreen, mock_game_logic: MagicMock
) -> None:
    """Test drawing when Team B wins."""
    mock_game_logic.gamestate.score = Score(left=1, right=4)
    screen = pygame.display.set_mode((1200, 800))

    # Should not raise any exceptions
    endgame_screen.draw(screen)


def test_draw_with_tie(endgame_screen: EndgameScreen, mock_game_logic: MagicMock) -> None:
    """Test drawing when game ends in a tie."""
    mock_game_logic.gamestate.score = Score(left=3, right=3)
    screen = pygame.display.set_mode((1200, 800))

    # Should not raise any exceptions
    endgame_screen.draw(screen)


def test_click_outside_buttons(endgame_screen: EndgameScreen, mock_game_logic: MagicMock) -> None:
    """Test clicking outside buttons does nothing."""
    # Click at a position outside any button
    click_pos = (10, 10)
    endgame_screen.handle_click(click_pos)

    # Verify no methods were called
    mock_game_logic.reset_to_menu.assert_not_called()
    mock_game_logic.client.stop_event.set.assert_not_called()
