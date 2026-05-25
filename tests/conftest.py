"""Shared pytest fixtures for the bot's test suite.

The project uses ``asyncio_mode = "auto"`` (see pyproject), so async
test functions are picked up without an explicit ``@pytest.mark.asyncio``.
Most tests work directly with domain entities and pure formatter
functions, so this file stays small on purpose — heavy fixtures live
next to the suites that need them.
"""
