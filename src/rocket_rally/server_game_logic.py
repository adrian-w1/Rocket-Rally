# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Server Game Logic."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .server import Server


class ServerGameLogic:
    """Server Game Logic class handling the game state and updates."""

    def __init__(self, server: Server) -> None:
        """Initialize the server game logic."""
        self.server = server
        self.positions: dict[str, list[int]] = {}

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
                    self.positions[client_id] = [400, 300]
                elif msg.get('type') == 'leave':
                    self.positions.pop(client_id, None)
                elif client_id in self.positions:
                    # NOTE: replace with main logic
                    if 'dx' in msg and isinstance(msg['dx'], (int, float)):
                        self.positions[client_id][0] += int(msg['dx'] * 5)
                    if 'dy' in msg and isinstance(msg['dy'], (int, float)):
                        self.positions[client_id][1] += int(msg['dy'] * 5)
        except asyncio.QueueEmpty:
            pass

        # Broadcast state
        state_msg = json.dumps({'type': 'state', 'players': self.positions}) + '\n'
        self.server.send_queue.put_nowait(state_msg.encode())

    async def run_logic_loop(self) -> None:
        """Run the game logic loop."""
        try:
            while not self.server.stop_event.is_set():
                self.process_updates()
                await asyncio.sleep(0)  # server does not need to sleep, just give back control
        except asyncio.CancelledError:
            pass
