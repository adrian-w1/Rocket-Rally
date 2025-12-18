# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""GUI für Rocket Rally Game."""

import importlib.resources

import pygame

from rocket_rally import logic as lg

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


image_paths = [
    importlib.resources.files('rocket_rally') / 'assets' / 'cars' / 'red.png',
    importlib.resources.files('rocket_rally') / 'assets' / 'cars' / 'red_2.png',
    importlib.resources.files('rocket_rally') / 'assets' / 'cars' / 'white.png',
    importlib.resources.files('rocket_rally') / 'assets' / 'cars' / 'yellow.png',
]

# https://www.artstation.com/artwork/aeJ59
ball_image = create_image(
    pygame.image.load(str(importlib.resources.files('rocket_rally') / 'assets' / 'icon.png')), 0.03
)

car_images = [
    create_image(pygame.image.load(str(path)).convert_alpha(), 0.05) for path in image_paths
]

start_positions = [
    (screen_width // 4, screen_height // 4),
    (3 * screen_width // 4, screen_height // 4),
    (screen_width // 4, 3 * screen_height // 4),
    (3 * screen_width // 4, 3 * screen_height // 4),
]


# initialize walls

walls = lg.create_screen_walls(screen_width, screen_height)
goals = lg.create_goals(screen_width, screen_height)

# initialize ball

ball = lg.BallSprite(x=screen_width // 2, y=screen_height // 2, image=ball_image)

# initialize cars

cars = []
cars = [lg.CarSprite(x, y, img) for img, (x, y) in zip(car_images, start_positions, strict=True)]

car_group = pygame.sprite.Group(cars)

clock = pygame.time.Clock()
FPS = 60

running = True

while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    keys = pygame.key.get_pressed()
    # controls car 1
    if keys[pygame.K_w]:
        cars[0].accelerate(0.3)
    if keys[pygame.K_s]:
        cars[0].accelerate(-0.2)
    if keys[pygame.K_a]:
        cars[0].turn(-4.0)
    if keys[pygame.K_d]:
        cars[0].turn(4.0)
    # controls car 2
    if keys[pygame.K_UP]:
        cars[1].accelerate(0.3)
    if keys[pygame.K_DOWN]:
        cars[1].accelerate(-0.2)
    if keys[pygame.K_RIGHT]:
        cars[1].turn(-4.0)
    if keys[pygame.K_LEFT]:
        cars[1].turn(4.0)
    # controls car 3
    if keys[pygame.K_t]:
        cars[2].accelerate(0.3)
    if keys[pygame.K_g]:
        cars[2].accelerate(-0.2)
    if keys[pygame.K_f]:
        cars[2].turn(-4.0)
    if keys[pygame.K_h]:
        cars[2].turn(4.0)
    # controls car 4
    if keys[pygame.K_i]:
        cars[3].accelerate(0.3)
    if keys[pygame.K_k]:
        cars[3].accelerate(-0.2)
    if keys[pygame.K_j]:
        cars[3].turn(-4.0)
    if keys[pygame.K_l]:
        cars[3].turn(4.0)

    screen.fill('gray')

    ball.update()
    ball.handle_ball_wall_collisions(walls)

    for c in car_group:
        c.update()
        c.handle_car_wall_collision(walls)
        c.handle_car_ball_collision(ball)

    lg.handle_all_car_collisions(car_group)

    walls.draw(screen)
    for wall in walls:
        pygame.draw.rect(screen, (255, 0, 0), wall.rect, 2)

    screen.blit(ball_image, ball.rect)
    car_group.draw(screen)

    for c in car_group:
        pygame.draw.rect(screen, (255, 0, 0), c.rect, 2)
    pygame.display.flip()
    clock.tick(FPS)

pygame.quit()
