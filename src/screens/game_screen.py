# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Game screen for playing state."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

import pygame

from .base_screen import BaseScreen

if TYPE_CHECKING:
    from rocket_rally.client_game_logic import GameLogic
    from rocket_rally.logic import CarSprite


class GameScreen(BaseScreen):
    """Game screen displaying the actual gameplay."""

    def __init__(self, game_logic: GameLogic) -> None:
        """Initialize the game screen.

        Args:
            game_logic: Reference to the GameLogic instance.
        """
        super().__init__(game_logic)

    def draw(self, screen: pygame.Surface) -> None:
        """Draw the game screen.

        Args:
            screen: The pygame surface to draw on.
        """
        from rocket_rally.gamestate import gamestate_to_lg

        game_playing = self.game_logic.game_playing
        gamestate = self.game_logic.gamestate

        new_state = gamestate_to_lg(gamestate, game_playing.cars, game_playing.ball)

        for i, sprite in enumerate(game_playing.cars):
            server_car = cast("CarSprite", new_state[i])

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
        game_playing.score["left"] = gamestate.score.left
        game_playing.score["right"] = gamestate.score.right

        # Draw
        game_playing.draw_game()
