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
    """2D float vector."""

    x: float = 0
    y: float = 0


class FloatVecDict(TypedDict):
    """FloatVec dictionary type."""

    x: float
    y: float


@dataclass
class Player:
    """Player state container.

    Attributes:
        id (str): Player identifier.
        fri (float): Friction.
        hea (float): Heading.
        spe (float): Speed.
        boo (float): Boost amount.
        pos (FloatVec): Position vector.
        vel (FloatVec): Velocity vector.
    """

    id: str
    fri: float = 0
    hea: float = 0
    spe: float = 0
    boo: float = 0
    pos: FloatVec = field(default_factory=FloatVec)
    vel: FloatVec = field(default_factory=FloatVec)


class PlayerDict(TypedDict):
    """Player dictionary type."""

    id: str
    fri: float
    hea: float
    spe: float
    boo: float
    pos: FloatVecDict
    vel: FloatVecDict


@dataclass
class SimpleBall:
    """Simplified ball state.

    Attributes:
        fri (float): Friction.
        pos (FloatVec): Position vector.
        vel (FloatVec): Velocity vector.
    """

    fri: float = 0
    pos: FloatVec = field(default_factory=FloatVec)
    vel: FloatVec = field(default_factory=FloatVec)


class SimpleBallDict(TypedDict):
    """SimpleBall dictionary type."""

    fri: float
    pos: FloatVecDict
    vel: FloatVecDict


@dataclass
class Score:
    """Game score.

    Attributes:
        left (int): Left team score.
        right (int): Right team score.
    """

    left: int = 0
    right: int = 0


class ScoreDict(TypedDict):
    """Score dictionary type."""

    left: int
    right: int


@dataclass
class Gamestate:
    """Full game state snapshot.

    Attributes:
        players (dict[str, Player]): Mapping of player ids to `Player` objects.
        ball (SimpleBall): Ball state.
        score (Score): Current score.
        tick (int): Current tick count.
        tick_rate (int): Tick rate (ticks per second).
        boosts_alive (list[bool]): Boost pad availability.
        countdown (int): Countdown timer.
    """

    players: dict[str, Player]
    ball: SimpleBall
    score: Score
    tick: int = 0
    tick_rate: int = 60
    boosts_alive: list[bool] = field(default_factory=lambda: [True, True, True, True])
    countdown: int = 0


class GamestateDict(TypedDict):
    """Gamestate dictionary type."""

    players: dict[str, PlayerDict]
    ball: SimpleBallDict
    score: ScoreDict
    tick: int
    tick_rate: int
    boosts_alive: list[bool]
    countdown: int


def player_to_json(p: Player) -> str:
    """Generate a JSON representation of a player."""
    return json.dumps(asdict(p))


def gamestate_to_json(g: Gamestate) -> str:
    """Generate a JSON representation of a gamestate."""
    return json.dumps({'type': 'state', **asdict(g)}) + '\n'


def floatvec_from_dict(d: FloatVecDict) -> FloatVec:
    """Create a `FloatVec` from a dictionary."""
    return FloatVec(x=d['x'], y=d['y'])


def ball_from_dict(d: SimpleBallDict) -> SimpleBall:
    """Create a `SimpleBall` from a dictionary."""
    return SimpleBall(
        fri=(d['fri']), pos=floatvec_from_dict(d['pos']), vel=floatvec_from_dict(d['vel'])
    )


def player_from_dict(d: PlayerDict) -> Player:
    """Create a `Player` from a dictionary.

    Args:
        d (PlayerDict): Dictionary with player fields.

    Returns:
        Player: Constructed player object.
    """
    return Player(
        fri=(d['fri']),
        id=d['id'],
        hea=d['hea'],
        spe=d['spe'],
        boo=d['boo'],
        pos=floatvec_from_dict(d['pos']),
        vel=floatvec_from_dict(d['vel']),
    )


def gamestate_from_dict(d: GamestateDict) -> Gamestate:
    """Create a `Gamestate` from a dictionary.

    Args:
        d (GamestateDict): Dictionary representing a gamestate.

    Returns:
        Gamestate: Constructed gamestate object.
    """
    players = {
        player_id: player_from_dict(player_data) for player_id, player_data in d['players'].items()
    }

    score = Score(
        left=d['score']['left'],
        right=d['score']['right'],
    )
    return Gamestate(
        players,
        ball_from_dict(d['ball']),
        score,
        d['tick'],
        d['tick_rate'],
        d['boosts_alive'],
        d['countdown'],
    )


def player_to_car(p: Player, c: CarSprite) -> CarSprite:
    """Update a `CarSprite` from a `Player`.

    Args:
        p (Player): Source player state.
        c (CarSprite): Car sprite to update.

    Returns:
        CarSprite: The updated car sprite (same instance as `c`).
    """
    c.position.x = p.pos.x
    c.position.y = p.pos.y

    c.velocity.x = p.vel.x
    c.velocity.y = p.vel.y

    c.friction = p.fri

    c.heading = p.hea
    c.speed = p.spe

    c.boost_amount = p.boo

    c.update_from_pos()
    return c


def simpleball_to_ball(s: SimpleBall, b: BallSprite) -> BallSprite:
    """Update a `BallSprite` from a `SimpleBall`.

    Args:
        s (SimpleBall): Source simple ball state.
        b (BallSprite): Ball sprite to update.

    Returns:
        BallSprite: The updated ball sprite (same instance as `b`).
    """
    b.pos.x = s.pos.x
    b.pos.y = s.pos.y

    b.vel.x = s.vel.x
    b.vel.y = s.vel.y

    b.friction = s.fri
    return b


def gamestate_to_lg(
    g: Gamestate, c: list[CarSprite], b: BallSprite
) -> tuple[CarSprite, CarSprite, CarSprite, CarSprite, BallSprite]:
    """Convert a `Gamestate` into game logic sprites.

    Args:
        g (Gamestate): Source gamestate.
        c (list[CarSprite]): List of four car sprites to update.
        b (BallSprite): Ball sprite to update.

    Returns:
        tuple[CarSprite, CarSprite, CarSprite, CarSprite, BallSprite]: Updated car sprites and ball.
    """
    return (
        player_to_car(g.players['p1'], c[0]),
        player_to_car(g.players['p2'], c[1]),
        player_to_car(g.players['p3'], c[2]),
        player_to_car(g.players['p4'], c[3]),
        simpleball_to_ball(g.ball, b),
    )
