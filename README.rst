.. image:: ../../../badges/main/pipeline.svg
   :target: ../../../-/commits/main
   :alt: pipeline status

.. image:: ../../../badges/main/coverage.svg
   :target: ../../../-/commits/main
   :alt: coverage report


======
rocket_rally
======

An IO-style game.


Getting started
===============

Setup
-----

Clone the repository and setup your local checkout:

.. code-block:: bash

   uv sync

Entrypoints
-----------

The configuration in ``pyproject.toml`` defines two entrypoints, one for server and client each. They execute the run functions in the top-level server and client modules. Launch via:

.. code-block:: bash

   uv run rocket_rally-server
   uv run rocket_rally-client


Starting the game & controls
----------------------------

Use the entrypoint above to start the server and four clients, one for each player.

The server supports configurable tick rates ( 10, 20, 30, and 60 ticks per second). 
You can specify the tick rate either with the short or long option:

.. code-block:: bash

   uv run rocket_rally-server -t 10
   uv run rocket_rally-server --tick-rate 30

If no tick rate is provided, the default is 60.

Controls: 
Forward = W-key
Reverse = S-Key
Turn left = A-Key
Turn right = D-Key
Boost = Space

Run tests
---------

The project uses pytest as its test runner, run the testsuite by simply invoking ``uv run pytest``.

Build documentation
-------------------

Documentation is written with sphinx, to build the documentation from its source run sphinx-build:

.. code-block:: bash

   uv run sphinx-build -a docs public

The entrypoint to the local documentation build should be available under ``public/index.html``.
