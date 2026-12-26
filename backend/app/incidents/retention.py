"""Retention (#73): raw reports are deleted after 30 days, only the delays are kept.

Runs inside the service, at startup then every ``EVERY``: a scheduler to set up elsewhere is
a scheduler someone forgets. Safe with several instances, since purging twice does nothing.

What ``Store.purge`` removes is listed in docs/privacy.md; keep both in step.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta

from app.state import AppState
from app.store.models import Purged

logger = logging.getLogger("kinguard.retention")

EVERY = timedelta(hours=6)
RETRY = timedelta(minutes=5)


def purge(state: AppState, now: datetime | None = None) -> Purged:
    now = now or datetime.now(UTC)
    done = state.store.purge(now - timedelta(days=state.settings.retention_days), now)
    if done != Purged():
        logger.info(
            "retention: deleted %d reports, %d positions, %d responder alerts, %d pairing codes; "
            "blurred %d incidents",
            done.reports, done.positions, done.alerts, done.codes, done.blurred,
        )  # fmt: skip
    return done


async def run_forever(state: AppState) -> None:
    while True:
        try:
            await asyncio.to_thread(purge, state)
            wait = EVERY
        except Exception:  # the database is away: the service keeps taking reports
            logger.exception("retention failed, trying again in %s", RETRY)
            wait = RETRY
        await asyncio.sleep(wait.total_seconds())
