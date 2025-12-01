# SPDX-FileCopyrightText: 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Physics logic for game objects: base class, Ball, and Car."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class GameObject:
    """Base class for objects with position, velocity, and basic physics."""

    x: int
    y: int
    x_velocity: float = 0.0
    y_velocity: float = 0.0

    def update(self) -> None:
        """Update position based on velocity."""
        self.x = round(self.x + self.x_velocity)
        self.y = round(self.y + self.y_velocity)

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

    radius: int = 15
    friction: float = 0.99
    bounce: float = 0.9

    def update(self) -> None:
        """Update position and apply friction to velocity."""
        super().update()
        self.x_velocity *= self.friction
        self.y_velocity *= self.friction

    def handle_wall_collision(self, width: int, height: int) -> None:
        """Bounce off the boundaries of a rectangular area.

        Args:
            width (int): Width of the play area.
            height (int): Height of the play area.
        """
        if self.x - self.radius < 0:
            self.x = self.radius
            self.x_velocity *= -self.bounce
        if self.x + self.radius > width:
            self.x = width - self.radius
            self.x_velocity *= -self.bounce
        if self.y - self.radius < 0:
            self.y = self.radius
            self.y_velocity *= -self.bounce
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
        # 1. Find the closest point on the car to the ball
        closest_x = max(
            car.x - car.width / 2,
            min(self.x, car.x + car.width / 2),
        )
        closest_y = max(
            car.y - car.height / 2,
            min(self.y, car.y + car.height / 2),
        )

        # 2. calculate distance from ball to closest point on car
        x = self.x - closest_x
        y = self.y - closest_y
        distance_sq = x * x + y * y

        # 3. CHeck for collision: If distance < radius → collision
        if distance_sq < self.radius * self.radius:
            distance = max(distance_sq**0.5, 0.0001)

            # 4. Normalized collision vector
            nx = x / distance
            ny = y / distance

            # 5. Push ball out of collision
            overlap = self.radius - distance
            self.x += nx * overlap
            self.y += ny * overlap

            # 6. Bounce / velocity reflection based on car speed
            force_scale = 1.0
            self.apply_force(
                nx * abs(car.x_velocity) * force_scale, ny * abs(car.y_velocity) * force_scale
            )

            # 7. add bounce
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
        """Adds friction to velocity."""
        super().update()
        # apply friction (keeps car from drifting forever)
        self.x_velocity *= self.friction
        self.y_velocity *= self.friction

    def check_wall_collision(self, game_width: int, game_height: int) -> None:
        """Check if car collides with rectangle boundaries and then stop.

        Args:
            game_width (int): Width of the game field.
            game_height (int): Height of the game field.
        """
        # left wall
        limit_left = round(self.width / 2)
        self.x = max(self.x, limit_left)
        if self.x == limit_left:
            self.x_velocity = 0
        # right wall
        limit_right = round(game_width - self.width / 2)
        self.x = min(self.x, limit_right)
        if self.x == limit_right:
            self.x_velocity = 0
        # top wall
        limit_top = round(self.height / 2)
        self.y = max(self.y, limit_top)
        if self.y == limit_top:
            self.y_velocity = 0
        # bottom wall
        limit_bottom = round(game_height - self.height / 2)
        self.y = min(self.y, limit_bottom)
        if self.y == limit_bottom:
            self.y_velocity = 0
