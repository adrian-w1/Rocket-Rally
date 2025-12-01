# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""GUI für Rocket Rally Game (Bis jetzt unabhängig von Logik)."""

import math
from pathlib import Path

import pygame
import pygame.draw

from . import logic as lg


def draw_rectangle(
    screen: pygame.Surface,
    pos: tuple[float, float],
    size: tuple[float, float],
    image: pygame.Surface,
    rotation: int = 0,
) -> tuple[pygame.Surface, pygame.Rect]:
    # https://stackoverflow.com/questions/36510795/rotating-a-rectangle-not-image-in-pygame
    """Draw a rectangle, centered at x, y."""
    """
    Arguments:
      x (int/float):
        The x coordinate of the center of the shape.
      y (int/float):
        The y coordinate of the center of the shape.
      width (int/float):
        The width of the rectangle.
      height (int/float):
        The height of the rectangle.
      color (str):
        Name of the fill color, in HTML format.
    """
    rotated_image = pygame.transform.rotate(image, rotation)
    rect = rotated_image.get_rect(center=(pos[0], pos[1]))

    points = []

    # The distance from the center of the rectangle to
    # one of the corners is the same for each corner.
    radius = math.sqrt((size[1] / 2) ** 2 + (size[0] / 2) ** 2)

    # Get the angle to one of the corners with respect
    # to the x-axis.
    angle = math.atan2(size[1] / 2, size[0] / 2)

    # Transform that angle to reach each corner of the rectangle.
    angles = [angle, -angle + math.pi, angle + math.pi, -angle]

    # Convert rotation from degrees to radians.
    rot_radians = (math.pi / 180) * rotation

    # Calculate the coordinates of each point.
    for angle in angles:
        y_offset = -1 * radius * math.sin(angle + rot_radians)
        x_offset = radius * math.cos(angle + rot_radians)
        points.append((pos[0] + x_offset, pos[1] + y_offset))

    pygame.draw.polygon(screen, (255, 0, 0), points, width=2)

    return rotated_image, rect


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

clock = pygame.time.Clock()
running = True
current_dir = Path(__file__).parent
pkw = pygame.image.load(
    str(current_dir / 'assets' / 'cars' / 'red.png')
)  # https://www.artstation.com/artwork/aeJ59

board = pygame.Rect(0, 0, screen_width, screen_height)

degree = 0
pkw_orginal = create_image(pkw, 0.05)
pkw_shape = pkw.get_rect(center=(screen_width / 2, screen_height / 2))
MyCar = lg.Car(
    x=screen_width / 2, y=screen_height / 2, width=pkw_shape.width, height=pkw_shape.height
)

while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    screen.fill('gray')
    rotated_pkw, pkw_shape = draw_rectangle(
        screen,
        (MyCar.x, MyCar.y),
        (pkw_orginal.get_width(), pkw_orginal.get_height()),
        pkw_orginal,
        degree,
    )
    screen.blit(rotated_pkw, pkw_shape)
    pygame.draw.rect(screen, (255, 0, 0), board, 1)

    keys = pygame.key.get_pressed()

    if keys[pygame.K_w] and MyCar.y > board.top:
        MyCar.apply_force(0, -0.5)

    if keys[pygame.K_s] and MyCar.y + pkw_shape.height < board.bottom:
        MyCar.apply_force(0, 0.5)

    if keys[pygame.K_a] and MyCar.x > board.left:
        MyCar.apply_force(-0.3, 0)
        degree += 1

    if keys[pygame.K_d] and MyCar.x + pkw_shape.width < board.right:
        MyCar.apply_force(0.3, 0)
        degree -= 1

    MyCar.update()

    pygame.display.flip()

pygame.quit()
