# SPDX-FileCopyrightText: 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Gamestate definitions and json utilities."""

import json
from dataclasses import dataclass

# Typing for JSON so that mypy doesn't complain
# Source - https://stackoverflow.com/questions/51291722/define-a-jsonable-type-using-mypy-pep-526
# Posted by rrauenza, modified by community. See post 'Timeline' for change history
# Retrieved 2025-11-25, License - CC BY-SA 4.0

type JSON = dict[str, 'JSON'] | list['JSON'] | str | int | float | bool | None

default_x: int = 200
default_y: int = 200


@dataclass
class Vec:
    """Tuple."""

    x: float
    y: float


@dataclass
class Player:
    """Player Class."""

    id: str
    pos: Vec
    vel: Vec


@dataclass
class Ball:
    """Ball class."""

    pos: Vec
    vel: Vec


@dataclass
class Gamestate:
    """Gamestate."""

    players: dict[str, Player]
    ball: Ball
    tick: int = 0


state = Gamestate(
    players={
        'p1': Player('p1', Vec(100, 200), Vec(0, 0)),
        'p2': Player('p2', Vec(100, 200), Vec(0, 0)),
        'p3': Player('p3', Vec(100, 200), Vec(0, 0)),
        'p4': Player('p4', Vec(100, 200), Vec(0, 0)),
    },
    ball=Ball(Vec(250, 250), Vec(0, 0)),
)


def create_player() -> Player:
    """Creates Player and returns player."""
    new_index = len(state.players) + 1
    new_id = 'p' + str(new_index)

    state.players[new_id] = Player(id=new_id, pos=Vec(default_x, default_y), vel=Vec(0, 0))

    return state.players[new_id]


def update_player(p: Player) -> None:
    """Updates Player."""
    state.players[p.id] = p


def update_ball(b: Ball) -> None:
    """Updates Ball."""
    state.ball = b


# Convert relevant classes to dicts for json dump
def vec_to_dict(v: Vec) -> dict[str, JSON]:
    """Write Vec to dictionary."""
    return {'x': v.x, 'y': v.y}


def player_to_dict(p: Player) -> dict[str, JSON]:
    """Write Player to dictionary."""
    return {'id': p.id, 'pos': vec_to_dict(p.pos), 'vel': vec_to_dict(p.vel)}


def ball_to_dict(b: Ball) -> dict[str, JSON]:
    """Write Ball to dictionary."""
    return {'pos': vec_to_dict(b.pos), 'vel': vec_to_dict(b.vel)}


def gamestate_to_dict(state: Gamestate) -> dict[str, JSON]:
    """Write Gamestate to dictionary."""
    return {
        'tick': state.tick,
        'players': {player_id: player_to_dict(p) for player_id, p in state.players.items()},
        'ball': ball_to_dict(state.ball),
    }


def gamestate_to_json(state: Gamestate) -> str:
    """Generate json dump of Gamestate."""
    return json.dumps(gamestate_to_dict(state))


def player_to_json(player: Player) -> str:
    """Generate json dump of Player."""
    return json.dumps(player_to_dict(player))
