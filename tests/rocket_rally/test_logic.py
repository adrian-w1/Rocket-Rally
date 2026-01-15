# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: MIT
"""Pytest tests for logic.py."""

import os
from collections.abc import Generator

import pygame
import pytest

from rocket_rally.gui import PlayingGame
from rocket_rally.logic import BallSprite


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
