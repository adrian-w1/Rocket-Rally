# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Physics logic for game objects: base class, Ball, and Car."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class GameObject:
    """Base class for objects with position, velocity, and basic physics."""

    x: float
    y: float
    x_velocity: float = 0.0
    y_velocity: float = 0.0

    def update(self) -> None:
        """Update position based on velocity."""
        self.x += self.x_velocity
        self.y += self.y_velocity

    def apply_force(self, fx: float, fy: float) -> None:
        """Apply a force to the object by changing its velocity.

        Args:
            fx (float): Force in the x direction.
            fy (float): Force in the y direction.
        """
        self.x_velocity += fx
        self.y_velocity += fy


@dataclass
class Ball(GameObject):
    """Represents a 2D ball with friction, bouncing, and collisions."""

    radius: float = 15
    friction: float = 0.99
    bounce: float = 0.9

    def update(self) -> None:
        """Update position and apply friction to velocity."""
        super().update()
        self.x_velocity *= self.friction
        self.y_velocity *= self.friction

    def handle_ball_wall_collision(self, width: int, height: int) -> None:
        """Bounce off the boundaries of a rectangular area.

        Args:
            width (int): Width of the play area.
            height (int): Height of the play area.
        """
        # left wall
        if self.x - self.radius < 0:
            self.x = self.radius
            self.x_velocity *= -self.bounce
        # right wall
        if self.x + self.radius > width:
            self.x = width - self.radius
            self.x_velocity *= -self.bounce
        # top wall
        if self.y - self.radius < 0:
            self.y = self.radius
            self.y_velocity *= -self.bounce
        # bottom wall
        if self.y + self.radius > height:
            self.y = height - self.radius
            self.y_velocity *= -self.bounce

    # Understanding: circle - AABB collision: https://learnopengl.com/In-Practice/2D-Game/Collisions/Collision-detection
    # Used LLM assistance for implementation
    def handle_ball_car_collision(self, car: Car) -> None:
        """Resolve circle - rectangle collision between ball and car.

        Args:
            car (Car): The car to check collision against.
        """
        # Find closest point on the car to the ball
        closest_x = max(
            car.x - car.width / 2,
            min(self.x, car.x + car.width / 2),
        )
        closest_y = max(
            car.y - car.height / 2,
            min(self.y, car.y + car.height / 2),
        )

        # Calculate distance from ball to closest point on car
        x = self.x - closest_x
        y = self.y - closest_y
        distance_sq = x * x + y * y

        # Check for collision: If distance < radius → collision
        if distance_sq < self.radius * self.radius:
            distance = max(distance_sq**0.5, 0.0001)

            # Normalize collision vector
            nx = x / distance
            ny = y / distance

            # Push ball out of collision
            overlap = self.radius - distance
            self.x += nx * overlap
            self.y += ny * overlap

            # Add velocity reflection based on car speed
            force_scale = 1.0
            self.apply_force(
                nx * abs(car.x_velocity) * force_scale, ny * abs(car.y_velocity) * force_scale
            )

            # Add bounce
            self.x_velocity *= 0.9
            self.y_velocity *= 0.9


@dataclass
class Car(GameObject):
    """Represents a 2D car with rectangular dimensions and speed."""

    width: int = 40
    height: int = 60
    speed: float = 5.0
    friction: float = 0.90

    def move_input(self, dx: float, dy: float) -> None:
        """Adds input to velocity."""
        self.apply_force(dx * self.speed, dy * self.speed)

    def update(self) -> None:
        """Updates position and adds friction to velocity."""
        super().update()
        # apply friction (keeps car from drifting forever)
        self.x_velocity *= self.friction
        self.y_velocity *= self.friction

    def handle_car_wall_collision(self, game_width: int, game_height: int) -> None:
        """Check if car collides with rectangle boundaries and then stop.

        Args:
            game_width (int): Width of the game field.
            game_height (int): Height of the game field.
        """
        # Left wall
        limit_left = self.width / 2
        if self.x < limit_left:
            self.x = limit_left
            self.x_velocity *= -0.6

        # Right wall
        limit_right = game_width - self.width / 2
        if self.x > limit_right:
            self.x = limit_right
            self.x_velocity *= -0.6

        # Top wall
        limit_top = self.height / 2
        if self.y < limit_top:
            self.y = limit_top
            self.y_velocity *= -0.6

        # Bottom wall
        limit_bottom = game_height - self.height / 2
        if self.y > limit_bottom:
            self.y = limit_bottom
            self.y_velocity *= -0.6

    # Used LLM assistance for implementation
    def handle_car_car_collision(self, other: Car) -> None:
        """Handles collisions between two cars."""
        # Half car sizes
        half_w1, half_h1 = self.width / 2, self.height / 2
        half_w2, half_h2 = other.width / 2, other.height / 2

        # Distance between centers
        dx = other.x - self.x
        dy = other.y - self.y

        # Calculate overlaps
        overlap_x = half_w1 + half_w2 - abs(dx)
        overlap_y = half_h1 + half_h2 - abs(dy)

        # No collision
        if overlap_x <= 0 or overlap_y <= 0:
            return

        # Choose axis with the least overlap (smallest push)
        if overlap_x < overlap_y:
            # Resolve horizontally
            if dx > 0:
                push = overlap_x / 2
                self.x -= push
                other.x += push
            else:
                push = overlap_x / 2
                self.x += push
                other.x -= push

            # Add velocity reaction
            self.x_velocity *= -0.3
            other.x_velocity *= -0.3

        else:
            # Resolve vertically
            if dy > 0:
                push = overlap_y / 2
                self.y -= push
                other.y += push
            else:
                push = overlap_y / 2
                self.y += push
                other.y -= push

            # Add velocity reaction
            self.y_velocity *= -0.3
            other.y_velocity *= -0.3


@dataclass
class World:
    """Encapsulates all game objects and handles physics updates."""

    width: int
    height: int
    balls: list[Ball] = field(default_factory=list)
    cars: list[Car] = field(default_factory=list)

    def update(self) -> None:
        """Update all objects and handle collisions."""
        # 1. Update all cars
        for car in self.cars:
            car.update()
            car.handle_car_wall_collision(self.width, self.height)

        # 2. Update all balls
        for ball in self.balls:
            ball.update()
            ball.handle_ball_wall_collision(self.width, self.height)
            # Check collisions with all cars
            for car in self.cars:
                ball.handle_ball_car_collision(car)

        # 3. Handle car-car collisions
        # Call function to handle all car collissions
        n = len(self.cars)
        for i in range(n):
            for j in range(i + 1, n):
                self.cars[i].handle_car_car_collision(self.cars[j])


# For usage: create ball, cars and world
# Use method: world.update()
