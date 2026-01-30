# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: MIT
"""Pytest tests for logic.py."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, patch

import pygame
import pytest

from rocket_rally.logic import (
    BallSprite,
    BoostSprite,
    CarSprite,
    GoalSprite,
    WallSprite,
    create_screen_walls,
    detect_goal_side,
)

if TYPE_CHECKING:
    from collections.abc import Generator

    from pygame.sprite import Group


# following these tutorials:
# https://www.youtube.com/watch?v=EIV_ixKGPmc
# https://medium.com/infosecmatrix/best-practices-for-writing-unit-tests-in-python-cd1da23d3b79

# AI helped with brainstorming what could be tested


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
    """Provides a goal."""
    return GoalSprite(x=20, y=20, width=20, height=60)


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


class TestWalls:
    """Test wall functionality."""

    @pytest.fixture
    def walls(self) -> Group[WallSprite]:
        """Create sprite group for testing."""
        return create_screen_walls(screen_width=1200, screen_height=800)

    def test_create_screen_walls_all_walls_have_masks_and_rects(
        self, walls: Group[WallSprite]
    ) -> None:
        """Ensure all walls have a rect and mask."""
        for w in walls.sprites():
            assert hasattr(w, 'rect')
            assert hasattr(w, 'mask')
            assert w.mask.get_size() == w.rect.size

    def test_wall_sprite_correct_position(self, wall: WallSprite) -> None:
        """Ensure wall is initialized at correct position."""
        assert wall.rect.topleft == (10, 40)
        assert wall.rect.size == (20, 100)

    def test_mask_and_image_creation(self, wall: WallSprite) -> None:
        """Ensure the image and mask are created in the correct size."""
        assert isinstance(wall.image, pygame.Surface)
        assert wall.image.get_size() == (20, 100)
        assert wall.mask.get_size() == (20, 100)


class TestGoals:
    """Test goal functionality."""

    def test_goal_detects_ball_overlap(self, goal: GoalSprite, ball: BallSprite) -> None:
        """Ensure overlap between goal and ball is detected."""
        ball.pos.update(goal.rect.centerx, goal.rect.centery)
        ball.rect.center = (goal.rect.centerx, goal.rect.centery)

        assert goal.check_for_goal(ball) is True

    def test_goal_no_overlap_returns_false(self, goal: GoalSprite, ball: BallSprite) -> None:
        """No overlap should return False."""
        ball.pos.update(500, 500)
        ball.rect.center = (500, 500)

        assert goal.check_for_goal(ball) is False

    @pytest.mark.parametrize(
        ('left', 'right', 'expected'),
        [
            (True, False, 'left'),
            (False, False, None),
            (True, True, 'left'),  # left should be checked first
        ],
    )
    def test_detect_goal_side(self, *, left: bool, right: bool, expected: str | None) -> None:
        """Correct scoring side should be returned for sequence of goal collisions."""
        ball = MagicMock()

        left_goal = MagicMock()
        left_goal.check_for_goal.return_value = left

        right_goal = MagicMock()
        right_goal.check_for_goal.return_value = right

        assert detect_goal_side(ball, left_goal, right_goal) == expected


class TestBall:
    """Test ball functionality."""

    def test_ball_friction(self, ball: BallSprite) -> None:
        """Verifies that velocity friction is applied after position updates.

        This test ensures that the physics engine follows a specific order of
        operations: first moving the ball by its current velocity, then
        multiplying the velocity by the friction coefficient for the next frame.
        """
        ball.vel = pygame.Vector2(10.0, 0)
        initial_friction = ball.friction

        ball.update()

        # appoint for float inaccuracy
        assert ball.vel.x == pytest.approx(10.0 * initial_friction)
        assert ball.pos.x == pytest.approx(110.0)
        assert ball.rect.centerx == 110

    def test_rebound_on_wall(self, ball: BallSprite) -> None:
        """Ensure ball rebounds on wall with correct velocity change.

        Velocity x should be reversed and scaled by bounce factor, y remain unchanged.
        """
        ball.pos.update(100.0, 100.0)
        ball.rect.center = (100, 100)
        ball.vel = pygame.Vector2(10.0, 5.0)

        wall = WallSprite(x=104, y=90, width=20, height=20)
        walls = pygame.sprite.Group(wall)

        ball.handle_ball_wall_collisions(walls)

        assert ball.vel.x == pytest.approx(-10.0 * ball.bounce)
        assert ball.vel.y == pytest.approx(5.0)

        assert ball.pos.x == pytest.approx(99.0)
        assert ball.rect.centerx == 99
