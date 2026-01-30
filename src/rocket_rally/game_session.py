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
        session_id(int): Unique identifier for this session.
        state(SessionState): Current session state.
        client_to_player(dict[str, str]): Mapping of client IDs to player IDs (p1, p2, etc.).
        gamestate(Gamestate): Current game state for this session.
        physics(PlayingGame): PlayingGame instance for physics simulation.
        player_teams(dict[str, TeamType]): Mapping player IDs to team assignments ('left'/'right').
        team_selections(dict[str, PlayerTeamSelection]): Mapping player IDs to team selection data.
    """

    def __init__(self, session_id: int) -> None:
        """Initialize a game session.

        Args:
            session_id: Unique identifier for this session.
        """
        self.session_id = session_id
        self.state = SessionState.WAITING_FOR_PLAYERS
        self.client_to_player: dict[str, str] = {}
        self.gamestate = Gamestate({}, SimpleBall(0, FloatVec(600, 400)), Score(), 0)
        self.physics = PlayingGame()
        self.player_teams: dict[str, TeamType] = {}
        self.team_selections: dict[str, PlayerTeamSelection] = {}

    def add_player(self, client_id: str) -> str:
        """Add a player to the session.

        Args:
            client_id (str): The unique identifier of the client to add.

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
            client_id (str): The unique identifier of the client to remove.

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

    def initialize_team_selections(self) -> None:
        """Initialize team selections for all players in the session."""
        self.team_selections = {
            player_id: {'team': None, 'confirmed': False}
            for player_id in self.client_to_player.values()
        }

    def update_team_selection(self, player_id: str, team: TeamType) -> bool:
        """Update a player's team choice if not yet confirmed.

        Args:
            player_id (str): The player ID to update.
            team (TeamType): The team to assign ('left' or 'right').

        Returns:
            True if the update was successful, False if player is already confirmed.
        """
        if player_id not in self.team_selections:
            return False
        if self.team_selections[player_id]['confirmed']:
            return False
        self.team_selections[player_id]['team'] = team
        return True

    def confirm_team_selection(self, player_id: str) -> bool:
        """Confirm a player's team choice.

        Args:
            player_id (str): The player ID to confirm.

        Returns:
            True if confirmation was successful, False if no team selected.
        """
        if player_id not in self.team_selections:
            return False
        if self.team_selections[player_id]['team'] is None:
            return False
        self.team_selections[player_id]['confirmed'] = True
        return True

    def are_teams_valid(self) -> bool:
        """Check if teams are valid (2 players per team).

        Returns:
            True if both teams have exactly 2 players, False otherwise.
        """
        # according to this: https://stackoverflow.com/questions/48371856/count-the-number-of-occurrences-of-a-certain-value-in-a-dictionary-in-python
        # apparently this is the most efficient way for our case
        left_count = sum(1 for s in self.team_selections.values() if s['team'] == 'left')
        right_count = sum(1 for s in self.team_selections.values() if s['team'] == 'right')
        return left_count == 2 and right_count == 2

    def is_selection_complete(self) -> bool:
        """Check if all players confirmed their teams.

        Returns:
            True if selection is complete and valid, False otherwise.
        """
        # https://www.geeksforgeeks.org/python/python-test-if-all-values-are-same-in-dictionary/
        # using adapted method 6 as stated in article above
        return all(s['confirmed'] for s in self.team_selections.values())

    def selection_complete_and_valid(self) -> bool:
        """Check if selection is complete and valid.

        Returns:
            True if selection is complete and valid, False otherwise.
        """
        return self.is_selection_complete() and self.are_teams_valid()

    def reset_confirmations(self) -> None:
        """Reset all player confirmations (used when teams are invalid)."""
        for selections in self.team_selections.values():
            selections['confirmed'] = False

    def finalize_teams(self) -> None:
        """Convert team selections to final team assignments and clear selection data."""
        # Extract confirmed teams
        for player_id, selections in self.team_selections.items():
            team = selections['team']
            if team is not None:
                self.player_teams[player_id] = team
        # Clear team selections to free memory
        self.team_selections.clear()
