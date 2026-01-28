# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: MIT
"""Pytest tests for logic.py."""

import os
from collections.abc import Generator
from unittest.mock import MagicMock, patch

import pygame
import pytest

from rocket_rally.gui import PlayingGame
from rocket_rally.logic import BallSprite, BoostSprite, CarSprite, GoalSprite, WallSprite


@pytest.fixture(scope='session', autouse=True)
def headless_setup() -> Generator[None, None, None]:
    """Initializes a headless Pygame environment for the entire test session.

    Sets the SDL video driver to 'dummy' to avoid requiring a physical display
    and initializes the Pygame modules. This fixture runs once per session.
    """
    os.environ['SDL_VIDEODRIVER'] = 'dummy'
    pygame.init()
    pygame.display.set_mode((800, 600))
    yield
    pygame.quit()


@pytest.fixture
def game_instance() -> PlayingGame:
    """Provides a fresh instance of the PlayingGame for each test.

    This fixture relies on the headless_setup to be active. It creates a new
    game object to ensure test isolation.
    """
    return PlayingGame()


# --fixtures for game objects--
@pytest.fixture
def wall() -> WallSprite:
    """Provides a rectangular pygame sprite wall."""
    return WallSprite(x=10, y=40, width=20, height=100)


@pytest.fixture
def goal() -> GoalSprite:
    """Provides a rectangular pygame sprite goal."""
    return GoalSprite(x=10, y=40, width=20, height=100)


@pytest.fixture
def ball() -> BallSprite:
    """Provides a pygame sprite ball."""
    img = pygame.Surface((10, 10))
    return BallSprite(x=100.0, y=100.0, image=img)


@pytest.fixture
def boost() -> BoostSprite:
    """Provides a pygame sprite boost."""
    img = pygame.Surface((20, 20))
    return BoostSprite(x=100, y=100, image=img, respawn_time=5.0)


@pytest.fixture
def car() -> CarSprite:
    """Provides a pygame sprite car."""
    img = pygame.Surface((20, 40))
    return CarSprite(x=100.0, y=100.0, car_image=img)


def test_ball_friction() -> None:
    """Verifies that velocity friction is applied after position updates.

    This test ensures that the physics engine follows a specific order of
    operations: first moving the ball by its current velocity, then
    multiplying the velocity by the friction coefficient for the next frame.
    """
    img = pygame.Surface((10, 10))
    ball = BallSprite(x=100.0, y=100.0, image=img)

    ball.vel = pygame.Vector2(10.0, 0)
    initial_friction = ball.friction

    ball.update()

    # appoint for float inaccuracy
    assert ball.vel.x == pytest.approx(10.0 * initial_friction)
    assert ball.pos.x == pytest.approx(110.0)
    assert ball.rect.centerx == 110


# car tests
