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
    b: int


class TeamSelectMessage(TypedDict):
    """Client selects a team."""

    type: Literal['team_select']
    team: Literal['left', 'right']


class TeamConfirmMessage(TypedDict):
    """Client confirms their team selection."""

    type: Literal['team_confirm']


ClientToServerMessage = (
    JoinMessage | LeaveMessage | InputMessage | TeamSelectMessage | TeamConfirmMessage
)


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
    player_teams: dict[str, TeamType]  # player_id -> 'left' or 'right'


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
    tick_rate: int
    boosts_alive: list[bool]
    countdown: int


class PlayerTeamSelection(TypedDict):
    """Team selection data for a single player."""

    team: TeamType | None
    confirmed: bool


class TeamSelectionStateMessage(TypedDict):
    """Server sends current team selection state."""

    type: Literal['team_selection']
    teams: dict[str, PlayerTeamSelection]  # player_id -> team selection data
    your_player_id: str


ServerToClientMessage = (
    WaitingMessage
    | GameStartMessage
    | GameOverMessage
    | DisconnectedMessage
    | StateMessage
    | TeamSelectionStateMessage
)


# Generic message type for untyped handling
Message = dict[str, object]

# Re-export TeamType for use in other modules
__all__ = ['ClientToServerMessage', 'Message', 'ServerToClientMessage', 'TeamType']
