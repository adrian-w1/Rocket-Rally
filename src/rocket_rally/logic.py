# SPDX-License-Identifier: Apache-2.0
# Copyright 2025 Projektpraktikum Python.
"""Physics logic for game objects: base class, Ball, and Car."""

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
    screen_width: int, screen_height: int, wall_width: int = 10
) -> Group[WallSprite]:
    """Create 4 wall sprites around the edges of the screen.

    To create group of walls: walls = create_screen_walls(screen_width, screen_height).
    """
    walls: Group[WallSprite] = pygame.sprite.Group()

    # Bottom wall
    walls.add(WallSprite(0, 0, screen_width, wall_width))
    # Top wall
    walls.add(WallSprite(0, screen_height - wall_width, screen_width, wall_width))
    # Left wall
    walls.add(WallSprite(0, 0, wall_width, screen_height))
    # Right wall
    walls.add(WallSprite(screen_width - wall_width, 0, wall_width, screen_height))

    return walls


class BallSprite(pygame.sprite.Sprite):
    """A ball with friction, bouncing, and collisions."""

    def __init__(self, x: float, y: float, image_path: str = 'assets/icon.png') -> None:
        """Initialize a ball sprite.

        Args:
            x: float (x position)
            y: float (y position)
            image_path: str

        To use other png adjust the path in the constructor function, source is in assets folder.
        To create a ball: ball = BallSprite(x position, y position).
        """
        pygame.sprite.Sprite.__init__(self)

        # Load ball png
        self.image = pygame.image.load(image_path).convert_alpha()
        scale_factor = 0.2
        new_size = (
            int(self.image.get_width() * scale_factor),
            int(self.image.get_height() * scale_factor),
        )

        # Create pixel mask
        self.image = pygame.transform.smoothscale(self.image, new_size)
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

            # Resolve collision in the axis with smallest depths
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

            # Update position of ball (not actually a rectangle, sprite syntax)
            self.rect.center = (int(self.pos.x), int(self.pos.y))


# Car sprite rotation is based on this: https://stackoverflow.com/questions/62240557/how-could-i-make-a-basic-car-physics-in-pygame
class CarSprite(pygame.sprite.Sprite):
    """Car Sprite with basic acceleration, turning, braking and reverse."""

    def __init__(
        self,
        car_image: pygame.Surface,
        x: float,
        y: float,
        rotations: int = 360,
    ) -> None:
        """Create a car sprite with pre-rotated images.

        The base car image must point upwards (north).
        """
        pygame.sprite.Sprite.__init__(self)

        scale_factor: float = 0.3

        base_image = pygame.transform.smoothscale(
            car_image,
            (
                int(car_image.get_width() * scale_factor),
                int(car_image.get_height() * scale_factor),
            ),
        )
        # Calculate pre rotated images and put in rot_img
        self.rot_img: list[pygame.Surface] = []
        self.min_angle: float = 360.0 / rotations

        for i in range(rotations):
            rotated_image = pygame.transform.rotozoom(
                base_image,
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
        self.reversing: bool = False
        self.heading: float = 0.0  # radians
        self.speed: float = 0.0

        self.velocity: pygame.math.Vector2 = pygame.math.Vector2(0.0, 0.0)
        self.position: pygame.math.Vector2 = pygame.math.Vector2(x, y)
        self.friction: float = 0.75

    def turn(self, angle_degrees: float) -> None:
        """Turn the car by given degrees.

        Positive angle is anti-clockwise.
        Steering automatically inverts when reversing.
        """
        if abs(self.speed) < 0.05:
            return  # no turning while stationary

        # Invert steering when reversing
        steer_sign: float = -1.0 if self.reversing else 1.0

        speed_factor: float = min(abs(self.speed) / self.max_speed, 1.0)
        self.heading += steer_sign * math.radians(angle_degrees) * speed_factor
        self.heading %= 2 * math.pi  # Keep heading in [0, 2π)

        image_index: int = int(self.heading / self.min_angle) % len(self.rot_img)
        if self.image is not self.rot_img[image_index]:
            center = self.rect.center
            self.image = self.rot_img[image_index]
            self.rect = self.image.get_rect(center=center)
            # --- Update mask for collisions ---
            self.mask = pygame.mask.from_surface(self.image)

    def accelerate(self, amount: float) -> None:
        """Increase speed forward or backward."""
        self.speed += amount

        if self.speed > 0:
            self.speed = min(self.speed, self.max_speed)  # apply speed cap
        elif self.speed < 0:
            self.speed = max(self.speed, -self.max_reverse_speed)  # apply reverse speed cap

    def brake(self) -> None:
        """Slow the car down."""
        self.speed *= 0.5
        if abs(self.speed) < 0.1:
            self.speed = 0.0

    def reverse(self) -> None:
        """Toggle forward/reverse driving."""
        self.speed = 0.0
        self.reversing = not self.reversing  # flip forwards / backwards state

    def update(self) -> None:
        """Update car position and velocity."""
        # turns speed and angle into x,y vector
        self.velocity.from_polar((self.speed, math.degrees(self.heading)))
        self.position += self.velocity  # update position
        self.velocity *= self.friction  # apply friction
        self.rect.center = (round(self.position.x), round(self.position.y))  # update rectangle

    # inspired by the ball wall collision
    def handle_car_wall_collision(self, walls: Group[WallSprite]) -> None:
        """Resolve collisions between this car and wall sprites using pixel-perfect masks.

        Args:
            walls: Sprite group with the walls.
        """
        # Check for collisions between one car and walls using masks, then store hit walls in list
        hits = pygame.sprite.spritecollide(
            self, walls, dokill=False, collided=pygame.sprite.collide_mask
        )

        if not hits:
            return

        for wall in hits:
            # Offset between wall and car for mask overlap
            offset = (wall.rect.left - self.rect.left, wall.rect.top - self.rect.top)
            overlap = self.mask.overlap(wall.mask, offset)
            if overlap is None:
                continue

            # Compute overlap depth along each axis
            overlap_x = min(
                abs(self.rect.right - wall.rect.left), abs(self.rect.left - wall.rect.right)
            )
            overlap_y = min(
                abs(self.rect.bottom - wall.rect.top), abs(self.rect.top - wall.rect.bottom)
            )

            # Push car out along the axis of least depths
            if overlap_x < overlap_y:
                # Horizontal push
                if self.rect.centerx > wall.rect.centerx:
                    self.position.x = float(wall.rect.right + self.rect.width / 2)
                else:
                    self.position.x = float(wall.rect.left - self.rect.width / 2)
                self.speed *= -0.1  # bounce back effect
            else:
                # Vertical push
                if self.rect.centery > wall.rect.centery:
                    self.position.y = float(wall.rect.bottom + self.rect.height / 2)
                else:
                    self.position.y = float(wall.rect.top - self.rect.height / 2)
                self.speed *= -0.1

            # update sprite rectangle position
            self.rect.center = (round(self.position.x), round(self.position.y))

    def handle_car_ball_collision(self, ball: BallSprite) -> None:
        """Resolve collisions between a car and the ball using their masks.

        Args:
            ball: The BallSprite object.
        """
        # Check mask collision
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
