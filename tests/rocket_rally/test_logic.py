"""Pytest tests for logic.py: Ball and Car physics."""

import pytest

from iogame.logic import Ball, Car


def test_ball_initialization() -> None:
    """Test that a Ball is created with correct default values."""
    ball = Ball(100, 200)
    assert ball.x == 100
    assert ball.y == 200
    assert ball.vx == 0.0
    assert ball.vy == 0.0
    assert ball.radius == 15
    assert ball.friction == 0.99
    assert ball.bounce == 0.9


def test_ball_apply_force_and_update() -> None:
    """Test applying a force updates velocity and position correctly."""
    ball = Ball(0, 0)
    ball.apply_force(10, 5)
    assert ball.vx == 10
    assert ball.vy == 5

    ball.update()
    # Position should move by velocity
    assert ball.x == pytest.approx(10)
    assert ball.y == pytest.approx(5)
    # Velocity should be reduced by friction
    assert ball.vx == pytest.approx(10 * ball.friction)
    assert ball.vy == pytest.approx(5 * ball.friction)


def test_ball_wall_collision() -> None:
    """Test that ball bounces correctly off walls."""
    width, height = 100, 100
    ball = Ball(95, 50, radius=10)
    ball.vx = 5
    ball.vy = 0
    ball.handle_wall_collision(width, height)
    # Ball should bounce back
    assert ball.vx == pytest.approx(-5 * ball.bounce)
    # Ball x-position should be at max allowed
    assert ball.x == width - ball.radius

    ball = Ball(5, 50, radius=10)
    ball.vx = -5
    ball.handle_wall_collision(width, height)
    assert ball.vx == pytest.approx(5 * ball.bounce)
    assert ball.x == ball.radius


def test_car_move() -> None:
    """Test that Car moves correctly with input deltas."""
    car = Car(0, 0, speed=2)
    car.move(1, 0)
    assert car.x == 2
    assert car.y == 0

    car.move(0, -1)
    assert car.x == 2
    assert car.y == -2

    # Test rectangle
    rect = car.get_rect()
    assert rect == (2, -2, car.width, car.height)
