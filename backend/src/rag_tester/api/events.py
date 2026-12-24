"""Streams a run's events to the page as they are stored."""

import json
from collections.abc import AsyncIterator

import anyio
from anyio.to_thread import run_sync

from rag_tester.store.repo import ACTIVE, Repo

POLL_S = 0.4
QUIET_S = 15.0


async def stream_events(repo: Repo, run_id: int, after: int) -> AsyncIterator[str]:
    """Yield server-sent events until the run has ended and everything was sent."""
    quiet = 0.0
    while True:
        # Read the state first: events stored before the end are then never missed.
        run = await run_sync(repo.get_run, run_id)
        events = await run_sync(repo.events_after, run_id, after)
        for event in events:
            after = event.id
            yield f"id: {event.id}\nevent: {event.kind}\ndata: {json.dumps(event.payload)}\n\n"
        if events:
            quiet = 0.0
            continue
        if run.state not in ACTIVE:
            yield "event: end\ndata: {}\n\n"
            return
        await anyio.sleep(POLL_S)
        quiet += POLL_S
        if quiet >= QUIET_S:
            quiet = 0.0
            yield ": still here\n\n"
