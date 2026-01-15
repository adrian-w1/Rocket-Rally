# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Pytest tests for logic.py."""

import os
from collections.abc import Generator

import pygame
import pytest

from rocket_rally.gui import PlayingGame


@pytest.fixture(scope='session', autouse=True)
def headless_setup() -> Generator[None, None, None]:
    """Initializes a headless Pygame environment for the entire test session.

    Sets the SDL video driver to 'dummy' to avoid requiring a physical display
    and initializes the Pygame modules. This fixture runs once per session.
    """
    os.environ['SDL_VIDEODRIVER'] = 'dummy'
    pygame.init()
    pygame.display.set_mode((800, 600))
    yield
    pygame.quit()


@pytest.fixture
def game_instance() -> PlayingGame:
    """Provides a fresh instance of the PlayingGame for each test.

    This fixture relies on the headless_setup to be active. It creates a new
    game object to ensure test isolation.
    """
    return PlayingGame()
