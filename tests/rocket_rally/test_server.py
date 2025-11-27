# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Server Executable Tests."""

from __future__ import annotations

from rocket_rally.server import run


def test_entrypoint() -> None:
    """Test entrypoint is a callable."""
    assert callable(run)
