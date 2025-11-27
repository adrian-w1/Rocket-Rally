# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Client Executable Tests."""

from __future__ import annotations

from rocket_rally.client import run


def test_entrypoint() -> None:
    """Test entrypoint is a callable."""
    assert callable(run)
