"""Live-stack end-to-end suite for the ghost portal.

These tests talk to a running dev stack over HTTP and seed the rows they
need through a direct database connection. They are excluded from the
default ``pytest`` run (see ``testpaths``) and must be started
explicitly::

    cd backend && uv run pytest e2e -q
"""
