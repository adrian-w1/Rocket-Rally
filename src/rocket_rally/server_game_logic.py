# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Server Game Logic."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from rocket_rally.gamestate import Gamestate, Player, SimpleBall, gamestate_to_json

if TYPE_CHECKING:
    from rocket_rally.server import Server


class ServerGameLogic:
    """Server Game Logic class handling the game state and updates."""

    def __init__(self, server: Server) -> None:
        """Initialize the server game logic."""
        self.server = server
        self.client_to_player: dict[str, str] = {}
        self.gamestate = Gamestate({}, SimpleBall(), 0)

    def process_updates(self) -> None:
        """Process game updates."""
        # Process all pending inputs
        try:
            # NOTE: we can implement the main game state machine for the server here
            # stay here until the queue is empty
            while True:
                # get data from the receive queue
                client_id, msg = self.server.receive_queue.get_nowait()

                if msg.get('type') == 'join':
                    print(f'Processing join for {client_id}')
                    next_pid = f'p{len(self.client_to_player) + 1}'
                    self.client_to_player[client_id] = next_pid
                    self.gamestate.players[next_pid] = Player(next_pid)
                    self.gamestate.players[next_pid].pos.x = 400
                    self.gamestate.players[next_pid].pos.y = 300
                elif msg.get('type') == 'leave':
                    pid = self.client_to_player.pop(client_id, None)
                    if pid:
                        self.gamestate.players.pop(pid, None)
                elif self.client_to_player[client_id] in self.gamestate.players:
                    # NOTE: replace with main logic
                    pid = self.client_to_player[client_id]
                    if 'dx' in msg and isinstance(msg['dx'], (int, float)):
                        self.gamestate.players[pid].pos.x += int(msg['dx'] * 5)
                    if 'dy' in msg and isinstance(msg['dy'], (int, float)):
                        self.gamestate.players[pid].pos.y += int(msg['dy'] * 5)
        except asyncio.QueueEmpty:
            pass

        # Broadcast state
        state_msg = gamestate_to_json(self.gamestate)
        self.server.send_queue.put_nowait(state_msg.encode())

    async def run_logic_loop(self) -> None:
        """Run the game logic loop at a fixed tick rate.

        The server runs at 60 ticks per second to match client frame rate.
        Previously there was no rate limiting, the loop ran thousands of times per second,
        flooding the network and causing lag with multiple clients.
        Flo had issues and Daniel did not (probably because Flo uses WSL and has less CPU available
        which is why it showed up first for him).
        """
        tick_rate = 60  # ticks per second (match client FPS)
        tick_interval = 1.0 / tick_rate
        try:
            while not self.server.stop_event.is_set():
                self.process_updates()
                await asyncio.sleep(tick_interval)  # ~16.67ms per tick at 60 TPS
        except asyncio.CancelledError:
            pass
