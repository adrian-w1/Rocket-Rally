# SPDX-License-Identifier: Apache-2.0
# SPDX-License-Identifier: CC-BY-4.0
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
    """Creates wall sprites setting the boundaries of the game.

    h(eight)_factor: screen_height * h_factor => height of wall above goal and beneath.
    To create group of walls: walls = create_screen_walls(screen_width, screen_height).
    Wall positions are eyeballed atm -> find better solution later.

    Args:
        screen_width: int
        screen_height: int
        wall_width: int
        h_factor: float

    Return:
        Sprite group containing all of the walls
    """
    walls: Group[WallSprite] = pygame.sprite.Group()

    # Top wall
    walls.add(WallSprite(0, 50, screen_width, wall_width))
    # Bottom wall
    walls.add(WallSprite(0, screen_height - 53, screen_width, wall_width))
    # Left top wall
    walls.add(WallSprite(95, 0, wall_width, round(screen_height * h_factor)))
    # Left bottom wall
    walls.add(
        WallSprite(95, round(screen_height * 0.65), wall_width, round(screen_height * h_factor))
    )
    # left wall behind goal
    walls.add(WallSprite(70, round(screen_height * h_factor), 5, round(screen_height * 0.3)))
    # Right top wall
    walls.add(WallSprite(screen_width - 112, 0, wall_width, round(screen_height * h_factor)))
    # Right bottom wall
    walls.add(
        WallSprite(
            screen_width - 112,
            round(screen_height * 0.65),
            wall_width,
            round(screen_height * h_factor),
        )
    )
    # right wall behind goal
    walls.add(
        WallSprite(screen_width - 83, round(screen_height * 0.35), 5, round(screen_height * 0.3))
    )
    # for now the round corners of the playing field are roughly filled with a block,
    # possibly change to exact pixel mask later

    # top left corner
    walls.add(WallSprite(95 + wall_width, 50 + wall_width, wall_width, wall_width))
    # top right corner
    walls.add(WallSprite(screen_width - 112 - wall_width, 50 + wall_width, wall_width, wall_width))
    # bottom left corner
    walls.add(WallSprite(95 + wall_width, screen_height - 53 - wall_width, wall_width, wall_width))
    # bottom right corner
    walls.add(
        WallSprite(
            screen_width - 112 - wall_width, screen_height - 53 - wall_width, wall_width, wall_width
        )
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


def create_goals(
    screen_width: int, screen_height: int, goal_width: int = 20
) -> tuple[Group[GoalSprite], Group[GoalSprite]]:
    """Create two goals on the left and right side of the screen.

    Args:
        screen_width: int
        screen_height: int
        goal_width: int, should be same as wall width
    """
    # left goal
    goal_left: Group[GoalSprite] = pygame.sprite.Group()
    goal_left.add(
        GoalSprite(70, round(screen_height * 0.3), goal_width, round(screen_height * 0.4))
    )
    # right goal
    goal_right: Group[GoalSprite] = pygame.sprite.Group()
    goal_right.add(
        GoalSprite(
            screen_width - 103,
            round(screen_height * 0.3),
            goal_width,
            round(screen_height * 0.4),
        )
    )
    return goal_left, goal_right


class BoostSprite(pygame.sprite.Sprite):
    """A goal sprite."""

    def __init__(self, x: int, y: int, image: pygame.Surface, respawn_time: float = 5.0) -> None:
        """Initialize a goal sprite.

        Args:
            x: x spawning position
            y: y spawning position
            image: png for boosts
            respawn_time: how long until boost respawns after collision
        """
        pygame.sprite.Sprite.__init__(self)

        self.image = image
        self.mask: pygame.mask.Mask = pygame.mask.from_surface(self.image)
        self.rect: pygame.Rect = self.image.get_rect(center=(int(x), int(y)))

        self.respawn_time = respawn_time
        self.active = True
        self._respawn_at: float | None = None

    def deactivate(self) -> None:
        """Temporarily disables the boost."""
        self.active = False
        self._respawn_at = pygame.time.get_ticks() + int(self.respawn_time * 1000)

    def check_respawn(self) -> bool:
        """Handles respawning."""
        return (
            not self.active
            and self._respawn_at is not None
            and pygame.time.get_ticks() >= self._respawn_at
        )

    def respawn(self) -> None:
        """Respawnes a boost."""
        self.active = True
        self._respawn_at = None


def create_initial_boosts(image: pygame.Surface) -> Group[BoostSprite]:
    """Create two goals on the left and right side of the screen.

    Args:
        image: png for the boost
    """
    boosts: Group[BoostSprite] = pygame.sprite.Group()
    # top left
    boosts.add(BoostSprite(165, 120, image))
    # top right
    boosts.add(BoostSprite(1038, 120, image))
    # bottom left
    boosts.add(BoostSprite(165, 697, image))
    # bottom right
    boosts.add(BoostSprite(1038, 697, image))
    return boosts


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
        self.bounce: float = 0.7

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

        # Calculate pre rotated images for all the possible car rotations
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
        self.rect: pygame.Rect = self.image.get_rect(center=(int(x), int(y)))

        # Physics parameters
        self.base_max_speed: float = 5.5
        self.boost_speed_bonus: float = 3.5
        self.max_reverse_speed: float = 4.5
        self.boost_speed_bonus_rev: float = 1.5
        self.heading: float = 0.0  # the direction where the car is looking
        self.speed: float = 0.0  # how fast the car is moving, always positive
        self.input_direction: int

        # boost parameters
        self.boost_amount: float = 0
        self.boost_capacity: float = 3
        self.boost_consumption: float = 1  # per second
        self.boost_acc: float = 10
        self.boost_in_use: bool = False

        # vector with length speed and points into direction of heading
        self.velocity: pygame.math.Vector2 = pygame.math.Vector2(0.0, 0.0)
        self.position: pygame.math.Vector2 = pygame.math.Vector2(x, y)
        self.friction: float = 0.99

        # create pixel masks for every rotated car image
        self.rot_masks: list[pygame.mask.Mask] = []
        for img in self.rot_img:
            self.rot_masks.append(pygame.mask.from_surface(img))
        self.mask = self.rot_masks[0]

    def turn(self, angle_degrees: float) -> None:
        """Turn the car by given degrees.

        Positive angle is anti-clockwise.
        Steering automatically inverts when moving backwards.
        """
        if abs(self.speed) < 0.05:
            return  # no turning while stationary

        # Invert steering when moving backwards
        direction: float = -1.0 if self.speed < 0 else 1.0

        min_turn_factor: float = 0.5
        speed_factor = max(abs(self.speed) / self.base_max_speed, min_turn_factor)

        self.heading += direction * math.radians(angle_degrees) * speed_factor

        self.heading %= 2 * math.pi

        image_index = int(self.heading / self.min_angle) % len(self.rot_img)
        if (new_image := self.rot_img[image_index]) is not self.image:
            center = self.rect.center
            self.image, self.mask = new_image, self.rot_masks[image_index]
            self.rect = self.image.get_rect(center=center)

    def accelerate(self, amount: float) -> None:
        """Increase speed forwards or backwards."""
        self.speed += amount

        max_speed = self.current_max_speed()

        if self.speed > max_speed:
            self.speed = max_speed
        elif self.speed < -self.max_reverse_speed:
            self.speed = -self.max_reverse_speed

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
            self.image = self.rot_img[image_index]
            self.mask = self.rot_masks[image_index]

        self.rect = self.image.get_rect(center=(round(self.position.x), round(self.position.y)))

    def current_max_speed(self) -> float:
        """Get current max speed."""
        if self.boost_in_use and self.boost_amount > 0:
            return self.base_max_speed + self.boost_speed_bonus
        return self.base_max_speed

    def handle_car_wall_collision(self, walls: Group[WallSprite]) -> None:
        """Resolves collisions between car's (masks) and wall's(rectangles).

        Performs Axis-Aligned Bounding Box check followed by a pixel mask
        overlap test. If a collision is detected, the car is pushed out along
        the axis of shallowest penetration.

        Args:
            walls: A pygame sprite group containing WallSprite objects.
        """
        bounce: float = 0.3  # parameter to tweak how far the car bounces back when it hits a wall

        for wall in walls:
            # Skip mask checks if rects don't touch
            if not self.rect.colliderect(wall.rect):
                continue

            # Ensure the wall has a mask
            if not hasattr(wall, 'mask'):
                wall.mask = pygame.mask.Mask(wall.rect.size)
                wall.mask.fill()

            offset = (wall.rect.x - self.rect.x, wall.rect.y - self.rect.y)

            if self.mask.overlap(wall.mask, offset):
                # Calculate penetration depths on all four sides
                dx_right = self.rect.right - wall.rect.left
                dx_left = wall.rect.right - self.rect.left
                dy_bottom = self.rect.bottom - wall.rect.top
                dy_top = wall.rect.bottom - self.rect.top

                min_dx = min(dx_right, dx_left)
                min_dy = min(dy_bottom, dy_top)

                # Push car out of wall along smallest collision axis
                if min_dx < min_dy:
                    # Horizontal collision
                    if dx_right < dx_left:
                        # Hit right wall
                        self.position.x -= bounce * dx_right
                    else:
                        # Hit left wall
                        self.position.x += bounce * dx_left
                    self.velocity.x *= -0.03

                elif min_dy <= min_dx:
                    # Vertical collision
                    if dy_bottom < dy_top:
                        # Hit bottom wall
                        self.position.y -= bounce * dy_bottom
                    else:
                        # Hit top wall
                        self.position.y += bounce * dy_top
                    self.velocity.y *= -0.03

                # Sync rectangle & speed
                self.update_from_pos()
                self.speed = self.velocity.length()

    def handle_car_ball_collision(self, ball: BallSprite) -> None:
        """Resolves collision between car and ball using surface normals.

        Calculates point of impact using pixel masks to determine a
        collision normal. This normal is used to reflect ball's velocity and
        apply an impulse based on car's current momentum.

        Args:
            ball: A pygame sprite Ball object.
        """
        # Calculate offset between car and ball for mask overlap check
        offset = (ball.rect.left - self.rect.left, ball.rect.top - self.rect.top)
        # Exact point of contact
        overlap_point = self.mask.overlap(ball.mask, offset)
        if not overlap_point:
            return  # No collision

        # Determine coordinates of collision point
        contact_pos = pygame.math.Vector2(
            self.rect.left + overlap_point[0], self.rect.top + overlap_point[1]
        )

        # Calculate collision normal
        normal = ball.pos - contact_pos
        normal = normal.normalize() if normal.length() > 0 else pygame.math.Vector2(0, -1)

        # Push ball out of the car's hitmask to prevent sticking (Anti-Stuck, Ai suggestion)
        ball.pos += normal * 5.0
        ball.rect.center = (round(ball.pos.x), round(ball.pos.y))

        # Transfer car's forward momentum to the ball
        car_impact_speed = self.velocity.dot(normal)

        # Transfer component of car velocity along push direction
        if car_impact_speed > 0:
            ball.vel += normal * car_impact_speed * 0.4
            kick_strength = car_impact_speed * 1.4
            ball.vel += normal * kick_strength
        else:
            ball.vel = ball.vel.reflect(normal) * 0.6
            ball.vel += normal * (self.speed * 0.2)

    def check_for_boost(
        self,
        boosts: Group[BoostSprite],
    ) -> None:
        """Checks for boost collision and applies boost to car.

        Args: boosts: 4 boost fields in each corner
        """
        for boost in boosts:
            if boost.active and self.rect.colliderect(boost.rect):
                offset = (
                    boost.rect.left - self.rect.left,
                    boost.rect.top - self.rect.top,
                )
                if self.mask.overlap(boost.mask, offset):
                    self.boost_amount = self.boost_capacity
                    boost.deactivate()
                    return

    def use_boost(self, dt: float) -> None:
        """Apply boost to car."""
        if self.boost_amount <= 0:
            self.boost_in_use = False
            return

        self.boost_in_use = True

        self.boost_amount = max(
            0.0,
            self.boost_amount - self.boost_consumption * dt,
        )
        boost_dir = (
            1 if abs(self.speed) == 0 and self.input_direction == 0 else self.input_direction
        )
        self.accelerate(self.boost_acc * dt * boost_dir)


# NOT a car method just a function to call
def handle_all_car_collisions(car_group: pygame.sprite.Group[CarSprite]) -> None:
    """Check for collisions between all car combinations and resolve.

    Args:
        car_group: Pygame sprite group containing all cars
    """
    cars = list(car_group.sprites())

    for i, car_a in enumerate(cars):
        for car_b in cars[i + 1 :]:
            if not car_a.rect.colliderect(car_b.rect):
                continue

            offset = (car_b.rect.left - car_a.rect.left, car_b.rect.top - car_a.rect.top)
            if not car_a.mask.overlap(car_b.mask, offset):
                continue

            # Vector from car a to car b
            collision_vec = car_b.position - car_a.position
            if collision_vec.length() == 0:
                collision_vec = pygame.math.Vector2(0.1, 0)
            normal = collision_vec.normalize()

            # separate relative velocity along the normal
            relative_vel = car_b.velocity - car_a.velocity
            vel_along_normal = relative_vel.dot(normal)
            if vel_along_normal > 0:
                continue

            impulse_strength = -0.05 * vel_along_normal
            impulse = normal * impulse_strength * 0.5

            car_a.velocity -= impulse * 0.8
            car_b.velocity += impulse * 0.1

            push_dist = 2.0
            car_a.position -= normal * push_dist
            car_b.position += normal * push_dist

            car_a.update_from_pos()
            car_b.update_from_pos()
            car_a.speed = car_a.velocity.length()
            car_b.speed = car_b.velocity.length()


def handle_boost_in_use(car_group: pygame.sprite.Group[CarSprite], tick_rate: int) -> None:
    """Apply boosts to cars."""
    cars = list(car_group.sprites())

    for _, car in enumerate(cars):
        if car.boost_in_use:
            car.use_boost(1 / tick_rate)


def reset_game(
    ball: BallSprite,
    car_group: Group[CarSprite],
    ball_start_position: list[tuple[int, int]],
    start_positions: list[tuple[int, int]],
    start_angles: list[float],
) -> None:
    """Resets car and ball positions.

    Args:
        ball: BallSprite
        car_group: Group[CarSprite]
        ball_start_position: list[tuple[int, int]]
        start_positions: list[tuple[int, int]]
        start_angles: list[float]
    """
    # Reset ball
    bx, by = ball_start_position[0]
    ball.pos.update(bx, by)
    ball.vel.update(0.0, 0.0)
    ball.rect.center = (round(bx), round(by))

    # Reset cars
    for car, (x, y), heading in zip(car_group, start_positions, start_angles, strict=True):
        car.position.update(x, y)
        car.velocity.update(0.0, 0.0)
        car.speed = 0.0
        car.heading = heading
        car.update_from_pos()
        car.boost_amount = 0
