# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Network message format definitions.

This module defines TypedDicts for all messages exchanged between client and server.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal, NotRequired, TypedDict

if TYPE_CHECKING:
    from rocket_rally.gamestate import PlayerDict, ScoreDict, SimpleBallDict


# we are using literals for strict definitions to only accept this as valid input
# https://peps.python.org/pep-0586/
# --- Client -> Server Messages ---
class JoinMessage(TypedDict):
    """Client requests to join a game session."""

    type: Literal['join']


class LeaveMessage(TypedDict):
    """Client requests to leave the current session."""

    type: Literal['leave']


class InputMessage(TypedDict):
    """Client sends player input."""

    type: Literal['input']
    dx: int
    dy: int


ClientToServerMessage = JoinMessage | LeaveMessage | InputMessage


# --- Team Definitions ---
TeamType = Literal['left', 'right']


# --- Server -> Client Messages ---
class WaitingMessage(TypedDict):
    """Server notifies client that session is waiting for players."""

    type: Literal['waiting']
    player_count: int


class GameStartMessage(TypedDict):
    """Server notifies client that the game has started."""

    type: Literal['game_start']


class GameOverMessage(TypedDict):
    """Server notifies client that the game has ended."""

    type: Literal['game_over']
    reason: NotRequired[str]


class DisconnectedMessage(TypedDict):
    """Client-side synthetic message indicating server disconnection."""

    type: Literal['disconnected']


class StateMessage(TypedDict):
    """Server sends current game state."""

    type: Literal['state']
    players: dict[str, PlayerDict]
    ball: SimpleBallDict
    score: ScoreDict
    tick: int


ServerToClientMessage = (
    WaitingMessage | GameStartMessage | GameOverMessage | DisconnectedMessage | StateMessage
)


# Generic message type for untyped handling
Message = dict[str, object]

# Re-export TeamType for use in other modules
__all__ = ['ClientToServerMessage', 'Message', 'ServerToClientMessage', 'TeamType']
