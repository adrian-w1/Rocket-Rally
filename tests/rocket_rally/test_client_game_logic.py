# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Client game logic tests.

Tests the GameLogic state machine: state transitions, message handling,
input processing, and edge cases. All networking and pygame are mocked.
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest

from rocket_rally.client import GameClient
from rocket_rally.client_game_logic import ClientState, GameLogic

if TYPE_CHECKING:
    from collections.abc import Generator

    from rocket_rally.message_format import ServerToClientMessage


# --- Fixtures ---


@pytest.fixture
def client() -> GameClient:
    """Create a real GameClient instance."""
    return GameClient('127.0.0.1', 8888)


@pytest.fixture
def logic(client: GameClient) -> Generator[GameLogic, None, None]:
    """Create a GameLogic instance with mocked pygame and PlayingGame."""
    with patch('rocket_rally.client_game_logic.PlayingGame'):
        yield GameLogic(client)


# --- Helpers ---


def put_message(logic: GameLogic, msg: ServerToClientMessage) -> None:
    """Put a message in the client's receive queue."""
    logic.client.receive_queue.put_nowait(msg)


def put_raw_message(logic: GameLogic, msg: dict[str, object]) -> None:
    """Put a raw/invalid message for testing fail-safe behavior."""
    logic.client.receive_queue.put_nowait(msg)  # type: ignore[arg-type]


# --- Test Initial State ---


def test_initial_state_is_menu(logic: GameLogic) -> None:
    """GameLogic starts in MENU state."""
    assert logic.state == ClientState.MENU
    assert logic.player_count == 0
    assert logic.my_player_id is None
    assert logic.my_team is None
    assert logic.my_confirmed is False



