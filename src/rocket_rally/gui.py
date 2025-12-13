# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""GUI für Rocket Rally Game."""

from pathlib import Path


from typing import TYPE_CHECKING

import pygame
import pygame.draw

if TYPE_CHECKING:
    from pygame.sprite import Group

from . import logic as lg

# uv run python -m src.rocket_rally.gui


def create_image(image: pygame.Surface, size: float) -> pygame.Surface:
    """Resizes images to screen resolution."""
    window_width = screen_width

    image_width = int(window_width * size)
    image_height = int(image.get_height() * (image_width / image.get_width()))

    return pygame.transform.scale(image, (image_width, image_height))


pygame.init()

info = pygame.display.Info()
screen_width = int(info.current_w * 0.8)
screen_height = int(info.current_h * 0.8)
screen = pygame.display.set_mode((screen_width, screen_height))

current_dir = Path(__file__).parent
image_paths = [
    current_dir / 'assets' / 'cars' / 'red.png',
    current_dir / 'assets' / 'cars' / 'red_2.png',
    current_dir / 'assets' / 'cars' / 'white.png',
    current_dir / 'assets' / 'cars' / 'yellow.png',
]

# https://www.artstation.com/artwork/aeJ59
ball_image = create_image(pygame.image.load(current_dir / 'assets' / 'icon.png'), 0.03)

car_images = [create_image(pygame.image.load(path).convert_alpha(), 0.05) for path in image_paths]

start_positions = [
    (screen_width // 4, screen_height // 4),
    (3 * screen_width // 4, screen_height // 4),
    (screen_width // 4, 3 * screen_height // 4),
    (3 * screen_width // 4, 3 * screen_height // 4),
]


# initialize walls

walls = lg.create_screen_walls(screen_width, screen_height)

# initialize ball

ball = lg.BallSprite(x=screen_width // 2, y=screen_height // 2, image=ball_image)

# initialize cars

cars = []
cars = [lg.CarSprite(img, x, y) for img, (x, y) in zip(car_images, start_positions, strict=True)]

car_group = pygame.sprite.Group(cars)

clock = pygame.time.Clock()
FPS = 60

running = True

while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_r:
                cars.reverse()
            elif event.key == pygame.K_SPACE:
                cars.brake()
    screen.fill('gray')

    keys = pygame.key.get_pressed()

    if keys[pygame.K_w]:
        cars[0].acclerate(0.3)
    if keys[pygame.K_s]:
        cars[0].acclerate(-0.2)
    if keys[pygame.K_a]:
        cars[0].turn(-4.0)
    if keys[pygame.K_d]:
        cars[0].turn(4.0)

    ball.update()
    ball.handle_ball_wall_collisions(walls)

    car_group.update()
    for c in car_group:
        c.handle_car_wall_collision(walls)
        c.handle_car_ball_collision(ball)

    walls.draw(screen)
    screen.blit(ball_image, ball.rect)
    car_group.draw(screen)
    pygame.display.flip()
    clock.tick(FPS)

pygame.quit()
