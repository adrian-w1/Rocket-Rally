# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: MIT
"""Pytest tests for logic.py."""

from __future__ import annotations

import math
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
    apply_boost_to_car,
    detect_goal_side,
    generate_rotations,
    handle_all_car_collisions,
    reset_game,
)

if TYPE_CHECKING:
    from collections.abc import Generator


# following these tutorials:
# https://www.youtube.com/watch?v=EIV_ixKGPmc
# https://medium.com/infosecmatrix/best-practices-for-writing-unit-tests-in-python-cd1da23d3b79

# AI helped with brainstorming what could be tested


@pytest.fixture(scope='session', autouse=True)
def pygame_init() -> Generator[None, None, None]:
    """Initialize pygame once for the test session.

    Logic tests only require pygame modules (Surface, mask, time). Window not created.
    Written with help of LLM.
    """
    os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
    pygame.init()
    yield
    pygame.quit()


# --- fixtures for game objects ---
# object creation is tested in gui tests
@pytest.fixture
def surface() -> pygame.Surface:
    """Provides a rectangular pygame Surface for object images.."""
    return pygame.Surface((10, 10))


@pytest.fixture
def wall() -> WallSprite:
    """Provides a rectangular pygame sprite wall."""
    return WallSprite(x=10, y=10, width=20, height=100)


@pytest.fixture
def goal() -> GoalSprite:
    """Provides a goal."""
    return GoalSprite(x=20, y=20, width=20, height=60)


@pytest.fixture
def ball(surface: pygame.Surface) -> BallSprite:
    """Provides a pygame sprite ball."""
    img = surface
    return BallSprite(x=100.0, y=100.0, image=img)


@pytest.fixture
def boost(surface: pygame.Surface) -> BoostSprite:
    """Provides a boost sprite instance."""
    img = surface
    return BoostSprite(x=100, y=100, image=img, respawn_time=5.0)


@pytest.fixture
def car() -> CarSprite:
    """Provides a car sprite instance."""
    img = pygame.Surface((20, 40))
    return CarSprite(x=100.0, y=100.0, car_image=img)


class TestBoost:
    """Test boost functionality."""

    @pytest.fixture(autouse=True)
    def mock_time(self) -> Generator[None, None, None]:
        """Mocks the time passed until boost is reactivated.

        Written with help of LLM.
        """
        with patch('pygame.time.get_ticks', return_value=1000):
            yield

    def test_boost_defaults(self, boost: BoostSprite) -> None:
        """BoostSprite should start active without a respawn timer."""
        assert boost.active is True
        assert boost.has_respawn_timer is False
        assert boost.respawn_time == 5.0

    def test_boost_deactivate_and_respawn_time(self, boost: BoostSprite) -> None:
        """Check if boost is deactivated correctly for the set timer."""
        boost.deactivate()

        assert boost.active is False

        with patch('pygame.time.get_ticks', return_value=5999):
            assert boost.check_respawn() is False
        with patch('pygame.time.get_ticks', return_value=6000):
            assert boost.check_respawn() is True

    def test_boost_respawn_resets_state(self, boost: BoostSprite) -> None:
        """After respawn boost should be active and no timer set."""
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

    def test_wall_sprite_correct_position(self, wall: WallSprite) -> None:
        """Ensure wall is initialized at correct position."""
        assert wall.rect.topleft == (10, 10)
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

    # written with LLM
    @pytest.mark.parametrize(
        ('left', 'right', 'expected'),
        [
            (True, False, 'left'),
            (False, False, None),
            (True, True, 'left'),  # left should be checked first,
            # shouldnt actually be possible as there is only one ball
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

        assert ball.vel.x == (10.0 * initial_friction)
        assert ball.pos.x == (110.0)
        assert ball.rect.centerx == 110

    def test_rebound_on_wall_x(self, ball: BallSprite, wall: WallSprite) -> None:
        """Ensure ball rebounds on wall with correct velocity change.

        Velocity x should be reversed and scaled by bounce factor, y remain unchanged.
        """
        ball.vel = pygame.Vector2(10.0, 5.0)

        wall.rect.topleft = (100, 90)
        walls = pygame.sprite.Group(wall)

        ball.handle_ball_wall_collisions(walls)

        assert ball.vel.x == (-10.0 * ball.bounce)
        assert ball.vel.y == (5.0)

        assert ball.pos.x == (95.0)
        assert ball.rect.centerx == 95

    def test_rebound_on_wall_y(self, ball: BallSprite, wall: WallSprite) -> None:
        """Ensure ball rebounds on wall with correct velocity change.

        Velocity y should be reversed and scaled by bounce factor, x remain unchanged.
        """
        ball.vel = pygame.Vector2(5.0, 10.0)

        wall.rect.topleft = (90, 100)
        walls = pygame.sprite.Group(wall)

        ball.handle_ball_wall_collisions(walls)

        assert ball.vel.x == (5.0)
        assert ball.vel.y == (-10.0 * ball.bounce)

        assert ball.pos.y == (95.0)
        assert ball.rect.centery == 95

    def test_equal_overlap(self, ball: BallSprite, wall: WallSprite) -> None:
        """Check if ball wall collision is resolved correctly with equal overlap on each axis.

        Ball should be resolved along y-axis only.
        """
        ball.pos.update(8, 8)
        ball.rect.center = (8, 8)
        ball.vel.update(1.0, 1.0)

        walls = pygame.sprite.Group(wall)
        ball.handle_ball_wall_collisions(walls)

        assert ball.vel.x == (1.0)
        assert ball.vel.y == (-1.0 * ball.bounce)


class TestCar:
    """Test car functionality."""

    # --- image selection ---
    @pytest.fixture
    def car_mult_images(self, surface: pygame.Surface) -> CarSprite:
        """Creates a car with 3 images for testing image indexing."""
        img0 = surface
        img1 = pygame.Surface((20, 20))
        img2 = pygame.Surface((30, 30))

        car = CarSprite(100, 100, img0)
        car.rot_img = [img0, img1, img2]
        car.rot_masks = [
            MagicMock(spec=pygame.mask.Mask) for _ in range(3)
        ]  # LLM help with the Mock

        car.min_angle = 1.0
        car.image = img0
        car.mask = car.rot_masks[0]

        car.rect = car.image.get_rect(center=(100, 100))

        return car

    @pytest.fixture
    def car_fake_mask(self, car: CarSprite) -> CarSprite:
        """Car with a mocked mask that always gives an overlap."""
        fake_mask = MagicMock()
        fake_mask.overlap.return_value = (0, 0)
        car.mask = fake_mask
        return car

    @pytest.fixture
    def car_mask_no_overlap(self, car: CarSprite) -> CarSprite:
        """Car with a mocked mask that doesnt give an overlap."""
        fake_mask = MagicMock()
        fake_mask.overlap.return_value = None
        car.mask = fake_mask
        return car

    def test_choose_correct_image(
        self,
        car_mult_images: CarSprite,
    ) -> None:
        """Check if the correct image for the updated index is chosen.

        Car center should always stay at the same position.
        """
        car = car_mult_images
        # heading/min_angle -> index 1
        car.heading = 1.1
        car.choose_correct_image()

        assert car.image is car.rot_img[1]
        assert car.mask is car.rot_masks[1]

        car.heading = 0.9
        car.choose_correct_image()

        assert car.image is car.rot_img[0]
        assert car.mask is car.rot_masks[0]

    def test_image_select_no_center_change(self, car_mult_images: CarSprite) -> None:
        """When choosing an image the rect center shouldnt move."""
        car = car_mult_images
        car.heading = 1.1
        original_center = car.rect.center
        car.choose_correct_image()

        assert car.rect.center == original_center

    # --- turning ---
    def test_no_turning_stationary(self, car: CarSprite) -> None:
        """Car shouldnt be able to turn at low speeds."""
        car.heading = 4
        car.speed = 0.049
        car.turn(4)

        assert car.heading == 4

        car.heading = 4
        car.speed = 0.05
        car.turn(4)

        assert car.heading != 4

    def test_turning_invert(self, car: CarSprite) -> None:
        """Turning should invert direction when the car is reversing."""
        car.heading = 0.0
        car.speed = 1.0
        car.turn(10.0)
        forward_heading = car.heading
        assert forward_heading > 0.0

        car.heading = 0.0
        car.speed = -1.0
        car.turn(10.0)
        reverse_heading = car.heading

        # Reverse turn should go the other way; after modulo it becomes close to 2*pi.
        assert reverse_heading > forward_heading
        assert reverse_heading > math.pi

    def test_heading_range(self, car: CarSprite) -> None:
        """Heading should always stay in the range [0, 2*pi) after turning."""
        car.base_max_speed = 5.5
        car.speed = 3.0

        car.heading = (2 * math.pi) - 0.01
        car.turn(10.0)

        assert 0.0 <= car.heading < 2 * math.pi

    # --- speed limits ---
    def test_speed_limit(self, monkeypatch: pytest.MonkeyPatch, car: CarSprite) -> None:
        """Set the speed limit and check if accelerating overshoots it."""
        monkeypatch.setattr(car, '_current_max_speed', lambda: (5.5, 3.5))

        car.speed = 5.4
        car.accelerate(100.0)

        assert car.speed == 5.5

    def test_speed_limit_reverse(self, monkeypatch: pytest.MonkeyPatch, car: CarSprite) -> None:
        """Set the speed limit and check if accelerating overshoots it."""
        monkeypatch.setattr(car, '_current_max_speed', lambda: (5.5, 3.5))

        car.speed = -3.4
        car.accelerate(-100.0)

        assert car.speed == -3.5

    def test_speed_limit_after_boost(self, car: CarSprite) -> None:
        """Ensure the car speed gets capped again if boosting ends.

        Checks different paths of what the max speed could be depending on
        moving direction and boosting. Accelerate method needs to be called to cap speed,
        so if nothing is pressed the car just rolls out as intendet.
        """
        car.base_max_speed = 5.5
        car.boost_speed_bonus = 3
        car.boost_in_use = True
        car.boost_amount = 1

        car.base_reverse_speed = 3.5
        car.boost_speed_bonus_rev = 2

        car.accelerate(100.0)
        assert car.speed == 8.5

        car.speed = 0
        car.accelerate(-100)
        assert car.speed == -5.5

        car.boost_in_use = False
        car.accelerate(0.0)
        assert car.speed == -3.5

    # --- boosting ---
    def test_car_boosting_direction(self, car: CarSprite, monkeypatch: pytest.MonkeyPatch) -> None:
        """Checks if the boosting direction is correct at low speeds.

        When absolut speed < 0.05 car should always boost forward no matter what the last input was.
        """
        monkeypatch.setattr(car, '_current_max_speed', lambda: (5.5, 5.5))
        car.speed = 0.04
        car.boost_amount = 1
        car.input_direction = 1
        car.use_boost(60)
        assert car.speed == car.base_max_speed

        car.speed = -0.04
        car.boost_amount = 1
        car.input_direction = -1
        car.use_boost(60)
        assert car.speed == car.base_max_speed

    def test_boost_amount_and_accelerate(
        self, car: CarSprite, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Ensure boost consumation and acceleration.

        Boost amount should derease based on dt, set the boosting flag, and call accelerate.
        """
        accelerate = MagicMock()
        monkeypatch.setattr(
            car, 'accelerate', accelerate
        )  # from here: https://www.youtube.com/watch?v=EIV_ixKGPmc

        car.speed = 1.0
        car.input_direction = 1
        car.boost_in_use = False
        car.boost_amount = 1.0
        car.boost_consumption = 1.0
        car.boost_acc = 10.0

        car.use_boost(0.5)

        assert car.boost_in_use is True
        assert car.boost_amount == 0.5
        accelerate.assert_called_once_with(10.0 * 0.5 * 1)

    def test_empty_boost(self, car: CarSprite, monkeypatch: pytest.MonkeyPatch) -> None:
        """If boost empty no boost."""
        accelerate = MagicMock()
        monkeypatch.setattr(car, 'accelerate', accelerate)

        car.boost_in_use = True
        car.boost_amount = 0.0

        car.use_boost(0.1)

        assert car.boost_in_use is False
        accelerate.assert_not_called()

    def test_boost_applied_to_right_car(self) -> None:
        """Boost should only be applied to cars with boost input.

        This Test was written with the help of AI.
        """
        car = MagicMock(spec=CarSprite)
        other_car = MagicMock(spec=CarSprite)

        car.boost_in_use = True
        other_car.boost_in_use = False

        group = MagicMock()
        group.sprites.return_value = [car, other_car]

        apply_boost_to_car(group, tick_rate=60)

        car.use_boost.assert_called_once_with(1 / 60)
        other_car.use_boost.assert_not_called()

    # --- car ball collisions ---
    def test_vel_transfer_car_ball(
        self,
        ball: BallSprite,
        car_fake_mask: CarSprite,
    ) -> None:
        """Ensure ball gains velocity from car.

        First branch of the method -> Car transfers velocity to ball.
        """
        # normal is (1, 0).
        car = car_fake_mask
        car.rect.topleft = (0, 0)
        car.position.update(0.0, 0.0)
        car.velocity = pygame.Vector2(10.0, 5.0)
        car.speed = car.velocity.length()

        ball.pos.update(10.0, 0.0)
        ball.rect.center = (10, 0)
        ball.vel.update(0.0, 0.0)

        car.handle_car_ball_collision(ball)

        # see logic file for calculations:
        # car_impact_speed = 10*1 + 5*0 = 10 (with .dot)
        # 1) ball_vel = normal * car_impact_speed * 0.4 = (4, 0)
        # 2) kick_strenght = car_impact_speed * 1.4 = 14 with normal (14, 0)
        # 3) All togehter (4, 0) + (14, 0) = (18, 0)
        assert ball.vel.x == (18.0)
        assert ball.vel.y == (0.0)

    def test_ball_reflects_when_car_moving_away_from_ball(
        self,
        ball: BallSprite,
        car_fake_mask: CarSprite,
    ) -> None:
        """Check correct vel transfer if the ball hits back of car.

        Tests the second possible branch of the car/ball collision method,
        when the car is moving away from the ball and the ball hits the back of the car.
        Ball should not take vel from car but reflect.
        """
        car = car_fake_mask
        car.rect.topleft = (0, 0)
        car.position.update(0.0, 0.0)
        car.velocity = pygame.Vector2(1.0, 0.0)
        car.speed = car.velocity.length()

        ball.pos.update(-10.0, 0.0)
        ball.rect.center = (-10, 0)
        ball.vel.update(10.0, 0.0)

        car.handle_car_ball_collision(ball)

        # normal is (-1,0).
        # 1) reflected vel: (10,0) -> (-10,0) -> *0.6 = (-6,0)
        # 2) plus normal*(speed*0.2) = (-1,0)*(0.2) = (-0.2,0)
        assert ball.vel.x == (-6.2)
        assert ball.vel.y == (0.0)

    # --- car wall collisions --- # written with LLM help which values should be asserted
    def test_car_wall_collision(
        self, car_fake_mask: CarSprite, wall: WallSprite, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Happy path: If rects overlap and masks overlap, car should be moved and synced."""
        walls = pygame.sprite.Group(wall)  # necessary for collision check

        car = car_fake_mask
        car.position.update(wall.rect.centerx, wall.rect.centery)
        car.update_from_pos()

        before_pos = car.position.copy()
        before_speed = car.speed

        fake_position_update = MagicMock(side_effect=car.update_from_pos)
        monkeypatch.setattr(car, 'update_from_pos', fake_position_update)

        car.handle_car_wall_collision(walls)

        fake_position_update.assert_called_once()
        assert car.speed == car.velocity.length()

        assert car.speed >= 0.0
        assert car.speed != before_speed or car.position != before_pos

    def test_collision_skip_when_no_overlap(
        self, car: CarSprite, wall: WallSprite, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Failure check: No rectangle overlap should skip collision resolution."""
        walls = pygame.sprite.Group(wall)

        car.position.update(0.0, 0.0)
        car.update_from_pos()
        wall.rect.topleft = (1000, 1000)

        before_pos = car.position.copy()
        before_vel = car.velocity.copy()
        before_speed = car.speed

        update_position = MagicMock(side_effect=car.update_from_pos)
        monkeypatch.setattr(car, 'update_from_pos', update_position)

        car.handle_car_wall_collision(walls)

        update_position.assert_not_called()
        assert car.position == before_pos
        assert car.velocity == before_vel
        assert car.speed == before_speed

    # --- car car collision ---
    def test_no_mask_overlap(
        self,
        car_mask_no_overlap: CarSprite,
    ) -> None:
        """If there is a rect collision but no mask overlap the resolver should be skipped."""
        car_a = car_mask_no_overlap
        car_b = car_mask_no_overlap.__class__(100, 100, car_a.image, rotations=1)

        before_a = car_a.position.copy()
        before_b = car_b.position.copy()

        group = pygame.sprite.Group(car_a, car_b)
        handle_all_car_collisions(group)

        assert car_a.position == before_a
        assert car_b.position == before_b

    def test_car_car_collision_resolves_and_syncs(
        self,
        car_fake_mask: CarSprite,
    ) -> None:
        """Check if collison between two cars facing each other is resolved and applied correctly.

        After collision the cars position should also be synced.
        """
        car_a = car_fake_mask
        car_b = car_fake_mask.__class__(100, 100, car_a.image, rotations=1)

        car_a.velocity = pygame.Vector2(5, 0)
        car_b.velocity = pygame.Vector2(-5, 0)
        before_dist = (car_b.position - car_a.position).length()

        group = pygame.sprite.Group(car_a, car_b)
        handle_all_car_collisions(group)

        after_dist = (car_b.position - car_a.position).length()

        assert after_dist > before_dist
        assert car_a.velocity == pygame.Vector2(4.8, 0)  # Values calculated by LLM
        assert car_b.velocity == pygame.Vector2(-4.975, 0)


# --- reset game ---
def test_reset_game_calls_update_once(
    ball: BallSprite,
    car: CarSprite,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Check if reset functions calls update functions correctly."""
    car_group = pygame.sprite.Group(car)

    fake_position_update = MagicMock()
    monkeypatch.setattr(car, 'update_from_pos', fake_position_update)

    reset_game(
        ball=ball,
        car_group=car_group,
        ball_start_position=(100, 200),
        start_positions=[(10, 10)],
        start_angles=[0.0],
    )

    fake_position_update.assert_called_once()
    assert ball.vel == pygame.Vector2(0.0, 0.0)
    assert ball.pos == pygame.Vector2(100, 200)
    assert car.boost_amount == 0


# ---rotation generation---
def test_generate_rotations_returns_images_and_masks_matching_lengths(
    surface: pygame.Surface,
) -> None:
    """Check if the correct amount of images and masks are created.

    Each image should be different.
    """
    base = surface

    rotations = 4
    images, masks = generate_rotations(base, rotations=rotations)

    assert len(images) == rotations
    assert len(masks) == rotations

    # Following two asserts written with LLM
    # check for distinct surfaces
    assert len({id(img) for img in images}) == rotations

    # check img and mask match
    for img, mask in zip(images, masks, strict=True):
        assert mask.get_size() == img.get_size()
