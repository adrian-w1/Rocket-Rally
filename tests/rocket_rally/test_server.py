# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Server Executable Tests."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio

from rocket_rally.server import Server, run


@pytest_asyncio.fixture
async def server() -> AsyncGenerator[Server, None]:
    """Create a Server instance for testing."""
    s = Server()
    yield s
    # Cleanup
    s.stop_event.set()
    # Cancel any running tasks
    tasks = [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)


def test_entrypoint() -> None:
    """Test entrypoint is a callable."""
    assert callable(run)


class TestServerInitialization:
    """Test Server class initialization."""

    def test_server_init(self, server: Server) -> None:
        """Test that Server initializes with correct attributes."""
        assert isinstance(server.clients, dict)
        assert isinstance(server.client_id_to_writer, dict)
        assert isinstance(server.receive_queue, asyncio.Queue)
        assert isinstance(server.send_queue, asyncio.Queue)
        assert isinstance(server.stop_event, asyncio.Event)
        assert hasattr(server, 'game_logic')
        assert not server.stop_event.is_set()
        assert len(server.clients) == 0
        assert len(server.client_id_to_writer) == 0
