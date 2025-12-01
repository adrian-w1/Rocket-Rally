# SPDX-FileCopyrightText: 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Gamestate definitions and json utilities."""

import json
from dataclasses import asdict, dataclass, field
from typing import TypedDict

from rocket_rally.logic import Ball, Car

default_x: int = 200
default_y: int = 200


# Each dataclass has a corresponding TypedDict class to specify the parameter type of the
#  *_from_json functions.
# See https://mypy.readthedocs.io/en/stable/typed_dict.html for more information.
@dataclass
class FloatVec:
    """Float Tuple."""

    x: float = 0
    y: float = 0


class FloatVecDict(TypedDict):
    """Vector dictionary type."""

    x: float
    y: float


@dataclass
class IntVec:
    """Int Tuple."""

    x: int = 0
    y: int = 0


class IntVecDict(TypedDict):
    """Vector dictionary type."""

    x: int
    y: int


# only temporary
default_pos = IntVec()
default_vel = FloatVec()


@dataclass
class Player:
    """Player Class."""

    id: str
    pos: IntVec = field(default_factory=IntVec)
    vel: FloatVec = field(default_factory=FloatVec)


class PlayerDict(TypedDict):
    """Player dictionary type."""

    id: str
    pos: IntVecDict
    vel: FloatVecDict


@dataclass
class SimpleBall:
    """SimpleBall class."""

    pos: IntVec = field(default_factory=IntVec)
    vel: FloatVec = field(default_factory=FloatVec)


class SimpleBallDict(TypedDict):
    """SimpleBall dictionary type."""

    pos: IntVecDict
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


state = Gamestate(
    players={
        'p1': Player('p1', IntVec(default_x, default_y), FloatVec(0, 0)),
        'p2': Player('p2', IntVec(default_x, default_y), FloatVec(0, 0)),
        'p3': Player('p3', IntVec(default_x, default_y), FloatVec(0, 0)),
        'p4': Player('p4', IntVec(default_x, default_y), FloatVec(0, 0)),
    },
    ball=SimpleBall(IntVec(250, 250), FloatVec(0, 0)),
)


def create_player() -> Player:
    """Creates Player and returns player."""
    new_index = len(state.players) + 1
    new_id = 'p' + str(new_index)

    state.players[new_id] = Player(id=new_id, pos=IntVec(default_x, default_y), vel=FloatVec(0, 0))

    return state.players[new_id]


def update_player(p: Player) -> None:
    """Updates Player."""
    state.players[p.id] = p


def update_ball(b: SimpleBall) -> None:
    """Updates SimpleBall."""
    state.ball = b


def player_to_json(p: Player) -> str:
    """Generates json dump for player."""
    return json.dumps(asdict(p))


def gamestate_to_json(g: Gamestate) -> str:
    """Generates json dump for gamestate."""
    return json.dumps({'type': 'state', **asdict(g)}) + '\n'


def intvec_from_dict(d: IntVecDict) -> IntVec:
    """Turns dict into vec."""
    return IntVec(x=d['x'], y=d['y'])


def floatvec_from_dict(d: FloatVecDict) -> FloatVec:
    """Turns dict into vec."""
    return FloatVec(x=d['x'], y=d['y'])


def ball_from_dict(d: SimpleBallDict) -> SimpleBall:
    """Turns dict into ball."""
    return SimpleBall(pos=intvec_from_dict(d['pos']), vel=floatvec_from_dict(d['vel']))


def player_from_dict(d: PlayerDict) -> Player:
    """Turns dict into player."""
    return Player(id=d['id'], pos=intvec_from_dict(d['pos']), vel=floatvec_from_dict(d['vel']))


def gamestate_from_dict(d: GamestateDict) -> Gamestate:
    """Turns dict into gamestate."""
    players = {
        player_id: player_from_dict(player_data) for player_id, player_data in d['players'].items()
    }
    return Gamestate(players, ball_from_dict(d['ball']), d['tick'])


def car_to_data(c: Car, pid: str) -> str:
    """Turn car into player into json data."""
    p = Player(pid, IntVec(x=c.x, y=c.y), FloatVec(x=c.x_velocity, y=c.y_velocity))
    return player_to_json(p)


def player_to_car(p: Player) -> Car:
    """Converts player to car."""
    return Car(x=p.pos.x, y=p.pos.y, x_velocity=p.vel.x, y_velocity=p.vel.y)


def simpleball_to_ball(s: SimpleBall) -> Ball:
    """Converts simpleball to ball."""
    return Ball(s.pos.x, s.pos.y, s.vel.x, s.vel.y)


def gamestate_to_lg(g: Gamestate) -> list[Car | Ball]:
    """Generates list of cars and ball from gamestate."""
    return [
        player_to_car(g.players['p1']),
        player_to_car(g.players['p2']),
        player_to_car(g.players['p3']),
        player_to_car(g.players['p4']),
        simpleball_to_ball(g.ball),
    ]
