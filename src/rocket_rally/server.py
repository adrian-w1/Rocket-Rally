# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Server Executable Entry Point."""

from __future__ import annotations

import asyncio
import contextlib
import json

clients = {} # format: {writer: {"id": str, "addr": str}}
positions = {} # format: {id: [x, y]}

async def handle_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    """Handle a client connection.

    Args:
        reader: The asyncio StreamReader for the connection.
        writer: The asyncio StreamWriter for the connection.
    """
    addr = writer.get_extra_info('peername')
    client_id = f'{addr[0]}:{addr[1]}'
    print(f'New connection: {client_id}')
    clients[writer] = {'id': client_id, 'addr': addr}
    positions[client_id] = [400, 300] # Start middle

    try:
        while True:
            data = await reader.readline()
            if not data:
                break
            try:
                msg = json.loads(data.decode())
                # Update server-side state based on inputs
                if 'dx' in msg:
                    positions[client_id][0] += msg['dx'] * 5
                if 'dy' in msg:
                    positions[client_id][1] += msg['dy'] * 5
            except json.JSONDecodeError:
                pass
    except asyncio.CancelledError:
        pass
    finally:
        print(f'Closing {client_id}')
        clients.pop(writer, None)
        positions.pop(client_id, None)
        writer.close()
        await writer.wait_closed()

async def broadcast_loop() -> None:
    """Broadcast the game state to all connected clients."""
    while True:
        if clients:
            state = json.dumps({'type': 'state', 'players': positions}) + '\n'
            # Create a list of writers to remove if they fail
            disconnected = []
            for writer in clients:
                try:
                    writer.write(state.encode())
                    await writer.drain()
                except OSError:
                    disconnected.append(writer)
            for w in disconnected: # Cleanup dead sockets
                clients.pop(w, None)
        await asyncio.sleep(0.016) # ~60 ticks

async def main() -> None:
    """Run the server."""
    server = await asyncio.start_server(handle_client, '127.0.0.1', 8888)
    print('Server running on 127.0.0.1:8888 (Ctrl+C to quit)')

    # Run broadcast loop and server as tasks
    broadcast_task = asyncio.create_task(broadcast_loop())

    async with server:
        try:
            # Wait forever (until cancelled by KeyboardInterrupt)
            await asyncio.get_running_loop().create_future()
        except asyncio.CancelledError:
            pass
        finally:
            # Cleanup phase
            broadcast_task.cancel()
            server.close()
            await server.wait_closed()
            # Cancel all client handlers
            tasks = [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            print('Server shutdown complete.')

if __name__ == '__main__':
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(main())
