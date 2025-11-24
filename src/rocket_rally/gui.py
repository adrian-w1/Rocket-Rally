import pygame


def create_image(image: pygame.image, size: float) -> pygame.Surface:
    """Resizes images to screen resolution."""
    window_width = screen_width

    image_width = int(window_width * size)
    image_height = int(image.get_height() * (image_width / image.get_width()))

    return pygame.transform.scale(image, (image_width, image_height))


def get_image_size(image: pygame.Surface) -> tuple[int, int]:
    """Getting the size of an image."""
    return (image.get_width(), image.get_height())


def check_circle_collision(pos: pygame.Vector2, radius: int) -> pygame.Vector2:
    """Checks if a circle is colliding."""
    # asked AI about collision with circles -> have to implement on my own
    return


class Ball:
    def __init__(self, x: float, y: float, vx: float, vy: float, friction: float) -> None:
        """Initializing the ball."""
        self.state = (x, y, vx, vy)
        self.friction = friction

    def move(
        self, state: tuple[float, float, float, float], friction: float
    ) -> tuple[float, float, float, float]:
        """Moving the ball."""
        x = state[0] + state[2] * friction
        y = state[1] + state[3] * friction
        return (x, y, state[2], state[3])


pygame.init()

info = pygame.display.Info()
screen_width = int(info.current_w * 0.8)
screen_height = int(info.current_h * 0.8)
size = (screen_width, screen_height)
middle = (int(screen_width / 2), int(screen_height / 2))
screen = pygame.display.set_mode(size)

clock = pygame.time.Clock()
running = True
speed = 0
pkw = pygame.image.load('assets/cars/red.png')  # https://www.artstation.com/artwork/aeJ59
pkw_2 = pygame.image.load('assets/cars/yellow.png')
ball = pygame.image.load('assets/ball.png')

player_pos = pygame.Vector2(screen_width / 2, screen_height / 2)
car_pos = pygame.Vector2(0, 0)
board = pygame.Rect(0, 0, screen_width, screen_height)

# home screen https://www.artstation.com/artwork/YBk0Yd

pkw = create_image(pkw, 0.05)
pkw_shape = pkw.get_rect(center=middle)
pkw_2 = create_image(pkw_2, 0.05)
pkw_2_shape = pkw_2.get_rect()
pkw_2_shape.center = car_pos
ball = create_image(ball, 0.05)
ball_size = get_image_size(ball)
ball_pos = (int(screen_width / 2) + ball_size[0] / 2, int(screen_height / 2 + ball_size[0] / 2))

while running:
    # https://www.pygame.org/docs/
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    screen.fill('purple')
    screen.blit(pkw, player_pos)
    screen.blit(pkw_2, car_pos)
    screen.blit(ball, (screen_width / 2, screen_height / 2))

    pygame.draw.circle(
        screen,
        (255, 0, 0),
        ball_pos,
        ball_size[0] / 2,
        1,
    )
    pygame.draw.rect(screen, (255, 0, 0), pkw_shape, 1)
    pygame.draw.rect(screen, (255, 0, 0), pkw_2_shape, 1)
    pygame.draw.rect(screen, (255, 0, 0), board, 1)

    keys = pygame.key.get_pressed()
    if keys[pygame.K_w] and pkw_shape.top > board.top:
        player_pos.y -= 300 * speed
    if keys[pygame.K_s] and pkw_shape.bottom < board.bottom:
        player_pos.y += 300 * speed
    if keys[pygame.K_a] and pkw_shape.left > board.left:
        player_pos.x -= 300 * speed
    if keys[pygame.K_d] and pkw_shape.right < board.right:
        player_pos.x += 300 * speed
    pkw_shape.topleft = player_pos

    if keys[pygame.K_UP] and pkw_2_shape.top > board.top:
        car_pos.y -= 300 * speed
    if keys[pygame.K_DOWN] and pkw_2_shape.bottom < board.bottom:
        car_pos.y += 300 * speed
    if keys[pygame.K_LEFT] and pkw_2_shape.left > board.left:
        car_pos.x -= 300 * speed
    if keys[pygame.K_RIGHT] and pkw_2_shape.right < board.right:
        car_pos.x += 300 * speed
    pkw_2_shape.topleft = car_pos

    pygame.display.flip()

    speed = clock.tick(60) / 500

pygame.quit()
