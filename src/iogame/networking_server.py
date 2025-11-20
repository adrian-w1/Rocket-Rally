"""Minimal TCP socket server - empfängt Nachrichten und antwortet."""
import asyncio

connected: set[asyncio.StreamWriter] = set()

async def broadcast(message: str) -> None:
    """Sendet message an alle verbundenen Clients (optional ohne sender)."""
    if not connected:
        return

    # Nachricht einmal vorbereiten
    data = (message + '\n').encode()

    # An alle schreiben
    for writer in connected:
        writer.write(data)

    # Alle Writes gleichzeitig flushen
    await asyncio.gather(
        *(w.drain() for w in connected),
        return_exceptions=True,
    )



async def handle_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    """Empfängt Nachrichten vom Client und antwortet."""
    addr = writer.get_extra_info('peername')
    print(f'Client verbunden: {addr}')
    connected.add(writer)
    try:
        while True:
            data = await reader.read(1024)
            if not data:
                break
            message = data.decode().strip()
            print(f'Empfangen: {message}')
            await broadcast(message)
    finally:
        print(f'Client getrennt: {addr}')
        writer.close()
        connected.discard(writer)
        await writer.wait_closed()


async def main() -> None:
    """Startet den Server auf localhost:8765."""
    server = await asyncio.start_server(handle_client, 'localhost', 8765)
    addr = server.sockets[0].getsockname()
    print(f'Server läuft auf {addr}')
    async with server:
        await server.serve_forever()


if __name__ == '__main__':
    asyncio.run(main())
