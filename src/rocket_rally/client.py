# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Client Executable Entry Point."""

from __future__ import annotations

import asyncio
import contextlib
import json
import queue
import threading

import pygame

SERVER_IP, PORT = '127.0.0.1', 8888


class GameClient:
    """Game client class."""

    def __init__(self, server_ip: str, port: int) -> None:
        """Initialize the game client."""
        self.server_ip = server_ip
        self.port = port
        # @philipp: hier müssen wir den Datentyp anpassen
        self.world_state: dict[str, list[int]] = {}
        # queues in asyncio are not thread safe (see https://docs.python.org/3/library/asyncio-queue.html)
        # that is why we are using normal queues
        self.receive_queue: queue.Queue[dict[str, object]] = queue.Queue()
        self.send_queue: queue.Queue[bytes] = queue.Queue()
        self.stop_event = threading.Event() # used for graceful shutdown


    # @philipp: hier müssen wir Datentyp anpassen
    # NOTE: we can put this or some similar function in the game logic file
    def process_logic(self) -> None:
        """Process game logic updates. For now this is only processing the state messages."""
        try:
            # we apply all (new) messages in the queue to the game state
            while True:
                # returns an item if one is immediately available, else raises QueueEmpty
                msg = self.receive_queue.get_nowait()
                if msg.get('type') == 'state' and isinstance(msg.get('players'), dict):
                    self.world_state = msg['players']  # type: ignore[assignment]
        except queue.Empty:
            pass


    # NOTE: we can put this or some similar function in the game logic file
    def process_input(self) -> None:
        """Process input events."""
        dx, dy = 0, 0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.stop_event.set()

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
            # NOTE: this should be a seperate function that just puts data to queue
            msg_json = json.dumps({'dx': dx, 'dy': dy}) + '\n'
            self.send_queue.put_nowait(msg_json.encode())

    def run_game_loop(self) -> None:
        """Run the game loop on the main thread."""
        pygame.init()
        screen = pygame.display.set_mode((800, 600))
        pygame.display.set_caption('Rocket Rally Client')
        clock = pygame.time.Clock()

        try:
            while not self.stop_event.is_set():
                # NOTE: we could put all the tasks inside here into the different files
                # NOTE: we can also put the main game state machine in here.
                self.process_logic()
                self.process_input()

                # Draw
                screen.fill((0, 0, 0))
                for p_id, pos in self.world_state.items():
                    color = (0, 255, 0) if p_id else (255, 0, 0)
                    pygame.draw.circle(screen, color, (int(pos[0]), int(pos[1])), 10)
                pygame.display.flip()

                # Maintain 60 FPS
                # It does not yield control to the asyncio loop because they are in separate threads
                # Asyncio loop (Main Thread) runs independently of the game loop thread
                # So, the network tasks run in parallel with the game loop thread (OS handled)
                clock.tick(60)
        finally:
            pygame.quit()
            self.stop_event.set()

    async def network_receiver(self, reader: asyncio.StreamReader) -> None:
        """Receive messages."""
        try:
            while not self.stop_event.is_set():
                data = await reader.readline()
                if not data:
                    break
                try:
                    msg = json.loads(data.decode())
                    self.receive_queue.put_nowait(msg) # put_nowait is non-blocking
                except json.JSONDecodeError:
                    pass
        except (asyncio.CancelledError, ConnectionResetError):
            pass
        finally:
            self.stop_event.set()

    async def network_sender(self, writer: asyncio.StreamWriter) -> None:
        """Whenever the send queue is not empty, send the message."""
        try:
            while not self.stop_event.is_set():
                try:
                    # queue.get() blocks, we run it in a thread to avoid freezing the main loop
                    msg = await asyncio.to_thread(self.send_queue.get, timeout=0.1)
                    writer.write(msg)
                    await writer.drain()
                except queue.Empty:
                    pass
        except (asyncio.CancelledError, ConnectionResetError):
            pass

    async def run(self) -> None:
        """Run the client."""
        try:
            reader, writer = await asyncio.open_connection(self.server_ip, self.port)
        except ConnectionRefusedError:
            print('Could not connect to server.')
            return

        # Network tasks (first thread)
        sender_task = asyncio.create_task(self.network_sender(writer))
        receiver_task = asyncio.create_task(self.network_receiver(reader))

        # Game loop task (second thread)
        game_task = asyncio.create_task(asyncio.to_thread(self.run_game_loop))

        # Wait for game loop to finish (it controls stop_event)
        await game_task

        # Cleanup
        writer.close()
        sender_task.cancel()
        receiver_task.cancel()
        await asyncio.gather(sender_task, receiver_task, return_exceptions=True)
        await writer.wait_closed()
        print('Client shutdown gracefully.')


async def main() -> None:
    """Run the client."""
    client = GameClient(SERVER_IP, PORT)
    await client.run()


def run() -> None:
    """Entry point for the client."""
    # this was done by AI to be able to stop the server with CTRL + C
    # apparently the keyboard interrupt was conflicitng with the asyncio loop
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(main())


if __name__ == '__main__':
    run()
