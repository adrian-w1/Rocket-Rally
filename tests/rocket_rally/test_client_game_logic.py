# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""AI-written tests for client game logic and state machine."""

from __future__ import annotations

import queue
from unittest.mock import Mock, patch

import pytest

from rocket_rally.client import GameClient
from rocket_rally.client_game_logic import GameLogic


class TestClientStateMachine:
    """Test client-side state machine."""

    @pytest.fixture
    def mock_client(self) -> Mock:
        """Create a mock GameClient."""
        client = Mock(spec=GameClient)
        client.receive_queue = queue.Queue()
        client.send_queue = queue.Queue()
        client.stop_event = Mock()
        client.signal_connect = Mock()
        client.signal_disconnect = Mock()
        return client

    @pytest.fixture
    def game_logic(self, mock_client: Mock) -> GameLogic:
        """Create GameLogic instance with mock client."""
        # Mock pygame to avoid initialization issues
        with patch('rocket_rally.client_game_logic.pygame.init'):
            return GameLogic(client=mock_client)


class TestClientGameLogicIntegration:
    """Integration tests for client game logic."""

    @pytest.fixture
    def mock_client(self) -> Mock:
        """Create a mock GameClient."""
        client = Mock(spec=GameClient)
        client.receive_queue = queue.Queue()
        client.send_queue = queue.Queue()
        client.stop_event = Mock()
        client.signal_connect = Mock()
        client.signal_disconnect = Mock()
        return client

    @pytest.fixture
    def game_logic(self, mock_client: Mock) -> GameLogic:
        """Create GameLogic instance with mock client."""
        with patch('rocket_rally.client_game_logic.pygame.init'):
            return GameLogic(client=mock_client)
