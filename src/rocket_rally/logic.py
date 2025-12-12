# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Physics logic for game objects: base class, Ball, and Car."""

from __future__ import annotations

from dataclasses import dataclass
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
        """Initialize a wall sprite."""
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

    # Top wall
    walls.add(WallSprite(0, 0, screen_width, wall_width))
    # Bottom wall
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

        To use other png adjust the path in the constructor function, source is in assets folder.
        To create a ball: ball = BallSprite(x position, y position).
        """
        pygame.sprite.Sprite.__init__(self)

        # Load ball png
        self.image = pygame.image.load(image_path).convert_alpha()
        scale_factor = 0.5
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
                    # Ball is right of wall → push right
                    self.pos.x = float(wall.rect.right + self.rect.width / 2)
                else:
                    # Ball is left of wall → push left
                    self.pos.x = float(wall.rect.left - self.rect.width / 2)

                self.vel.x *= -self.bounce

            else:
                # Vertical push
                if self.rect.centery > wall.rect.centery:
                    # Ball is below wall → push downward
                    self.pos.y = float(wall.rect.bottom + self.rect.height / 2)
                else:
                    # Ball is above wall → push upward
                    self.pos.y = float(wall.rect.top - self.rect.height / 2)

                self.vel.y *= -self.bounce

            # Update position of ball (not actually a rectangle, sprite syntax)
            self.rect.center = (int(self.pos.x), int(self.pos.y))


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


# later add to game loop:
# define screen dimensions
# screen_width
# screen_height
# walls = create_screen_walls(screen_width, screen_height

# In the game loop
# ball.update(
# ball.handle_wall_collisions(walls


pygame.init()

# ------------------------------
# Screen setup
# ------------------------------
WIDTH, HEIGHT = 800, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption('Ball + Wall Collision Test')

clock = pygame.time.Clock()

# ------------------------------
# Sprites
# ------------------------------
walls = create_screen_walls(WIDTH, HEIGHT)

ball = BallSprite(WIDTH // 2, HEIGHT // 2)

# ------------------------------
# Main loop
# ------------------------------
running = True
while running:
    dt = clock.tick(60) / 1000

    # --- INPUT ---
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    keys = pygame.key.get_pressed()
    force = 0.5

    if keys[pygame.K_LEFT] or keys[pygame.K_a]:
        ball.vel.x -= force
    if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
        ball.vel.x += force
    if keys[pygame.K_UP] or keys[pygame.K_w]:
        ball.vel.y -= force
    if keys[pygame.K_DOWN] or keys[pygame.K_s]:
        ball.vel.y += force

    # --- UPDATE ---
    ball.update()
    ball.handle_ball_wall_collisions(walls)

    # --- DRAW ---
    screen.fill((30, 30, 30))
    walls.draw(screen)
    screen.blit(ball.image, ball.rect)

    pygame.display.flip()

pygame.quit()
