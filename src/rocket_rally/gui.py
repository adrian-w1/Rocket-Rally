# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""GUI für Rocket Rally Game (Bis jetzt unabhängig von Logik)."""

import math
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
pkw = pygame.image.load(
    str(current_dir / 'assets' / 'cars' / 'red.png')
)  # https://www.artstation.com/artwork/aeJ59

board = pygame.Rect(0, 0, screen_width, screen_height)

pkw_orginal = create_image(pkw, 0.05)
pkw_width, pkw_height = pkw_orginal.get_size()
pkw_shape = pkw.get_rect(width=pkw_width, height=pkw_height)

ball = pygame.image.load(str(current_dir / 'assets' / 'icon.png'))
ball_original = create_image(ball, 0.03)
ball_width, ball_height = ball_original.get_size()

# Initialize World
MyWorld = lg.World(width=screen_width, height=screen_height)

# Initialize Ball
MyBall = lg.Ball(x=screen_width // 2, y=screen_height // 2, radius=ball_height // 2)
MyWorld.balls.append(MyBall)
# Initialize Car
MyCar = lg.Car(
    x=screen_width // 4, y=screen_height // 4, width=pkw_shape.width, height=pkw_shape.height
)
MyWorld.cars.append(MyCar)

clock = pygame.time.Clock()
FPS = 60

running = True

while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    screen.fill('gray')

    keys = pygame.key.get_pressed()

    if keys[pygame.K_w]:
        MyCar.apply_force(0, -1)

    if keys[pygame.K_s]:
        MyCar.apply_force(0, 1)

    if keys[pygame.K_a]:
        MyCar.apply_force(-1, 0)

    if keys[pygame.K_d]:
        MyCar.apply_force(1, 0)

    for i, MyCar in enumerate(MyWorld.cars):
        rect = pygame.Rect(
            int(MyCar.x - MyCar.width / 2),
            int(MyCar.y - MyCar.height / 2),
            MyCar.width,
            MyCar.height,
        )
        pygame.draw.rect(screen, (255, 0, 0), rect, 1)
        screen.blit(pkw_orginal, rect)

    for MyBall in MyWorld.balls:
        pygame.draw.circle(screen, (255, 255, 255), (int(MyBall.x), int(MyBall.y)), MyBall.radius)
        ball_rect = ball_original.get_rect(center=(int(MyBall.x), int(MyBall.y)))

        screen.blit(ball_original, ball_rect)

    pygame.draw.rect(screen, (255, 0, 0), board, 1)

    MyCar.update()
    MyWorld.update()
    pygame.display.flip()
    clock.tick(FPS)

pygame.quit()
