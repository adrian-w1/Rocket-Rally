# SPDX-FileCopyrightText: 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Gamestate definitions and json utilities."""

import json
from dataclasses import asdict, dataclass, field
from typing import TypedDict

from rocket_rally.logic import BallSprite, CarSprite

default_x: float = 200
default_y: float = 200


# Each dataclass has a corresponding TypedDict class to specify the parameter type of the
#  *_from_json functions.
# See https://mypy.readthedocs.io/en/stable/typed_dict.html for more information.
@dataclass
class FloatVec:
    """Float Tuple."""

    x: float = 0
    y: float = 0


class FloatVecDict(TypedDict):
    """FloatVec dictionary type."""

    x: float
    y: float


@dataclass
class Player:
    """Player Class."""

    id: str
    fri: float = 0
    pos: FloatVec = field(default_factory=FloatVec)
    vel: FloatVec = field(default_factory=FloatVec)


class PlayerDict(TypedDict):
    """Player dictionary type."""

    id: str
    fri: float
    pos: FloatVecDict
    vel: FloatVecDict


@dataclass
class SimpleBall:
    """SimpleBall class."""

    fri: float = 0
    pos: FloatVec = field(default_factory=FloatVec)
    vel: FloatVec = field(default_factory=FloatVec)


class SimpleBallDict(TypedDict):
    """SimpleBall dictionary type."""

    fri: float
    pos: FloatVecDict
    vel: FloatVecDict


@dataclass
class Gamestate:
    """Gamestate."""

    players: dict[str, Player]
    ball: SimpleBall
    tick: int = 0


class GamestateDict(TypedDict):
    """Gamestate dictionary type."""

    players: dict[str, PlayerDict]
    ball: SimpleBallDict
    tick: int


def player_to_json(p: Player) -> str:
    """Generates json dump for player."""
    return json.dumps(asdict(p))


def gamestate_to_json(g: Gamestate) -> str:
    """Generates json dump for gamestate."""
    return json.dumps({'type': 'state', **asdict(g)}) + '\n'


def floatvec_from_dict(d: FloatVecDict) -> FloatVec:
    """Turns dict into vec."""
    return FloatVec(x=d['x'], y=d['y'])


def ball_from_dict(d: SimpleBallDict) -> SimpleBall:
    """Turns dict into ball."""
    return SimpleBall(
        fri=(d['fri']), pos=floatvec_from_dict(d['pos']), vel=floatvec_from_dict(d['vel'])
    )


def player_from_dict(d: PlayerDict) -> Player:
    """Turns dict into player."""
    return Player(
        fri=(d['fri']),
        id=d['id'],
        pos=floatvec_from_dict(d['pos']),
        vel=floatvec_from_dict(d['vel']),
    )


def gamestate_from_dict(d: GamestateDict) -> Gamestate:
    """Turns dict into gamestate."""
    players = {
        player_id: player_from_dict(player_data) for player_id, player_data in d['players'].items()
    }
    return Gamestate(players, ball_from_dict(d['ball']), d['tick'])


""" def car_to_data(c: Car, pid: str) -> str:
    Turn car into player into json data.
    p = Player(pid, FloatVec(x=c.x, y=c.y), FloatVec(x=c.x_velocity, y=c.y_velocity))
    return player_to_json(p) """


def player_to_car(p: Player, c: CarSprite) -> CarSprite:
    """Converts player to car."""
    c.position.x = p.pos.x
    c.position.y = p.pos.y

    c.velocity.x = p.vel.x
    c.velocity.y = p.vel.y

    c.friction = p.fri
    return c


def simpleball_to_ball(s: SimpleBall, b: BallSprite) -> BallSprite:
    """Converts simpleball to ball."""
    b.pos.x = s.pos.x
    b.pos.y = s.pos.y

    b.vel.x = s.vel.x
    b.vel.y = s.vel.y

    b.friction = s.fri
    return b


def gamestate_to_lg(
    g: Gamestate, c: list[CarSprite], b: BallSprite
) -> tuple[CarSprite, CarSprite, CarSprite, CarSprite, BallSprite]:
    """Generates list of cars and ball from gamestate."""
    return (
        player_to_car(g.players['p1'], c[0]),
        player_to_car(g.players['p2'], c[1]),
        player_to_car(g.players['p3'], c[2]),
        player_to_car(g.players['p4'], c[3]),
        simpleball_to_ball(g.ball, b),
    )
