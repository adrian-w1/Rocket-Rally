# SPDX-License-Identifier: Apache-2.0
# Copyright 2025 Projektpraktikum Python.
"""Physics logic for game objects: Walls, goals, ball, and car."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import pygame

if TYPE_CHECKING:
    from pygame.sprite import Group

Vector2 = pygame.math.Vector2


class WallSprite(pygame.sprite.Sprite):
    """A wall to define the play area."""

    def __init__(
        self, x: int, y: int, width: int, height: int, color: tuple[int, int, int] = (80, 80, 80)
    ) -> None:
        """Initialize a wall sprite.

        Args:
            x: float (x starting position)
            y: float (y starting position)
            width: int (of wall)
            height: int (of wall)
            color: tuple[int, int, int]
        """
        pygame.sprite.Sprite.__init__(self)

        self.image = pygame.Surface((width, height))
        self.image.fill(color)
        self.rect = self.image.get_rect(topleft=(x, y))
        self.mask = pygame.mask.from_surface(self.image)


def create_screen_walls(
    screen_width: int, screen_height: int, wall_width: int = 20, h_factor: float = 0.35
) -> Group[WallSprite]:
    """Create 4 wall sprites around the edges of the screen.

    Args:
        screen_width: int
        screen_height: int
        wall_width: int
        h_factor: float

    h(eight)_factor: screen_height * h_factor => height of wall above goal and beneath.
    To create group of walls: walls = create_screen_walls(screen_width, screen_height).
    """
    walls: Group[WallSprite] = pygame.sprite.Group()

    # Top wall
    walls.add(WallSprite(0, 0, screen_width, wall_width))
    # Bottom wall
    walls.add(WallSprite(0, screen_height - wall_width, screen_width, wall_width))
    # Left top wall
    walls.add(WallSprite(0, 0, wall_width, round(screen_height * h_factor)))
    # Left bottom wall
    walls.add(
        WallSprite(0, round(screen_height * 0.65), wall_width, round(screen_height * h_factor))
    )
    # left wall behind goal
    walls.add(WallSprite(0, round(screen_height * h_factor), 5, round(screen_height * 0.3)))
    # Right top wall
    walls.add(WallSprite(screen_width - wall_width, 0, wall_width, round(screen_height * h_factor)))
    # Right bottom wall
    walls.add(
        WallSprite(
            screen_width - wall_width,
            round(screen_height * 0.65),
            wall_width,
            round(screen_height * h_factor),
        )
    )
    # right wall behind goal
    walls.add(
        WallSprite(screen_width - 5, round(screen_height * 0.35), 5, round(screen_height * 0.3))
    )
    return walls


class GoalSprite(pygame.sprite.Sprite):
    """A goal sprite."""

    def __init__(
        self, x: int, y: int, width: int, height: int, color: tuple[int, int, int] = (80, 80, 80)
    ) -> None:
        """Initialize a goal sprite.

        Args:
            x: float (x starting position)
            y: float (y starting position)
            width: int (of wall)
            height: int (of wall)
            color: tuple[int, int, int]
        """
        pygame.sprite.Sprite.__init__(self)

        self.image = pygame.Surface((width, height))
        self.image.fill(color)
        self.rect = self.image.get_rect(topleft=(x, y))
        self.mask = pygame.mask.from_surface(self.image)

    def check_for_goal(self, ball: BallSprite) -> bool:
        """Checks if a goal has been scored and return bool."""
        return bool(pygame.sprite.collide_mask(self, ball))
        # NOTE: Atm goals are not counted, only the game is reseted


def create_goals(screen_width: int, screen_height: int, goal_width: int = 20) -> Group[GoalSprite]:
    """Create two goals on the left and right side of the screen.

    Args:
        screen_width: int
        screen_height: int
        goal_width: int, should be same as wall width
    """
    goals: Group[GoalSprite] = pygame.sprite.Group()

    # left goal
    goals.add(GoalSprite(0, round(screen_height * 0.3), goal_width, round(screen_height * 0.4)))
    # right goal
    goals.add(
        GoalSprite(
            screen_width - goal_width,
            round(screen_height * 0.3),
            goal_width,
            round(screen_height * 0.4),
        )
    )

    return goals


class BallSprite(pygame.sprite.Sprite):
    """A ball with friction, bouncing, and collisions."""

    def __init__(self, x: float, y: float, image: pygame.Surface) -> None:
        """Initialize a ball sprite.

        Args:
            x: float (x position)
            y: float (y position)
            image: str (import scaled png)

        To use other png adjust the path in the constructor function, source is in assets folder.
        To create a ball: ball = BallSprite(x position, y position).
        """
        pygame.sprite.Sprite.__init__(self)

        # Load ball png
        self.image = image

        # Create pixel mask
        self.mask: pygame.mask.Mask = pygame.mask.from_surface(self.image)
        # Create rectangle
        self.rect: pygame.Rect = self.image.get_rect(center=(int(x), int(y)))
        # Physics parameters
        self.pos: Vector2 = Vector2(x, y)
        self.vel: Vector2 = Vector2(0.0, 0.0)
        self.friction: float = 0.99
        self.bounce: float = 0.9

        # Source for understanding pixel masks: https://www.youtube.com/watch?v=tJiKYMQJnYg and
        # https://www.pygame.org/docs/ref/sprite.html#pygame.sprite.Group

    def update(self) -> None:
        """Update position and apply friction to velocity."""
        self.pos += self.vel
        self.vel *= self.friction
        self.rect.center = (int(self.pos.x), int(self.pos.y))

    def handle_ball_wall_collisions(self, walls: Group[WallSprite]) -> None:
        """Resolve collisions between the ball and wall sprites using the mask of the ball."""
        # Check for mask-based collisions using spritecollide
        # AI helped with brainstorming which parameters have to be calculated
        # dokill deletes a sprite (here wall) if it collides with another -> Maybe use for goals?
        hits = pygame.sprite.spritecollide(
            self, walls, dokill=False, collided=pygame.sprite.collide_mask
        )
        if not hits:
            return

        for wall in hits:
            # Calculate distance between ball mask and wall,
            #  then check for overlap and add first pixel that overlaps to overlap
            offset = (
                wall.rect.left - self.rect.left,
                wall.rect.top - self.rect.top,
            )
            overlap = self.mask.overlap(wall.mask, offset)
            if overlap is None:
                continue

            # Calculate collision depth along x axis
            depths_x = min(
                abs(self.rect.right - wall.rect.left),
                abs(self.rect.left - wall.rect.right),
            )

            # Calculate collision depth along y axis
            depths_y = min(
                abs(self.rect.bottom - wall.rect.top),
                abs(self.rect.top - wall.rect.bottom),
            )

            # Push ball out of wall along collision in the axis with least depths
            if depths_x < depths_y:
                # Horizontal push
                if self.rect.centerx > wall.rect.centerx:
                    # Ball is right of wall: push right
                    self.pos.x = float(wall.rect.right + self.rect.width / 2)
                else:
                    # Ball is left of wall: push left
                    self.pos.x = float(wall.rect.left - self.rect.width / 2)

                self.vel.x *= -self.bounce

            else:
                # Vertical push
                if self.rect.centery > wall.rect.centery:
                    # Ball is below wall: push down
                    self.pos.y = float(wall.rect.bottom + self.rect.height / 2)
                else:
                    # Ball is above wall: push up
                    self.pos.y = float(wall.rect.top - self.rect.height / 2)

                self.vel.y *= -self.bounce

            # Update position of ball (not actually a rectangle since using masks)
            self.rect.center = (int(self.pos.x), int(self.pos.y))


# Car sprite is based on this: https://stackoverflow.com/questions/62240557/how-could-i-make-a-basic-car-physics-in-pygame
class CarSprite(pygame.sprite.Sprite):
    """Car Sprite with basic acceleration and turning."""

    def __init__(
        self,
        x: float,
        y: float,
        car_image: pygame.Surface,
        rotations: int = 360,
    ) -> None:
        """Create a car sprite with pre-rotated images.

        Args:
            x: float, starting positions
            y: float
            car_image: pygame.Surface
            rotations: int, number of possible car positions in one rotation
        The base car image must face upwards.
        """
        pygame.sprite.Sprite.__init__(self)

        # Calculate pre rotated images and put in rot_img
        self.rot_img: list[pygame.Surface] = []
        self.min_angle: float = 360.0 / rotations

        for i in range(rotations):
            rotated_image = pygame.transform.rotozoom(
                car_image,
                360.0 - 90.0 - (i * self.min_angle),
                1.0,
            )
            self.rot_img.append(rotated_image)

        # Convert to radians for heading math
        self.min_angle = math.radians(self.min_angle)

        self.image: pygame.Surface = self.rot_img[0]
        self.mask: pygame.mask.Mask = pygame.mask.from_surface(self.image)
        self.rect: pygame.Rect = self.image.get_rect(center=(int(x), int(y)))

        # Physics parameters
        self.max_speed: float = 8.0
        self.max_reverse_speed: float = 4.0
        self.heading: float = 0.0  # the direction where the car is looking
        self.speed: float = 0.0  # how fast the car is moving, always positive

        # vector with lenght speed and points into direction of heading
        self.velocity: pygame.math.Vector2 = pygame.math.Vector2(0.0, 0.0)
        self.position: pygame.math.Vector2 = pygame.math.Vector2(x, y)
        self.friction: float = 0.99

    def turn(self, angle_degrees: float) -> None:
        """Turn the car by given degrees.

        Positive angle is anti-clockwise.
        Steering automatically inverts when moving backwards.
        """
        if abs(self.speed) < 0.05:
            return  # no turning while stationary

        # Invert steering when moving backwards
        steer_sign: float = -1.0 if self.speed < 0 else 1.0

        speed_factor: float = min(abs(self.speed) / self.max_speed, 1.0)

        self.heading += steer_sign * math.radians(angle_degrees) * speed_factor

        self.heading %= 2 * math.pi

        image_index: int = int(self.heading / self.min_angle) % len(self.rot_img)
        if self.image is not self.rot_img[image_index]:
            center = self.rect.center
            self.image = self.rot_img[image_index]
            self.rect = self.image.get_rect(center=center)

    def accelerate(self, amount: float) -> None:
        """Increase speed forwards or backwards."""
        self.speed += amount

        if self.speed > self.max_speed:
            self.speed = self.max_speed
        elif self.speed < -self.max_reverse_speed:
            self.speed = -self.max_reverse_speed

    def brake(self) -> None:
        """Slow the car down."""
        self.speed *= 0.5
        if abs(self.speed) < 0.1:
            self.speed = 0.0

    def update(self) -> None:
        """Update car position and velocity."""
        self.velocity.from_polar((self.speed, math.degrees(self.heading)))
        self.speed *= self.friction
        self.position += self.velocity
        self.rect.center = (round(self.position.x), round(self.position.y))

    def update_from_pos(self) -> None:
        """Update heading etc."""
        image_index: int = int(self.heading / self.min_angle) % len(self.rot_img)
        if self.image is not self.rot_img[image_index]:
            center = self.rect.center
            self.image = self.rot_img[image_index]
            self.rect = self.image.get_rect(center=center)

        self.rect.center = (round(self.position.x), round(self.position.y))

    # NOTE: currently using the rectangle of the car, in future: image mask for pixel collisions
    def handle_car_wall_collision(self, walls: Group[WallSprite]) -> None:
        """Rectangle based collision between car and wall sprites."""
        for wall in walls:
            if not self.rect.colliderect(wall.rect):
                continue

            # calculate offset for each wall
            dx_right = self.rect.right - wall.rect.left
            dx_left = wall.rect.right - self.rect.left
            dy_bottom = self.rect.bottom - wall.rect.top
            dy_top = wall.rect.bottom - self.rect.top

            # check which wall is closest = collision
            min_dx = min(dx_right, dx_left)
            min_dy = min(dy_bottom, dy_top)

            # Push car out of wall along smallest collision axis
            if min_dx < min_dy:
                # Horizontal collision
                if dx_right < dx_left:
                    # Hit right wall
                    self.position.x -= dx_right
                else:
                    # Hit left wall
                    self.position.x += dx_left

                self.velocity.x = -self.velocity.x * 0.3  # add bounce  NOTE: currently overwritten

            else:
                # Vertical collision
                if dy_bottom < dy_top:
                    # Hit bottom wall
                    self.position.y -= dy_bottom
                else:
                    # Hit top wall
                    self.position.y += dy_top

                self.velocity.y = -self.velocity.y * 0.3

            # Sync rectangle & speed
            self.rect.center = (round(self.position.x), round(self.position.y))
            self.speed = self.velocity.length()

    # behaves a bit weird at the moment because mask collision and rotating car
    # AI suggested this approach
    def handle_car_ball_collision(self, ball: BallSprite) -> None:
        """Resolve collisions between a car and the ball using their masks."""
        # Check mask overlap
        offset = (ball.rect.left - self.rect.left, ball.rect.top - self.rect.top)
        if self.mask.overlap(ball.mask, offset) is None:
            return  # No collision

        # Calculate push direction from car center to ball
        delta = ball.pos - self.position
        if delta.length() == 0:
            delta = pygame.math.Vector2(0.1, 0.1)
        push_dir = delta.normalize()

        # Push ball out of the car
        overlap_distance = 5.0
        ball.pos += push_dir * overlap_distance
        ball.rect.center = (round(ball.pos.x), round(ball.pos.y))

        # Transfer component of car velocity along push direction
        car_velocity_along_push = self.velocity.dot(push_dir)
        ball.vel += push_dir * car_velocity_along_push * 0.3


# for now also rectangle based, NOT a car method just a function to call
def handle_all_car_collisions(car_group: pygame.sprite.Group[CarSprite]) -> None:
    """Rectangle based collision for all cars in a group. Iterates over all pairs of cars.

    Args:
        car_group: Pygame sprite group containing CarSprite objects.
    """
    cars = list(car_group.sprites())

    for i in range(4):
        car_a = cars[i]
        for j in range(i + 1, 4):
            car_b = cars[j]

            if not car_a.rect.colliderect(car_b.rect):  # check for sprite collision
                continue

            # calculate offset for each side of the cars
            dx_left = car_a.rect.right - car_b.rect.left
            dx_right = car_b.rect.right - car_a.rect.left
            dy_top = car_a.rect.bottom - car_b.rect.top
            dy_bottom = car_b.rect.bottom - car_a.rect.top

            # check which sides are closest of the two cars
            min_dx = min(dx_left, dx_right)
            min_dy = min(dy_top, dy_bottom)

            bounce = 0.5

            # push the cars out of eachother
            if min_dx < min_dy:
                # Horizontal collision
                if dx_left < dx_right:
                    # car_a hit car_b on the left
                    car_a.position.x -= min_dx / 2
                    car_b.position.x += min_dx / 2
                else:
                    # car_a hit car_b on the right
                    car_a.position.x += min_dx / 2
                    car_b.position.x -= min_dx / 2

                car_a.velocity.x *= -bounce
                car_b.velocity.x *= -bounce

            else:
                # Vertical collision
                if dy_top < dy_bottom:
                    # car_a hit car_b on top
                    car_a.position.y -= min_dy / 2
                    car_b.position.y += min_dy / 2
                else:
                    # car_a hit car_b on bottom
                    car_a.position.y += min_dy / 2
                    car_b.position.y -= min_dy / 2

                car_a.velocity.y *= -bounce
                car_b.velocity.y *= -bounce

            # Sync rectangles & speeds
            car_a.rect.center = (round(car_a.position.x), round(car_a.position.y))
            car_b.rect.center = (round(car_b.position.x), round(car_b.position.y))
            car_a.speed = car_a.velocity.length()
            car_b.speed = car_b.velocity.length()


def reset_game(
    screen_width: int,
    screen_height: int,
    ball_image: pygame.Surface,
    car_group: Group[CarSprite],
    start_positions: list[tuple[int, int]],
) -> BallSprite:
    """Creates a new ball and resets car positions.

    Args:
        screen_width: int
        screen_height: int,
        ball_image: pygame.Surface,
        car_group: Group[CarSprite],
        start_positions: list[tuple[int, int]]

    Returns:
        ball: BallSprite
    """
    ball = BallSprite(x=screen_width // 2, y=screen_height // 2, image=ball_image)
    for car, (x, y) in zip(car_group, start_positions, strict=True):
        car.position.update(x, y)
        car.velocity.update(0.0, 0.0)
        car.speed = 0.0
        car.heading = 0.0
        car.rect.center = (round(x), round(y))
    return ball
