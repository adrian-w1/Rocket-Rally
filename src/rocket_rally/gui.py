# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""GUI für Rocket Rally Game."""

from pathlib import Path

import pygame
import pygame.draw

from . import logic as lg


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
    str(current_dir / 'assets' / 'cars' / 'red.png'),
    str(current_dir / 'assets' / 'cars' / 'red_2.png'),
    str(current_dir / 'assets' / 'cars' / 'white.png'),
    str(current_dir / 'assets' / 'cars' / 'yellow.png'),
]
# https://www.artstation.com/artwork/aeJ59

car_images = [create_image(pygame.image.load(path).convert_alpha(), 0.05) for path in image_paths]
car_sizes = [cars.get_size() for cars in car_images]

start_positions = [
    (screen_width // 4, screen_height // 4),
    (3 * screen_width // 4, screen_height // 4),
    (screen_width // 4, 3 * screen_height // 4),
    (3 * screen_width // 4, 3 * screen_height // 4),
]

ball = pygame.image.load(str(current_dir / 'assets' / 'icon.png'))
ball_original = create_image(ball, 0.03)
ball_width, ball_height = ball_original.get_size()

# Initialize World
MyWorld = lg.World(width=screen_width, height=screen_height)

# Initialize Ball
MyBall = lg.Ball(x=screen_width // 2, y=screen_height // 2, radius=ball_height // 2)
MyWorld.balls.append(MyBall)

# Initialize Cars
MyCars = [
    lg.Car(x=x, y=y, width=w, height=h)
    for (x, y), (w, h) in zip(start_positions, car_sizes, strict=True)
]

MyWorld.cars.extend(MyCars)

clock = pygame.time.Clock()
FPS = 60

running = True

while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    screen.fill('gray')

    keys = pygame.key.get_pressed()

    for i, car in enumerate(MyWorld.cars):
        if i == 0:
            if keys[pygame.K_w]:
                car.apply_force(0, -1)
            if keys[pygame.K_s]:
                car.apply_force(0, 1)
            if keys[pygame.K_a]:
                car.apply_force(-1, 0)
            if keys[pygame.K_d]:
                car.apply_force(1, 0)
            car.update()

    for i, car in enumerate(MyWorld.cars):
        rect = pygame.Rect(
            int(car.x - car.width / 2),
            int(car.y - car.height / 2),
            car.width,
            car.height,
        )

        pygame.draw.rect(screen, (255, 0, 0), rect, 1)

        car_image = car_images[i % len(car_images)]
        screen.blit(car_image, rect)

    for MyBall in MyWorld.balls:
        pygame.draw.circle(screen, (255, 255, 255), (int(MyBall.x), int(MyBall.y)), MyBall.radius)
        ball_rect = ball_original.get_rect(center=(int(MyBall.x), int(MyBall.y)))

        screen.blit(ball_original, ball_rect)
    MyWorld.update()

    pygame.display.flip()
    clock.tick(FPS)

pygame.quit()
