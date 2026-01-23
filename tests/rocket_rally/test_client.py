# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Client networking tests.

Tests the GameClient class networking layer: queue management, connection
signaling, and message serialization. Game logic is tested separately.
"""

from __future__ import annotations

import json
import queue
import threading
from unittest.mock import patch

import pytest

from rocket_rally.client import GameClient, run
from rocket_rally.message_format import InputMessage, JoinMessage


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
