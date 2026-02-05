# SPDX-License-Identifier: Apache-2.0
# SPDX-License-Identifier: CC-BY-4.0
# Copyright 2025 Projektpraktikum Python.
"""Physics based logic for game objects: Walls, goals, ball, cars and boosts."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import pygame

if TYPE_CHECKING:
    from pygame.sprite import Group

Vector2 = pygame.math.Vector2


class WallSprite(pygame.sprite.Sprite):
    """Pygame sprite for the walls defining the play area.

    Attributes:
        image: The image of the wall that could be drawn on the screen.
        rect: Rectangle hitbox of the wall image, used for collision detection.
        mask: Pixel mask of a wall used for pixel based collision methods.
    """

    def __init__(
        self, x: int, y: int, width: int, height: int, color: tuple[int, int, int] = (80, 80, 80)
    ) -> None:
        """Initialize a wall sprite based on position, measurements and color.

            Actual image & color of the wall are not used in the final game, just for debugging.

        Args:
            x: X-position of top left corner of the wall.
            y: Y-position of top left corner.
            width: Defines width.
            height: Defines height.
            color: RGB color for the wall.
        """
        pygame.sprite.Sprite.__init__(self)

        self.image = pygame.Surface((width, height))
        self.image.fill(color)
        self.rect = self.image.get_rect(topleft=(x, y))
        self.mask = pygame.mask.from_surface(self.image)


def create_screen_walls(
    screen_width: int, screen_height: int, wall_width: int = 20, h_factor: float = 0.35
) -> Group[WallSprite]:
    """Creates a group of wall sprites setting the boundaries of the game.

    There are 12 walls: 2x (top and bottom); 4x (one above each goal and one below);
    2x (one behind each goal); 4x (one wall block in each corner of the plying area)

    Args:
        screen_width: Of the entire screen.
        screen_height: Of the entire screen.
        wall_width: Thickness of each wall -> to thin and car could pass through.
        h_factor: H(eight)factor: scaling of wall height for walls above the goal and beneath.

    Return:
        Group[WallSprite]: Sprite group containing all of the walls for collision detection.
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
    """Pygame sprite to use collision detection for the goal checking.

    Attributes:
        image: The image of the goal that could be drawn on the screen.
        rect: Rectangle hitbox of the goal image, used for collision detection.
        mask: Pixel mask of a goal used for pixel based collision methods.
    """

    def __init__(
        self, x: int, y: int, width: int, height: int, color: tuple[int, int, int] = (80, 80, 80)
    ) -> None:
        """Initialize a goal sprite based on position, measurement and color.

        Args:
            x: X-position of top left corner of the goal.
            y: Y-position of top left corner.
            width: Defines width.
            height: Defines height.
            color: RGB color for the goal.
        """
        pygame.sprite.Sprite.__init__(self)

        self.image = pygame.Surface((width, height))
        self.image.fill(color)
        self.rect = self.image.get_rect(topleft=(x, y))
        self.mask = pygame.mask.from_surface(self.image)

    def check_for_goal(self, ball: BallSprite) -> bool:
        """Checks if a goal has been scored.

        Args:
            ball: The ball sprite with position attribute.

        Returns:
            True if the ball collided with the goal pixel mask.
        """
        return bool(pygame.sprite.collide_mask(self, ball))


def create_goals(
    screen_width: int, screen_height: int, goal_width: int = 20
) -> tuple[GoalSprite, GoalSprite]:
    """Create two goals on the left and right side of the screen.

    Args:
        screen_width: Of the entire screen.
        screen_height: Of the entire screen.
        goal_width: Should be same as wall width.

    Returns:
        A tuple containing the two goals.
    """
    # left goal
    goal_left = GoalSprite(70, round(screen_height * 0.3), goal_width, round(screen_height * 0.4))
    # right goal
    goal_right = GoalSprite(
        screen_width - 103,
        round(screen_height * 0.3),
        goal_width,
        round(screen_height * 0.4),
    )

    return goal_left, goal_right


def detect_goal_side(ball: BallSprite, left_goal: GoalSprite, right_goal: GoalSprite) -> str | None:
    """Increase the goal counter if a goal has been scored.

    Goals need to be groups so sprite collisions work.

    Args:
        ball: Used to check overlap with Goal mask.
        left_goal: Used for collision detection.
        right_goal: Used for collision detection.

    Returns:
        str: Depends which side scored: left or right.
        None: If no goal has been scored.
    """
    if left_goal.check_for_goal(ball):
        return 'left'
    if right_goal.check_for_goal(ball):
        return 'right'
    return None


class BoostSprite(pygame.sprite.Sprite):
    """Pygame sprite for the collectible boosts in each corner of the play area.

    Attributes:
        image: The image of the boost that could be drawn on the screen.
        rect: Rectangle hitbox of the boost image, used for collision detection.
        mask: Pixel mask of a boost used for pixel based collision methods.
        respawn_time: Time in seconds until boost respawnes.
        active: Flag if boost is currently active.
        respawn_at: Stores point in time at which boost should respawn or None if active.
    """

    def __init__(self, x: int, y: int, image: pygame.Surface, respawn_time: float = 5.0) -> None:
        """Initialize a boost sprite based on position, image and respawn time.

        Args:
            x: X-position of top left corner.
            y: Y-position of top left corner.
            image: Png for boosts.
            respawn_time: Input in seconds.
        """
        pygame.sprite.Sprite.__init__(self)

        self.image = image
        self.rect: pygame.Rect = self.image.get_rect(center=(int(x), int(y)))
        self.mask: pygame.mask.Mask = pygame.mask.from_surface(self.image)

        self.respawn_time = respawn_time
        self.active = True
        self._respawn_at: float | None = None

    @property
    def has_respawn_timer(self) -> bool:
        """Return True if a respawn time has been set.

        AI suggested this to better access _respwan_at.
        """
        return self._respawn_at is not None

    def deactivate(self) -> None:
        """Temporarily disables the boost.

        AI gave inspiration on how to setup the respawn time.
        """
        self.active = False
        self._respawn_at = pygame.time.get_ticks() + int(self.respawn_time * 1000)

    def check_respawn(self) -> bool:
        """Checks if a boost is allowed to respawn.

        Return: True if boost fullfills three checks to be able to respawn.
        """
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
    """Create the 4 initial boosts in each corner of the game field.

    Args:
        image: Png for the boost.

    Returns: Sprite group for collision detection.ss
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
    """Pygame sprite for the ball.

    Attributes:
        image: The image of the ball that could be drawn on the screen.
        rect: Rectangle hitbox of the boost image, used for collision detection.
        mask: Pixel mask of a boost used for pixel based collision methods.
        pos: Vector containing position.
        vel: Vector containing velocity in x and y direction.
        friction: Applied every tick.
        bounce: Factor applied to ball velocity when the ball collides with a wall.
    """

    def __init__(self, x: float, y: float, image: pygame.Surface) -> None:
        """Initialize a ball sprite based on position and png.

        Args:
            x: X-position of center.
            y: Y-position of center.
            image: Png to draw.
        """
        pygame.sprite.Sprite.__init__(self)

        self.image = image
        self.rect: pygame.Rect = self.image.get_rect(center=(int(x), int(y)))
        self.mask: pygame.mask.Mask = pygame.mask.from_surface(self.image)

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
        """Resolve collision between the ball and a wall sprite using their pixel masks.

        Args:
            walls: Collisions are checked for all walls in the group.
        """
        hits = pygame.sprite.spritecollide(
            self, walls, dokill=False, collided=pygame.sprite.collide_mask
        )
        if not hits:
            return

        for wall in hits:
            # Calculate distance between ball mask and wall,
            # then check for overlap and add first pixel that overlaps to overlap
            offset = (
                wall.rect.left - self.rect.left,
                wall.rect.top - self.rect.top,
            )
            overlap = self.mask.overlap(wall.mask, offset)
            if overlap is None:
                continue

            # LLM helped with writing calculating code for the collision resolver
            # collision depth x axis
            depths_x = min(
                abs(self.rect.right - wall.rect.left),
                abs(self.rect.left - wall.rect.right),
            )

            # collision depth y axis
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

            self.rect.center = (int(self.pos.x), int(self.pos.y))


class CarSprite(pygame.sprite.Sprite):
    """Pygame sprite for the cars.

    Based on this: https://stackoverflow.com/questions/62240557/how-could-i-make-a-basic-car-physics-in-pygame

    Attributes:
        rot_img: List of all the pre rotated images of the car.
        min_angles: Lowest angle of the rotated images.
        image: Png for drawing.
        rect: Pygame rectangle hitbox.
        mask: Pixel mask based on the png.

        base_max_speed: Speed gets capped when this value is overshot.
        boost_speed_bonus: Additional speed limit when the car is boosting.
        max_reverse_speed: Speed cap when reversing.
        boost_speed_bonus_rev: Speed bonus reverse.
        heading: Direction where the car is facing in degrees.
        speed: Absolute value fast the car is moving.
        input_direction: Flag forwards or reversing.

        boost_amount: How much boost is left.
        boost_capacity: Maximum amount of boost a car has when a boost is collected.
        boost_consumption: How much boost is consumed per time pressed.
        boost_acc: Acceleration added when boosting.
        boost_in_use: Flag if the car is boosting.

        velocity: Vector containing position.
        position: Vector containing velocity.
        friction: Applied every tick to velocity.
    """

    def __init__(
        self,
        x: float,
        y: float,
        car_image: pygame.Surface,
        rotations: int = 360,
    ) -> None:
        """Initialize a car based on position and image.

        Args:
            x: X-Position
            y: Y-Position
            car_image: Png to draw in game.
            rotations: Number of directions the car can face when turning.
        """
        pygame.sprite.Sprite.__init__(self)

        # Calculate pre rotated images for all the possible car rotations
        self.rot_img, self.rot_masks = generate_rotations(car_image)
        self.min_angle: float = 360.0 / rotations
        self.mask = self.rot_masks[0]

        # Convert to radians for heading math
        self.min_angle = math.radians(self.min_angle)

        self.image: pygame.Surface = self.rot_img[0]
        self.rect: pygame.Rect = self.image.get_rect(center=(int(x), int(y)))

        # Physics parameters
        self.base_max_speed: float = 5.5
        self.boost_speed_bonus: float = 3
        self.base_reverse_speed: float = 4.5
        self.boost_speed_bonus_rev: float = 1.5
        self.heading: float = 0.0
        self.speed: float = 0.0
        self.input_direction: int = 0
        self.velocity: pygame.math.Vector2 = pygame.math.Vector2(0.0, 0.0)
        self.position: pygame.math.Vector2 = pygame.math.Vector2(x, y)
        self.friction: float = 0.99

        # boost parameters
        self.boost_amount: float = 0
        self.boost_capacity: float = 2
        self.boost_consumption: float = 1  # per second
        self.boost_acc: float = 10
        self.boost_in_use: bool = False

    def turn(self, angle_degrees: float) -> None:
        """Turn the car by given degrees.

        Positive angle is anti-clockwise.
        AI suggested this approach with the pre rotated images
        instead of actually turning the pygame object.

        Args:
            angle_degrees: How many degrees the car should be turned.
        """
        if abs(self.speed) < 0.05:
            return

        direction: float = -1.0 if self.speed < 0 else 1.0

        min_turn_factor: float = 0.5
        speed_factor = max(abs(self.speed) / self.base_max_speed, min_turn_factor)

        self.heading += direction * math.radians(angle_degrees) * speed_factor

        self.heading %= 2 * math.pi

    def choose_correct_image(self) -> None:
        """Choose the correct image according to the heading index.

        LLM generated.
        """
        image_index = int(self.heading / self.min_angle) % len(self.rot_img)
        if (new_image := self.rot_img[image_index]) is not self.image:
            center = self.rect.center
            self.image, self.mask = new_image, self.rot_masks[image_index]
            self.rect = self.image.get_rect(center=center)

    def accelerate(self, amount: float) -> None:
        """Increase speed and clamp if over maximum.

        Args:
            amount: Increase per tick.
        """
        self.speed += amount

        max_speed, max_speed_reverse = self._current_max_speed()
        self.speed = min(self.speed, max_speed)
        self.speed = max(self.speed, -max_speed_reverse)

    def update(self) -> None:
        """Update car position and velocity and apply friction."""
        self.velocity.from_polar((self.speed, math.degrees(self.heading)))
        self.speed *= self.friction
        self.position += self.velocity
        self.rect.center = (round(self.position.x), round(self.position.y))

    def update_from_pos(self) -> None:
        """Resync cars center to current position."""
        self.choose_correct_image()
        self.rect = self.image.get_rect(center=(round(self.position.x), round(self.position.y)))

    def handle_car_wall_collision(self, walls: Group[WallSprite]) -> None:
        """Check and resolve collisions between a car and the walls using their pixel masks.

        Axis-aligned bounding box check followed by pixel mask
        overlap test. If collision is detected, the car is pushed out along
        the axis of smallest overlap.

        Args:
            walls: Collisions checked with all walls in the group.
        """
        bounce: float = 0.3  # parameter to tweak how far the car bounces back when it hits a wall

        for wall in walls:
            if not self.rect.colliderect(wall.rect):
                continue

            offset = (wall.rect.left - self.rect.left, wall.rect.top - self.rect.top)
            if not self.mask.overlap(wall.mask, offset):
                continue

            # inspired by ball wall collision
            overlap_x = min(
                self.rect.right - wall.rect.left,
                wall.rect.right - self.rect.left,
            )
            overlap_y = min(
                self.rect.bottom - wall.rect.top,
                wall.rect.bottom - self.rect.top,
            )

            # resolve collision (LLM help here)
            if overlap_x < overlap_y:
                direction = -1 if self.rect.centerx < wall.rect.centerx else 1
                self.position.x += direction * overlap_x * bounce
                self.velocity.x *= -0.03
            else:
                direction = -1 if self.rect.centery < wall.rect.centery else 1
                self.position.y += direction * overlap_y * bounce
                self.velocity.y *= -0.03

            self.update_from_pos()
            self.speed = self.velocity.length()

    def handle_car_ball_collision(self, ball: BallSprite) -> None:
        """Resolves collision between car and ball using surface normals.

        Calculates point of impact using pixel masks to determine a
        collision normal. This normal is used to reflect ball's velocity and
        apply an impulse based on car's current momentum.
        LLM suggested using normals and helped implementing them.

        Args:
            ball: Sprite ball object.
        """
        offset = (ball.rect.left - self.rect.left, ball.rect.top - self.rect.top)
        # point of contact
        overlap_point = self.mask.overlap(ball.mask, offset)
        if not overlap_point:
            return

        contact_pos = pygame.math.Vector2(
            self.rect.left + overlap_point[0], self.rect.top + overlap_point[1]
        )

        normal = ball.pos - contact_pos
        normal = normal.normalize() if normal.length() > 0 else pygame.math.Vector2(0, -1)

        # push ball out of the car's hitmask to prevent sticking (Anti-Stuck, Ai suggestion)
        ball.pos += normal * 5.0
        ball.rect.center = (round(ball.pos.x), round(ball.pos.y))

        # choose the correct velocity part using the normal vector
        # dot calculation -> vel-x * normal-x + vel-y * normal-y
        car_impact_speed = self.velocity.dot(normal)

        # transfer component of car velocity along push direction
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
        """Check for boost collision and update boost amount and deactivate boost.

        Args:
            boosts: The 4 boost fields in each corner.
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
        """Apply acceleration to car and reduce boost amount accordingly.

        Args:
            dt: Delta time for frame rate independent boost amount (1/ticks).
        """
        if self.boost_amount <= 0:
            self.boost_in_use = False
            return

        self.boost_in_use = True

        self.boost_amount = max(
            0.0,
            self.boost_amount - self.boost_consumption * dt,
        )
        # when car is standing still and no input is given boost direction should always be forward
        if abs(self.speed) < 0.05:
            boost_dir = 1
            self.input_direction = 1
        else:
            boost_dir = self.input_direction

        self.accelerate(self.boost_acc * dt * boost_dir)

    def _current_max_speed(self) -> tuple[float, float]:
        """Get current max speed.

        Return:
            Base max speed or increased max speed while boosting.
        """
        boosting = self.boost_in_use and self.boost_amount > 0
        forward = self.base_max_speed + (self.boost_speed_bonus if boosting else 0.0)
        reverse = self.base_reverse_speed + (self.boost_speed_bonus_rev if boosting else 0.0)
        return forward, reverse


def apply_boost_to_car(car_group: pygame.sprite.Group[CarSprite], tick_rate: int) -> None:
    """Apply boosts to the users car when input is given.

    Args:
        car_group: Checks all cars if they are boosting.
        tick_rate: Server tick rate.
    """
    cars = list(car_group.sprites())

    for _, car in enumerate(cars):
        if car.boost_in_use:
            car.use_boost(1 / tick_rate)


def handle_all_car_collisions(car_group: pygame.sprite.Group[CarSprite]) -> None:
    """Check for collisions between all car combinations and resolve.

    AI helped with the implementation of the collision resolver:
    How to use the collision vector to calculate impulse strength.

    Args:
        car_group: Pygame sprite group containing all cars.
    """
    cars = list(car_group.sprites())

    for i, car_a in enumerate(cars):
        for car_b in cars[i + 1 :]:
            if not car_a.rect.colliderect(car_b.rect):
                continue

            offset = (car_b.rect.left - car_a.rect.left, car_b.rect.top - car_a.rect.top)
            if not car_a.mask.overlap(car_b.mask, offset):
                continue

            # vector from car a to car b (LLM help)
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


def reset_game(
    ball: BallSprite,
    car_group: Group[CarSprite],
    ball_start_position: tuple[int, int],
    start_positions: list[tuple[int, int]],
    start_angles: list[float],
) -> None:
    """Resets car and ball positions and sets boost amount to zero.

    Args:
        ball: To center of the field.
        car_group: To their starting positions.
        ball_start_position: Center of field.
        start_positions: In each corner of the field.
        start_angles: All cars facing the center.
    """
    # Reset ball
    bx, by = ball_start_position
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


def generate_rotations(
    base_image: pygame.Surface, rotations: int = 360
) -> tuple[list[pygame.Surface], list[pygame.mask.Mask]]:
    """Generate pre-rotated images and masks for a car.

    LLM suggested this approach using pre rotated images.

    Args:
        base_image: The base car image to rotate.
        rotations: Number of rotation steps (default 360 for 1-degree precision).

    Returns:
        Tuple of (rotated_images, rotated_masks).
    """
    rot_img: list[pygame.Surface] = []
    rot_masks: list[pygame.Mask] = []
    min_angle_deg: float = 360.0 / rotations

    for i in range(rotations):
        rotated_image = pygame.transform.rotozoom(
            base_image,
            360.0 - 90.0 - (i * min_angle_deg),
            1.0,
        )
        rot_img.append(rotated_image)
        rot_masks.append(pygame.mask.from_surface(rotated_image))

    return rot_img, rot_masks
