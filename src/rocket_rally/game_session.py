# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Game session module.

This module contains the GameSession class that manages individual game sessions,
including player management and team assignments.
"""

from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING

from rocket_rally.gamestate import FloatVec, Gamestate, Player, Score, SimpleBall
from rocket_rally.gui import PlayingGame
from rocket_rally.server_state import SessionState

if TYPE_CHECKING:
    from rocket_rally.message_format import PlayerTeamSelection, TeamType


class PlayerID(Enum):
    """Player id enum."""

    p1 = 0
    p2 = 1
    p3 = 2
    p4 = 3


class GameSession:
    """A game session that hosts up to 4 players.

    Attributes:
        session_id: Unique identifier for this session.
        state: Current session state.
        client_to_player: Mapping of client IDs to player IDs (p1, p2, etc.).
        gamestate: Current game state for this session.
        physics: PlayingGame instance for physics simulation.
        player_teams: Mapping of player IDs to team assignments ('left' or 'right').
        team_selections: Mapping of player IDs to team selection data.
    """

    def __init__(self, session_id: int) -> None:
        """Initialize a game session.

        Args:
            session_id: Unique identifier for this session.
        """
        self.session_id = session_id
        self.state = SessionState.WAITING_FOR_PLAYERS
        self.client_to_player: dict[str, str] = {}  # client_id -> player_id (p1, p2, etc.)
        self.gamestate = Gamestate({}, SimpleBall(0, FloatVec(600, 400)), Score(), 0)
        self.physics = PlayingGame()
        self.player_teams: dict[str, TeamType] = {}  # Team assignments: player_id -> 'left'/'right'
        self.team_selections: dict[str, PlayerTeamSelection] = {}  # player_id -> team selection

    def add_player(self, client_id: str) -> str:
        """Add a player to the session.

        Args:
            client_id: The unique identifier of the client to add.

        Returns:
            The assigned player ID (p1, p2, p3, or p4).

        Raises:
            ValueError: If the client is already in the session or session is full.
        """
        if client_id in self.client_to_player:
            msg = f'Client {client_id} is already in the session'
            raise ValueError(msg)

        taken = set(self.client_to_player.values())

        # Find first available player ID using next similar to what we did in lecture
        pid_enum = next(
            (pid for pid in PlayerID if pid.name not in taken),
            None,
        )
        if pid_enum is None:
            msg = 'Session is full'
            raise ValueError(msg)

        pid = pid_enum.name
        self.client_to_player[client_id] = pid

        # Position will be set based on team selection when game starts
        self.gamestate.players[pid] = Player(pid)

        return pid

    def remove_player(self, client_id: str) -> None:
        """Remove a player from the session.

        Args:
            client_id: The unique identifier of the client to remove.

        Raises:
            ValueError: If the client is not in the session.
        """
        if client_id not in self.client_to_player:
            msg = f'Client {client_id} is not in the session'
            raise ValueError(msg)

        player_id = self.client_to_player.pop(client_id)
        self.gamestate.players.pop(player_id, None)

    def remove_all_players(self) -> None:
        """Remove all players from the session."""
        self.client_to_player.clear()
        self.gamestate.players.clear()

    def is_full(self) -> bool:
        """Check if session has 4 players.

        Returns:
            True if the session has 4 players, False otherwise.
        """
        return len(self.client_to_player) >= 4

    def is_empty(self) -> bool:
        """Check if session has no players.

        Returns:
            True if the session has no players, False otherwise.
        """
        return len(self.client_to_player) == 0

    def player_count(self) -> int:
        """Get current player count.

        Returns:
            The number of players currently in the session.
        """
        return len(self.client_to_player)
