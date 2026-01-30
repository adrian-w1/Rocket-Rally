# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Game screen for playing state."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

import pygame

from rocket_rally.gamestate import gamestate_to_lg

from .base_screen import BaseScreen

if TYPE_CHECKING:
    from rocket_rally.client_game_logic import GameLogic
    from rocket_rally.gui import PlayingGame
    from rocket_rally.logic import CarSprite


class GameScreen(BaseScreen):
    """Game screen displaying the actual gameplay."""

    def __init__(self, game_logic: GameLogic, playing_game: PlayingGame) -> None:
        """Initialize the game screen.

        Args:
            game_logic: Reference to the GameLogic instance.
            playing_game: Reference to the GUI instance.
        """
        super().__init__(game_logic, playing_game)

        self.playing_game = playing_game
        self.time = playing_game.timer
        self.go_end_time = 1
        self.antialias = True

        # Pause state
        self.paused = False

        # Fonts
        self.font_path = playing_game.score_font_path
        self.font = pygame.font.Font(self.font_path, 400)
        self.font_button = pygame.font.Font(playing_game.font, 48)

        # Dark color scheme
        self.button_color = (80, 80, 90)
        self.button_hover_color = (100, 100, 110)
        self.button_text_color = (240, 240, 250)
        self.text_color = (240, 240, 250)

        # Pause button (top-right, next to timer)
        self.pause_button = pygame.Rect(1110, 10, 80, 40)

        # Pause menu buttons (center of screen)
        button_width = 200
        button_height = 60
        button_spacing = 20
        center_x = 600  # 1200 / 2
        center_y = 350  # Adjusted for 800 height

        self.resume_button = pygame.Rect(
            center_x - button_width // 2, center_y, button_width, button_height
        )

        self.quit_button = pygame.Rect(
            center_x - button_width // 2,
            center_y + button_height + button_spacing,
            button_width,
            button_height,
        )

    def handle_click(self, pos: tuple[int, int]) -> None:
        """Handle mouse click on game screen buttons.

        Args:
            pos: Mouse position (x, y).
        """
        if not self.paused:
            # Check pause button
            if self.pause_button.collidepoint(pos):
                self.paused = True
        elif self.resume_button.collidepoint(pos):
            # Resume game
            self.paused = False
        elif self.quit_button.collidepoint(pos):
            # Quit to menu
            self.game_logic.reset_to_menu()
            self.game_logic.client.signal_disconnect()

    def draw(self, screen: pygame.Surface) -> None:
        """Draw the game screen.

        Args:
            screen: The pygame surface to draw on.
        """
        game_playing = self.playing_game
        gamestate = self.game_logic.gamestate

        new_state = gamestate_to_lg(
            gamestate, list(game_playing.car_group.sprites()), game_playing.ball
        )

        for i, sprite in enumerate(game_playing.car_group):
            server_car = cast('CarSprite', new_state[i])

            sprite.position.x = server_car.position.x
            sprite.position.y = server_car.position.y

            sprite.heading = server_car.heading
            sprite.speed = server_car.speed

        # Update ball
        server_ball = new_state[4]
        game_playing.ball.pos.x = server_ball.pos.x
        game_playing.ball.pos.y = server_ball.pos.y
        game_playing.ball.rect.center = (round(server_ball.pos.x), round(server_ball.pos.y))

        game_playing.timer = self.game_logic.timer
        # Update score
        game_playing.score['left'] = gamestate.score.left
        game_playing.score['right'] = gamestate.score.right

        for i, boost in enumerate(game_playing.boosts):
            boost.active = gamestate.boosts_alive[i]

        # Draw
        game_playing.draw_game(self.game_logic.my_player_id)

        # Draw pause button
        self._draw_pause_button(screen)

        # Draw pause menu if paused
        if self.paused:
            self._draw_pause_menu(screen)

        if gamestate.countdown > 0 or self.go_timer > 0:
            self.draw_countdown(screen, gamestate.countdown)

    # make this function non private so draw() doesn't have
    # to be called with heavy mocking in the test

    def draw_countdown(self, screen: pygame.Surface, current_countdown: int) -> None:
        """Renders the match start countdown and 'GO!' signal onto the screen."""
        tick_rate = self.game_logic.gamestate.tick_rate
        if current_countdown > 0:
            seconds = (current_countdown - 1) // tick_rate + 1
            text = str(seconds)

            # 1.67 makes it so the displaytime of GO! is good
            self.go_timer = tick_rate * 1.67

            if current_countdown % tick_rate < (tick_rate // 2):
                return

        else:
            if self.go_timer <= 0:
                return
            text = 'GO!'
            self.go_timer -= 2

        color = (255, 255, 255)
        surf = self.font.render(text, self.antialias, color)

        rect = surf.get_rect(center=(screen.get_width() // 2, screen.get_height() // 2))
        screen.blit(surf, rect)

    def _draw_pause_button(self, screen: pygame.Surface) -> None:
        """Draw pause button in top-right corner.

        Args:
            screen: The pygame surface to draw on.
        """
        mouse_pos = pygame.mouse.get_pos()

        # Draw pause button
        is_hover = self.pause_button.collidepoint(mouse_pos) and not self.paused
        pause_color = self.button_hover_color if is_hover else self.button_color
        pygame.draw.rect(screen, pause_color, self.pause_button)
        pygame.draw.rect(screen, (50, 50, 60), self.pause_button, 2)
        pause_text = pygame.font.Font(None, 36).render('II', self.antialias, self.button_text_color)
        pause_text_rect = pause_text.get_rect(center=self.pause_button.center)
        screen.blit(pause_text, pause_text_rect)

    def _draw_pause_menu(self, screen: pygame.Surface) -> None:
        """Draw pause menu overlay.

        Args:
            screen: The pygame surface to draw on.
        """
        # Draw semi-transparent overlay
        overlay = pygame.Surface((1200, 800))
        overlay.set_alpha(200)
        overlay.fill((20, 20, 30))
        screen.blit(overlay, (0, 0))

        # Draw PAUSED title
        title_font = pygame.font.Font(None, 80)
        title = title_font.render('PAUSED', self.antialias, self.text_color)
        screen.blit(title, (600 - title.get_width() // 2, 200))

        mouse_pos = pygame.mouse.get_pos()

        # Draw Resume button
        resume_hover = self.resume_button.collidepoint(mouse_pos)
        resume_color = self.button_hover_color if resume_hover else self.button_color
        pygame.draw.rect(screen, resume_color, self.resume_button)
        pygame.draw.rect(screen, (50, 50, 60), self.resume_button, 3)
        resume_text = self.font_button.render('RESUME', self.antialias, self.button_text_color)
        resume_text_rect = resume_text.get_rect(center=self.resume_button.center)
        screen.blit(resume_text, resume_text_rect)

        # Draw Quit button
        quit_hover = self.quit_button.collidepoint(mouse_pos)
        quit_color = self.button_hover_color if quit_hover else self.button_color
        pygame.draw.rect(screen, quit_color, self.quit_button)
        pygame.draw.rect(screen, (50, 50, 60), self.quit_button, 3)
        quit_text = self.font_button.render('QUIT', self.antialias, self.button_text_color)
        quit_text_rect = quit_text.get_rect(center=self.quit_button.center)
        screen.blit(quit_text, quit_text_rect)
