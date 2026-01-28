# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: MIT
"""Pytest tests for logic.py."""

import os
from collections.abc import Generator
from unittest.mock import patch

import pygame
import pytest

from rocket_rally.logic import (
    BallSprite,
    BoostSprite,
    CarSprite,
    GoalSprite,
    WallSprite,
    create_initial_boosts,
)


@pytest.fixture(scope='session', autouse=True)
def pygame_init() -> Generator[None, None, None]:
    """Initialize pygame once for the test session.

    Logic tests only require pygame modules (Surface, mask, time). Window not created.
    """
    os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
    pygame.init()
    yield
    pygame.quit()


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
def boost_image() -> pygame.Surface:
    """Provides a surface used for boost sprite creation."""
    return pygame.Surface((20, 20))


@pytest.fixture
def boost(boost_image: pygame.Surface) -> BoostSprite:
    """Provides a boost sprite instance."""
    return BoostSprite(x=100, y=100, image=boost_image, respawn_time=5.0)


@pytest.fixture
def car(car_image: pygame.Surface) -> CarSprite:
    """Provides a car sprite instance."""
    return CarSprite(x=100.0, y=100.0, car_image=car_image)


@pytest.fixture
def car_image() -> pygame.Surface:
    """Provides a surface used for car sprite creation."""
    return pygame.Surface((20, 40))


class TestBoost:
    """Test boost functionality."""

    @pytest.fixture(autouse=True)
    def mock_time(self) -> Generator[None, None, None]:
        """Mocks the time passed until boost is reactivated."""
        with patch('pygame.time.get_ticks', return_value=1000):
            yield

    def test_create_initial_boosts_creates_four(self, boost_image: pygame.Surface) -> None:
        """create_initial_boosts() should create four boost sprites."""
        boosts = create_initial_boosts(boost_image)
        assert len(boosts) == 4

    def test_boost_defaults(self, boost: BoostSprite) -> None:
        """BoostSprite should start active without a respawn timer."""
        assert boost.active is True
        assert boost.has_respawn_timer is False
        assert boost.respawn_time == 5.0

    def test_boost_deactivate_and_respawn_time(self, boost: BoostSprite) -> None:
        """Check if boost is deactivated correctly for the set timer."""
        with patch('pygame.time.get_ticks', return_value=1000):
            boost.deactivate()

        assert boost.active is False

        with patch('pygame.time.get_ticks', return_value=5999):
            assert boost.check_respawn() is False
        with patch('pygame.time.get_ticks', return_value=6000):
            assert boost.check_respawn() is True

    def test_boost_respawn_resets_state(self, boost: BoostSprite) -> None:
        """After respawn boost should be active and no timer set."""
        with patch('pygame.time.get_ticks', return_value=1000):
            boost.deactivate()

        boost.respawn()

        assert boost.active is True
        assert boost.has_respawn_timer is False

    def test_car_collects_boost(self, car: CarSprite, boost: BoostSprite) -> None:
        """Collision between car and boost should charge boost amount and deactivate boost."""
        boosts = pygame.sprite.Group(boost)

        car.check_for_boost(boosts)

        assert car.boost_amount == car.boost_capacity
        assert boost.active is False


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
