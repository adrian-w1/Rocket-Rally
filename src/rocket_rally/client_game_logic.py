# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Game Logic."""

from __future__ import annotations

import queue
from typing import TYPE_CHECKING, cast

import pygame

from rocket_rally.gamestate import Gamestate, GamestateDict, SimpleBall, gamestate_from_dict

if TYPE_CHECKING:
    from .client import GameClient


class GameLogic:
    """Game Logic class handling the game loop, input, and drawing."""

    def __init__(self, client: GameClient) -> None:
        """Initialize the game logic."""
        self.client = client  # this is important for the stop event
        self.gamestate = Gamestate({}, SimpleBall(), 0)

    def process_logic(self) -> None:
        """Process game logic updates. For now this is only processing the state messages."""
        try:
            # we apply all (new) messages in the queue to the game state
            while True:
                # returns an item if one is immediately available, else raises QueueEmpty
                msg = self.client.receive_queue.get_nowait()
                if msg.get('type') == 'state' and isinstance(msg.get('players'), dict):
                    msg_no_type = {k: v for k, v in msg.items() if k != 'type'}
                    gamestate_dict = cast('GamestateDict', msg_no_type)
                    self.gamestate = gamestate_from_dict(gamestate_dict)
        except queue.Empty:
            pass

    def process_input(self) -> None:
        """Process input events."""
        dx, dy = 0, 0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.client.stop_event.set()

        # this collects all keys that were pressed between last frame and this frame
        keys = pygame.key.get_pressed()
        if keys[pygame.K_LEFT]:
            dx = -1
        if keys[pygame.K_RIGHT]:
            dx = 1
        if keys[pygame.K_UP]:
            dy = -1
        if keys[pygame.K_DOWN]:
            dy = 1

        # construct message with deltas if there are changes and put it in the send queue
        if dx != 0 or dy != 0:
            self.client.put_to_send_queue({'dx': dx, 'dy': dy})

    def draw(self, screen: pygame.Surface) -> None:
        """Draw the game state."""
        player_colors = {
            'p1': (0, 255, 0),
            'p2': (255, 0, 0),
            'p3': (0, 0, 255),
            'p4': (255, 255, 0),
        }
        screen.fill((0, 0, 0))
        for p_id, player in self.gamestate.players.items():
            color = player_colors.get(p_id, (200, 200, 200))
            pygame.draw.circle(screen, color, (int(player.pos.x), int(player.pos.y)), 10)
        pygame.display.flip()

    def run_game_loop(self) -> None:
        """Run the game loop on the main thread."""
        pygame.init()
        screen = pygame.display.set_mode((800, 600))
        pygame.display.set_caption('Rocket Rally Client')
        clock = pygame.time.Clock()

        try:
            while not self.client.stop_event.is_set():
                # NOTE: we could put all the tasks inside here into the different files
                # NOTE: we can also put the main game state machine in here.
                self.process_logic()
                self.process_input()

                # Draw
                self.draw(screen)

                # Maintain 60 FPS
                # It does not yield control to the asyncio loop because they are in separate threads
                # Asyncio loop (Main Thread) runs independently of the game loop thread
                # So, the network tasks run in parallel with the game loop thread (OS handled)
                clock.tick(60)
        finally:
            pygame.quit()
            self.client.stop_event.set()
