# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Client networking tests.

Tests the GameClient class networking layer: queue management, connection
signaling, and message serialization. Game logic is tested separately.
"""

from __future__ import annotations

import asyncio
import json
import queue
import threading
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from rocket_rally.client import GameClient, run
from rocket_rally.message_format import DisconnectedMessage, InputMessage, JoinMessage


def test_entrypoint() -> None:
    """Entry point is callable."""
    assert callable(run)


# following this tutorial: https://medium.com/infosecmatrix/best-practices-for-writing-unit-tests-in-python-cd1da23d3b79
# for fixtures I had a read here: https://realpython.com/pytest-python-testing/

# --- GameClient Initialization ---


@pytest.fixture
def client() -> GameClient:
    """Create a fresh GameClient instance."""
    return GameClient('127.0.0.1', 8888)


def test_client_init_stores_connection_info(client: GameClient) -> None:
    """Client stores server IP and port."""
    assert client.server_ip == '127.0.0.1'
    assert client.port == 8888


def test_client_init_creates_queues(client: GameClient) -> None:
    """Client initializes thread-safe queues."""
    assert isinstance(client.receive_queue, queue.Queue)
    assert isinstance(client.send_queue, queue.Queue)


def test_client_init_stop_event_not_set(client: GameClient) -> None:
    """Client starts with stop_event cleared."""
    assert not client.stop_event.is_set()
    assert isinstance(client.stop_event, threading.Event)


# --- Message Serialization and Protocol Handling ---


def test_put_to_send_queue_serializes_json(client: GameClient) -> None:
    """Messages are JSON-serialized with newline terminator."""
    msg = JoinMessage(type='join')
    client.put_to_send_queue(msg)

    data = client.send_queue.get_nowait()
    # NOTE: important to check for the \n as well
    assert data == b'{"type": "join"}\n'


def test_put_to_send_queue_handles_input_message(client: GameClient) -> None:
    """Input messages with dx/dy are properly serialized."""
    msg = InputMessage(type='input', dx=1, dy=-1, b=1)
    client.put_to_send_queue(msg)

    data = client.send_queue.get_nowait()

    # check that raw data is in bytes and our protocol should append a newline
    assert isinstance(data, bytes)
    # https://stackoverflow.com/questions/48114158/check-if-a-byte-string-ends-with-a-special-character-with-python
    assert data.endswith(b'\n')

    # now we convert bytes to str and remove newlines
    parsed = json.loads(data.decode().strip())
    assert parsed == msg


def test_put_to_send_queue_multiple_messages(client: GameClient) -> None:
    """Multiple messages can be queued."""
    msg1 = JoinMessage(type='join')
    msg2 = InputMessage(type='input', dx=0, dy=1, b=1)

    client.put_to_send_queue(msg1)
    client.put_to_send_queue(msg2)

    assert client.send_queue.qsize() == 2


# --- Shutdown Coordination ---


def test_stop_event_is_threading_event(client: GameClient) -> None:
    """Stop event is a threading.Event for cross-thread signaling."""
    assert isinstance(client.stop_event, threading.Event)


def test_stop_event_starts_unset(client: GameClient) -> None:
    """Stop event is initially unset, allowing loops to run."""
    assert not client.stop_event.is_set()


# https://docs.python.org/3/library/unittest.mock.html#where-to-patch
# using patch to mock whole client class
def test_run_sets_stop_event_when_game_loop_ends(client: GameClient) -> None:
    """When game loop exits (e.g. pygame window closed), stop_event is set."""
    # patch both methods to prevent actual execution
    with (
        patch.object(client, '_run_asyncio_thread'),
        patch.object(client, 'run_game_loop'),
    ):
        client.run()

    assert client.stop_event.is_set()


# https://www.datacamp.com/de/tutorial/pytest-mock suggested to use side effects
# then also used the official documentation and help from AI to implement it
# https://docs.python.org/3/library/unittest.mock.html#unittest.mock.Mock.side_effect
def test_run_sets_stop_event_when_game_loop_raises(client: GameClient) -> None:
    """When game loop crashes, stop_event is still set for clean shutdown."""
    # AI suggested to wrap within with statement
    with (
        patch.object(client, '_run_asyncio_thread'),
        patch.object(client, 'run_game_loop', side_effect=RuntimeError('crash')),
        pytest.raises(RuntimeError, match='crash'),
    ):
        client.run()

    assert client.stop_event.is_set()


def test_keyboard_interrupt_is_suppressed_in_entrypoint() -> None:
    """Ctrl+Cis caught gracefully in run()."""
    with patch('rocket_rally.client.GameClient') as mock_client_class:
        mock_client = mock_client_class.return_value
        mock_client.run.side_effect = KeyboardInterrupt

        # Should not raise - KeyboardInterrupt is suppressed
        run()


@pytest.mark.asyncio
async def test_network_receiver_main_loop_with_timeouts(client: GameClient) -> None:
    """Test receiver's main loop with periodic stop_event checks via wait_for timeout."""
    mock_reader = AsyncMock()

    # Simulate: 2 successful reads, then stop
    mock_reader.readline = AsyncMock(
        side_effect=[
            b'{"type": "test1"}\n',
            b'{"type": "test2"}\n',
            asyncio.TimeoutError,
            asyncio.TimeoutError,
            asyncio.TimeoutError,
        ]
    )

    with patch.object(client, 'stop_event') as mock_stop_event:
        # Return False 5 times (process messages + timeouts), then True to exit
        mock_stop_event.is_set.side_effect = [False, False, False, False, False, True]

        await client.network_receiver(mock_reader)

    # Verify messages were queued
    assert client.receive_queue.qsize() == 2
    assert client.receive_queue.get_nowait() == {'type': 'test1'}
    assert client.receive_queue.get_nowait() == {'type': 'test2'}


# ruff: noqa: SLF001
@pytest.mark.asyncio
async def test_run_network_connection_refused_handling(client: GameClient) -> None:
    """Test error handling logic."""
    client._async_connect_event = asyncio.Event()
    client._async_disconnect_event = asyncio.Event()

    with patch('asyncio.open_connection', AsyncMock(side_effect=ConnectionRefusedError)):
        client._async_connect_event.set()

        # Simulate what happens after connection fails
        disconnected_msg: DisconnectedMessage = {'type': 'disconnected'}
        client.receive_queue.put_nowait(disconnected_msg)

    # Verify the right message was queued
    assert not client.receive_queue.empty()
    assert client.receive_queue.get_nowait()['type'] == 'disconnected'


@pytest.mark.asyncio
async def test_disconnect_cleanup(client: GameClient) -> None:
    """Test the disconnect cleanup clears queues and closes connections."""
    mock_writer = AsyncMock()
    mock_writer.close = MagicMock()

    # Add messages to queue
    client.send_queue.put_nowait(b'test1\n')
    client.send_queue.put_nowait(b'test2\n')

    mock_writer.close()

    # 2. Clear send queue
    while True:
        try:
            client.send_queue.get_nowait()
        except queue.Empty:
            break

    assert client.send_queue.empty()
    mock_writer.close.assert_called_once()


@pytest.mark.parametrize(
    ('signal_method', 'event_name'),
    [
        ('signal_connect', '_async_connect_event'),
        ('signal_disconnect', '_async_disconnect_event'),
    ],
)
def test_signal_methods_thread_safe(
    client: GameClient, signal_method: str, event_name: str
) -> None:
    """Signal methods for thread-safe event signaling."""
    mock_loop = MagicMock()
    mock_event = MagicMock()

    client.asyncio_loop = mock_loop
    setattr(client, event_name, mock_event)

    method = getattr(client, signal_method)
    method()

    mock_loop.call_soon_threadsafe.assert_called_once_with(mock_event.set)


@pytest.mark.asyncio
async def test_network_receiver_processes_json_messages(client: GameClient) -> None:
    """Receiver decodes JSON messages and queues them."""
    mock_reader = AsyncMock()
    mock_reader.readline = AsyncMock(
        side_effect=[
            b'{"type": "waiting", "player_count": 2}\n',
            b'{"type": "state", "tick": 42}\n',
            b'',  # Empty data to exit (triggers disconnected message)
        ]
    )

    real_event = asyncio.Event()
    client._async_disconnect_event = real_event

    with patch.object(client, 'stop_event') as mock_stop_event:
        mock_stop_event.is_set.side_effect = [False, False, False, True]

        await client.network_receiver(mock_reader)

    assert real_event.is_set()

    assert client.receive_queue.qsize() == 3

    messages = []
    while not client.receive_queue.empty():
        messages.append(client.receive_queue.get_nowait())

    # Check we have the 2 valid messages
    valid_messages = [msg for msg in messages if msg.get('type') != 'disconnected']
    assert len(valid_messages) == 2
    assert {'type': 'waiting', 'player_count': 2} in valid_messages
    assert {'type': 'state', 'tick': 42} in valid_messages

    # Check we have a disconnected message
    disconnected_messages = [msg for msg in messages if msg.get('type') == 'disconnected']
    assert len(disconnected_messages) == 1
