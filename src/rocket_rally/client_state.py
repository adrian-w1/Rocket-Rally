# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Client state machine states."""

from enum import Enum, auto


class ClientState(Enum):
    """Client state machine states.

    Defines the possible states for the client FSM according to Issue #22.

    Attributes:
        MENU: Initial state, waiting for user to press Enter.
        CONNECTING: Attempting to connect to the server.
        WAITING_FOR_PLAYERS: Connected, waiting for enough players to start.
        TEAM_SELECTION: Selecting teams before game starts.
        PLAYING: Game is in progress.
    """

    # Using auto as the value does not matter for us
    # See https://docs.python.org/3/howto/enum.html
    MENU = auto()
    CONNECTING = auto()
    WAITING_FOR_PLAYERS = auto()
    TEAM_SELECTION = auto()
    PLAYING = auto()
    GAME_OVER = auto()
