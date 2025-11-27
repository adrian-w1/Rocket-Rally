import pygame
import logic as lg


def create_image(image: pygame.image, size: float) -> pygame.Surface:
    """Resizes images to screen resolution."""
    window_width = screen_width

    image_width = int(window_width * size)
    image_height = int(image.get_height() * (image_width / image.get_width()))

    return pygame.transform.scale(image, (image_width, image_height))


def get_image_size(image: pygame.Surface) -> tuple[int, int]:
    """Getting the size of an image."""
    return (image.get_width(), image.get_height())


def rotate_surface(
    surface: pygame.Surface, angle: int, pos: tuple[float, float]
) -> tuple[pygame.Surface, pygame.rect]:
    """Rotating a surface and return surface and rect."""
    rotated_surface = pygame.transform.rotate(surface, angle)
    rotated_rect = rotated_surface.get_rect(center=pos)
    return rotated_surface, rotated_rect


def check_circle_collision(pos: pygame.Vector2, radius: int) -> pygame.Vector2:
    """Checks if a circle is colliding."""
    # asked AI about collision with circles -> have to implement on my own
    return


def update_game(l: list[lg.Car | lg.Ball]) -> None:
    update_cars(l[0:3])
    ball = l[4]


def update_cars(l: list[lg.Car]) -> None:
    pkw = list[0]
    pkw2 = list[1]
    pkw3 = list[2]
    pkw4 = list[3]


pygame.init()

info = pygame.display.Info()
screen_width = int(info.current_w * 0.8)
screen_height = int(info.current_h * 0.8)
size = (screen_width, screen_height)
middle = (int(screen_width / 2), int(screen_height / 2))
screen = pygame.display.set_mode(size)

clock = pygame.time.Clock()
running = True
pkw = pygame.image.load('assets/cars/red.png')  # https://www.artstation.com/artwork/aeJ59
pkw2 = pygame.image.load('assets/cars/red_2.png')
pkw3 = pygame.image.load('assets/cars/yellow.png')
pkw4 = pygame.image.load('assets/cars/white.png')
ball = pygame.image.load('assets/ball.png')

player_pos = pygame.Vector2(screen_width / 2, screen_height / 2)
car_pos = pygame.Vector2(0, 0)
board = pygame.Rect(0, 0, screen_width, screen_height)

# home screen https://www.artstation.com/artwork/YBk0Yd

degree = 0
pkw = create_image(pkw, 0.05)
pkw_shape = pkw.get_rect(center=middle)
myCar = lg.Car(x=middle[0], y=middle[1], width=pkw_shape.width, height=pkw_shape.height)
myCar2 = lg.Car(0, 0, width=pkw_shape.width, height=pkw_shape.height)
myCar3 = lg.Car(x=size[0], y=size[1], width=pkw_shape.width, height=pkw_shape.height)
myCar4 = lg.Car(x=size[0], y=0, width=pkw_shape.width, height=pkw_shape.height)
myBall = lg.Ball(x=0, y=size[1], radius=screen_height * 0.05)
ball = create_image(ball, 0.05)

pkw2 = create_image(pkw2, 0.05)
pkw2_shape = pkw2.get_rect()
pkw2_shape.center = car_pos

pkw3 = create_image(pkw3, 0.05)
pkw3_shape = pkw3.get_rect()
pkw3_shape.center = car_pos

pkw4 = create_image(pkw4, 0.05)
pkw4_shape = pkw4.get_rect()
pkw4_shape.center = car_pos

ball = create_image(ball, 0.05)
ball_size = get_image_size(ball)
ball_pos = (int(screen_width / 2) + ball_size[0] / 2, int(screen_height / 2 + ball_size[0] / 2))

while running:
    # https://www.pygame.org/docs/
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    screen.fill('purple')
    # screen.blit(pkw, (myCar.x, myCar.y))
    screen.blit(pkw2, (0, 0))
    screen.blit(pkw3, (size[0] / 2, size[1] / 2))
    screen.blit(pkw4, (size[0] / 2, 0))
    screen.blit(ball, (myCar.x, myCar.y))
    rotated_pkw, pkw_shape = rotate_surface(pkw, degree, (myCar.x, myCar.y))
    screen.blit(rotated_pkw, pkw_shape)
    pygame.draw.rect(screen, (255, 0, 0), board, 1)

    keys = pygame.key.get_pressed()
    if keys[pygame.K_w] and myCar.y > board.top:
        myCar.apply_force(0, -0.5)
    if keys[pygame.K_s] and myCar.y + pkw_shape.height < board.bottom:
        myCar.apply_force(0, 0.5)
    if keys[pygame.K_a] and myCar.x > board.left:
        degree += 1
        rotated_pkw, pkw_shape = rotate_surface(pkw, degree, (myCar.x, myCar.y))
        # myCar.apply_force(-0.5, 0)
    if keys[pygame.K_d] and myCar.x + pkw_shape.width < board.right:
        # myCar.apply_force(0.5, 0)
        degree -= 1
        rotated_pkw, pkw_shape = rotate_surface(pkw, degree, (myCar.x, myCar.y))
    myCar.update()
    pygame.draw.rect(
        screen,
        (255, 0, 0),
        (myCar.x, myCar.y, pkw_shape.width, pkw_shape.height),
        1,
    )
    pkw_shape.x = myCar.x
    pkw_shape.y = myCar.y

    pygame.display.flip()

pygame.quit()
