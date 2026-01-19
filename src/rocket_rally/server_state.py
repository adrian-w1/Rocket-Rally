# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Server state machine states."""

from enum import Enum, auto


class SessionState(Enum):
    """Session state machine states.

    Defines the possible states for a single game session.

    Note:
        This is only for the single Game Session and not the server state machine.

    Attributes:
        WAITING_FOR_PLAYERS: Session is waiting for 4 players to join.
        TEAM_SELECTION: Players are selecting their teams.
        PLAYING: Game is in progress.
        GAME_OVER: Game has ended.
    """

    WAITING_FOR_PLAYERS = auto()
    TEAM_SELECTION = auto()
    PLAYING = auto()
    GAME_OVER = auto()
