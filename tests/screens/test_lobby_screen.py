# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Unit tests for LobbyScreen."""

from unittest.mock import MagicMock

import pygame
import pytest

from rocket_rally.client_state import ClientState
from screens.lobby_screen import LobbyScreen


@pytest.fixture
def mock_game_logic() -> MagicMock:
    """Create a mock GameLogic instance."""
    game_logic = MagicMock()
    game_logic.state = ClientState.WAITING_FOR_PLAYERS
    game_logic.player_count = 2
    game_logic.my_player_id = 'player1'
    game_logic.my_team = None
    game_logic.my_confirmed = False
    game_logic.team_selections = {}
    game_logic.client = MagicMock()
    return game_logic


@pytest.fixture
def lobby_screen(mock_game_logic: MagicMock) -> LobbyScreen:
    """Create a LobbyScreen instance with mocked game logic."""
    pygame.init()
    mock_playing_game = MagicMock()

    mock_playing_game.font = None
    mock_playing_game.x_middle = 400
    mock_playing_game.y_middle = 300

    fake_img = pygame.Surface((10, 10))

    mock_playing_game.loading_bg = fake_img
    mock_playing_game.lobby_bg = fake_img

    car_assets = ['blue_3d_car', 'red_3d_car', 'orange_3d_car', 'white_3d_car']
    for asset in car_assets:
        setattr(mock_playing_game, asset, fake_img)
    return LobbyScreen(mock_game_logic, mock_playing_game)


def test_lobby_screen_initialization(lobby_screen: LobbyScreen, mock_game_logic: MagicMock) -> None:
    """Test LobbyScreen initializes correctly."""
    assert lobby_screen.game_logic == mock_game_logic
    assert lobby_screen.ready_button is not None
    assert lobby_screen.exit_button is not None


def test_ready_button_click_with_team_selected(
    lobby_screen: LobbyScreen, mock_game_logic: MagicMock
) -> None:
    """Test clicking Ready button when team is selected."""
    # Set team
    mock_game_logic.my_team = 'left'

    # Click ready button
    click_pos = lobby_screen.ready_button.center
    lobby_screen.handle_click(click_pos)

    # Verify team_confirm message was sent
    mock_game_logic.client.put_to_send_queue.assert_called_once_with({'type': 'team_confirm'})


def test_ready_button_click_without_team(
    lobby_screen: LobbyScreen, mock_game_logic: MagicMock
) -> None:
    """Test clicking Ready button when no team is selected."""
    # No team selected
    mock_game_logic.my_team = None

    # Click ready button
    click_pos = lobby_screen.ready_button.center
    lobby_screen.handle_click(click_pos)

    # Verify no message was sent
    mock_game_logic.client.put_to_send_queue.assert_not_called()


def test_exit_button_click(lobby_screen: LobbyScreen, mock_game_logic: MagicMock) -> None:
    """Test clicking Exit button."""
    # Click exit button
    click_pos = lobby_screen.exit_button.center
    lobby_screen.handle_click(click_pos)

    # Verify reset_to_menu and signal_disconnect were called
    mock_game_logic.reset_to_menu.assert_called_once()
    mock_game_logic.client.signal_disconnect.assert_called_once()


def test_draw_connecting_state(lobby_screen: LobbyScreen, mock_game_logic: MagicMock) -> None:
    """Test drawing lobby in CONNECTING state."""
    mock_game_logic.state = ClientState.CONNECTING
    screen = pygame.Surface((800, 600))

    # Should not raise any exceptions
    lobby_screen.draw(screen)


def test_draw_waiting_state(lobby_screen: LobbyScreen, mock_game_logic: MagicMock) -> None:
    """Test drawing lobby in WAITING_FOR_PLAYERS state."""
    mock_game_logic.state = ClientState.WAITING_FOR_PLAYERS
    mock_game_logic.player_count = 3
    screen = pygame.Surface((800, 600))

    # Should not raise any exceptions
    lobby_screen.draw(screen)


def test_draw_team_selection_state(lobby_screen: LobbyScreen, mock_game_logic: MagicMock) -> None:
    """Test drawing lobby in TEAM_SELECTION state."""
    mock_game_logic.state = ClientState.TEAM_SELECTION
    mock_game_logic.my_player_id = 'player1'
    mock_game_logic.my_team = 'left'
    mock_game_logic.my_confirmed = False
    mock_game_logic.team_selections = {
        'player1': {'team': 'left', 'confirmed': False},
        'player2': {'team': 'right', 'confirmed': True},
    }
    screen = pygame.Surface((800, 600))

    # Should not raise any exceptions
    lobby_screen.draw(screen)


def test_draw_with_all_players(lobby_screen: LobbyScreen, mock_game_logic: MagicMock) -> None:
    """Test drawing lobby with all 4 players."""
    mock_game_logic.state = ClientState.TEAM_SELECTION
    mock_game_logic.my_player_id = 'player1'
    mock_game_logic.my_team = 'left'
    mock_game_logic.my_confirmed = True
    mock_game_logic.team_selections = {
        'player1': {'team': 'left', 'confirmed': True},
        'player2': {'team': 'left', 'confirmed': True},
        'player3': {'team': 'right', 'confirmed': True},
        'player4': {'team': 'right', 'confirmed': True},
    }
    screen = pygame.Surface((800, 600))

    # Should not raise any exceptions
    lobby_screen.draw(screen)


def test_player_names_rendered(lobby_screen: LobbyScreen, mock_game_logic: MagicMock) -> None:
    """Test."""
    mock_game_logic.state = ClientState.TEAM_SELECTION
    mock_game_logic.team_selections = {'TestPlayer': {'team': 'left', 'confirmed': True}}

    fake_text_surface = pygame.Surface((10, 10))

    with MagicMock() as mock_font:
        mock_font.render.return_value = fake_text_surface
        lobby_screen.font_player = mock_font

        screen = pygame.Surface((1200, 800))
        lobby_screen.draw(screen)

        # is render() called with 'TestPlayer'
        calls = [call[0][0] for call in mock_font.render.call_args_list]
        assert any('TestPlayer' in text for text in calls)
