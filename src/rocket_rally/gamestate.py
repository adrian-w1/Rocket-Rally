# SPDX-FileCopyrightText: 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Gamestate definitions and json utilities."""

import json
from dataclasses import asdict, dataclass
from typing import TypedDict

default_x: int = 200
default_y: int = 200


@dataclass
class Vec:
    """Tuple."""

    x: float
    y: float


class VecDict(TypedDict):
    """Vector dictionary type."""

    x: float
    y: float


@dataclass
class Player:
    """Player Class."""

    id: str
    pos: Vec
    vel: Vec


class PlayerDict(TypedDict):
    """Player dictionary type."""

    id: str
    pos: VecDict
    vel: VecDict


@dataclass
class Ball:
    """Ball class."""

    pos: Vec
    vel: Vec


class BallDict(TypedDict):
    """Ball dictionary type."""

    pos: VecDict
    vel: VecDict


@dataclass
class Gamestate:
    """Gamestate."""

    players: dict[str, Player]
    ball: Ball
    tick: int = 0


class GamestateDict(TypedDict):
    """Gamestate dictionary type."""

    players: dict[str, PlayerDict]
    ball: BallDict
    tick: int


state = Gamestate(
    players={
        'p1': Player('p1', Vec(default_x, default_y), Vec(0, 0)),
        'p2': Player('p2', Vec(default_x, default_y), Vec(0, 0)),
        'p3': Player('p3', Vec(default_x, default_y), Vec(0, 0)),
        'p4': Player('p4', Vec(default_x, default_y), Vec(0, 0)),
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


def player_to_json(p: Player) -> str:
    """Generates json dump for player."""
    return json.dumps(asdict(p))


def gamestate_to_json(g: Gamestate) -> str:
    """Generates json dump for gamestate."""
    return json.dumps(asdict(g))


def vec_from_dict(d: VecDict) -> Vec:
    """Turns dict into vec."""
    return Vec(x=d['x'], y=d['y'])


def ball_from_dict(d: BallDict) -> Ball:
    """Turns dict into ball."""
    return Ball(pos=vec_from_dict(d['pos']), vel=vec_from_dict(d['vel']))


def player_from_dict(d: PlayerDict) -> Player:
    """Turns dict into player."""
    return Player(id=d['id'], pos=vec_from_dict(d['pos']), vel=vec_from_dict(d['vel']))


def gamestate_from_dict(d: GamestateDict) -> Gamestate:
    """Turns dict into gamestate."""
    players = {
        player_id: player_from_dict(player_data) for player_id, player_data in d['players'].items()
    }
    return Gamestate(players, ball_from_dict(d['ball']), d['tick'])
