# Copyright 2025 Projektpraktikum Python.
# SPDX-License-Identifier: Apache-2.0
"""Main game."""

from .app import App

def main() -> None:
    '''Main function to start app.'''
    app = App()
    app.run()

if __name__ == "__main__":
    main()
