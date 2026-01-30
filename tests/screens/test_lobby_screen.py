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


@pytest.fixture
def mock_fonts(lobby_screen: LobbyScreen) -> dict[str, MagicMock]:
    """Mocks all fonts in the lobby screen to prevent Pygame TypeErrors."""
    fake_surf = pygame.Surface((1, 1))

    mock_font_player = MagicMock()
    mock_font_player.render.return_value = fake_surf

    mock_font_label = MagicMock()
    mock_font_label.render.return_value = fake_surf

    mock_font_title = MagicMock()
    mock_font_title.render.return_value = fake_surf

    lobby_screen.font_player = mock_font_player
    lobby_screen.font_label = mock_font_label
    lobby_screen.font_title = mock_font_title

    return {'player': mock_font_player, 'label': mock_font_label, 'title': mock_font_title}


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


def test_player_names_rendered(
    lobby_screen: LobbyScreen, mock_game_logic: MagicMock, mock_fonts: dict[str, MagicMock]
) -> None:
    """Verifies that player names from game logic are rendered in the lobby."""
    mock_game_logic.state = ClientState.TEAM_SELECTION
    mock_game_logic.team_selections = {'TestPlayer': {'team': 'left', 'confirmed': True}}

    lobby_screen.draw(pygame.Surface((1200, 800)))

    calls = [call.args[0] for call in mock_fonts['player'].render.call_args_list]
    assert any('TestPlayer' in text for text in calls)


def test_player_self_identification(
    lobby_screen: LobbyScreen, mock_game_logic: MagicMock, mock_fonts: dict[str, MagicMock]
) -> None:
    """Ensures the local player is visually identified with a '(YOU)' suffix."""
    mock_game_logic.state = ClientState.TEAM_SELECTION
    mock_game_logic.my_player_id = 'Me'
    mock_game_logic.team_selections = {'Me': {'team': 'left', 'confirmed': True}}

    lobby_screen.draw(pygame.Surface((1200, 800)))

    called_texts = [call.args[0] for call in mock_fonts['player'].render.call_args_list]
    assert any('Me (YOU)' in t for t in called_texts)


def test_ready_button_click_fails_without_team(
    lobby_screen: LobbyScreen, mock_game_logic: MagicMock
) -> None:
    """Prevents ready-state submission if no team has been selected."""
    mock_game_logic.my_team = None

    lobby_screen.handle_click(lobby_screen.ready_button.center)

    mock_game_logic.client.put_to_send_queue.assert_not_called()


def test_ready_count_calculation(
    lobby_screen: LobbyScreen, mock_game_logic: MagicMock, mock_fonts: dict[str, MagicMock]
) -> None:
    """Checks if the ratio of ready players to total slots is displayed correctly."""
    mock_game_logic.state = ClientState.TEAM_SELECTION
    mock_game_logic.team_selections = {
        'p1': {'team': 'left', 'confirmed': True},
        'p2': {'team': 'right', 'confirmed': False},
        'p3': {'team': 'left', 'confirmed': True},
    }

    lobby_screen.draw(pygame.Surface((1200, 800)))

    label_calls = [call.args[0] for call in mock_fonts['label'].render.call_args_list]
    # maximum 4 players
    assert '2 / 4' in label_calls
