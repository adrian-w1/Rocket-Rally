"""TCP-Client mit gleichzeitg Senden (User-Input) und Empfangen."""

import asyncio


async def send_loop(writer: asyncio.StreamWriter) -> None:
    """Liest Benutzereingaben und sendet sie an den Server."""
    while True:
        # input() blockiert – deshalb in Thread auslagern
        text = await asyncio.to_thread(input, "Nachricht senden: ")

        # optional: leere Zeilen ignorieren
        if not text:
            continue

        writer.write((text + "\n").encode())
        await writer.drain()
        print(f"Gesendet: {text}")


async def receive_loop(reader: asyncio.StreamReader) -> None:
    """Empfängt Nachrichten vom Server und gibt sie aus."""
    while True:
        data = await reader.readline()
        if not data:
            print("Verbindung vom Server wurde geschlossen.")
            break

        message = data.decode().strip()
        # \n davor, damit es nicht mitten in der Eingabezeile landet
        print(f"\nEmpfangen: {message}")


async def main() -> None:
    reader, writer = await asyncio.open_connection("localhost", 8765)
    print("Verbunden mit Server")

    # Zwei parallele Tasks: senden & empfangen
    send_task = asyncio.create_task(send_loop(writer))
    recv_task = asyncio.create_task(receive_loop(reader))

    # Warten, bis eine von beiden fertig ist (z.B. Verbindung weg)
    done, pending = await asyncio.wait(
        {send_task, recv_task},
        return_when=asyncio.FIRST_COMPLETED,
    )

    # Restliche Tasks abbrechen
    for task in pending:
        task.cancel()

    writer.close()
    await writer.wait_closed()
    print("Verbindung geschlossen")


if __name__ == "__main__":
    asyncio.run(main())

    print("Programm beendet")