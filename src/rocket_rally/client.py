# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Client Executable Entry Point."""

from __future__ import annotations

import asyncio
import contextlib
import json

import pygame

SERVER_IP, PORT = '127.0.0.1', 8888


class GameClient:
    """Game client class."""

    def __init__(self, server_ip: str, port: int) -> None:
        """Initialize the game client.

        Args:
            server_ip: The server IP address.
            port: The server port.
        """
        self.server_ip = server_ip
        self.port = port
        self.world_state: dict[str, list[int]] = {}
        self.running = True

    async def network_loop(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        """Receive game state updates from the server.

        Args:
            reader: The asyncio StreamReader for the connection.
            writer: The asyncio StreamWriter for the connection.
        """
        try:
            while self.running:
                data = await reader.readline()
                if not data:
                    break
                msg = json.loads(data.decode())
                if msg.get('type') == 'state':
                    self.world_state = msg['players']
        except (asyncio.CancelledError, ConnectionResetError):
            pass
        finally:
            self.running = False
            writer.close()
            await writer.wait_closed()

    def handle_input(self) -> tuple[int, int]:
        """Handle user input.

        Returns:
            A tuple (dx, dy) representing the movement vector.
        """
        dx, dy = 0, 0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False

        keys = pygame.key.get_pressed()
        if keys[pygame.K_LEFT]:
            dx = -1
        if keys[pygame.K_RIGHT]:
            dx = 1
        if keys[pygame.K_UP]:
            dy = -1
        if keys[pygame.K_DOWN]:
            dy = 1
        return dx, dy

    async def game_loop(self, writer: asyncio.StreamWriter) -> None:
        """Run the game loop.

        Args:
            writer: The asyncio StreamWriter to send updates to the server.
        """
        pygame.init()
        screen = pygame.display.set_mode((800, 600))
        pygame.display.set_caption('Asyncio Client')

        try:
            while self.running:
                dx, dy = self.handle_input()

                if dx != 0 or dy != 0:
                    msg = json.dumps({'dx': dx, 'dy': dy}) + '\n'
                    writer.write(msg.encode())
                    await writer.drain()

                screen.fill((0, 0, 0))
                for p_id, pos in self.world_state.items():
                    color = (0, 255, 0) if p_id else (255, 0, 0)  # Just a dot color
                    pygame.draw.circle(screen, color, (int(pos[0]), int(pos[1])), 10)

                pygame.display.flip()
                # Important: Yield control back to asyncio event loop
                await asyncio.sleep(0.016)
        except asyncio.CancelledError:
            pass
        finally:
            pygame.quit()

    async def run(self) -> None:
        """Run the client."""
        try:
            reader, writer = await asyncio.open_connection(self.server_ip, self.port)
        except ConnectionRefusedError:
            print('Could not connect to server.')
            return

        game_task = asyncio.create_task(self.game_loop(writer))
        net_task = asyncio.create_task(self.network_loop(reader, writer))

        # Wait until one loop finishes (either window closed or connection lost)
        _, pending = await asyncio.wait(
            [game_task, net_task], return_when=asyncio.FIRST_COMPLETED
        )

        # Cancel the other task
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
        print('Client shutdown gracefully.')


async def main() -> None:
    """Run the client."""
    client = GameClient(SERVER_IP, PORT)
    await client.run()


if __name__ == '__main__':
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(main())
