"""Shop API: the REST source system of the lakehouse.

GET /orders returns orders whose latest change falls in (updated_since, updated_until],
paginated with a `next_url` that freezes `as_of`, so a multi-page extraction sees one
consistent snapshot even while new orders keep arriving.
"""

from __future__ import annotations

import asyncio
import logging
import os
import random
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, timedelta
from urllib.parse import urlencode

import psycopg
from fastapi import FastAPI, HTTPException, Query, Request

from . import generator, oltp

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("shop_api")

HISTORY_DAYS = int(os.environ.get("HISTORY_DAYS", "60"))
SIMULATION_INTERVAL_SECONDS = int(os.environ.get("SIMULATION_INTERVAL_SECONDS", "300"))
OLTP_DSN = os.environ.get("OLTP_DSN")  # unset: run without the OLTP database (tests)
MAX_PAGE_SIZE = 1000


def history_start(now: datetime) -> date:
    return (now - timedelta(days=HISTORY_DAYS)).date()


async def _simulate_forever() -> None:
    rng = random.Random()
    while True:
        await asyncio.sleep(SIMULATION_INTERVAL_SECONDS)
        try:
            with psycopg.connect(OLTP_DSN) as conn:
                log.info("simulation tick: %s", oltp.simulate_tick(conn, rng))
        except Exception:  # keep the simulator alive across transient DB errors
            log.exception("simulation tick failed")


@asynccontextmanager
async def lifespan(_: FastAPI):
    task = None
    if OLTP_DSN:
        with psycopg.connect(OLTP_DSN) as conn:
            oltp.seed(conn, HISTORY_DAYS)
        if SIMULATION_INTERVAL_SECONDS > 0:
            task = asyncio.create_task(_simulate_forever())
    yield
    if task:
        task.cancel()


app = FastAPI(title="Shop API", version="1.0.0", lifespan=lifespan)


def _parse_ts(value: str | None, name: str) -> datetime | None:
    if value is None:
        return None
    try:
        ts = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HTTPException(422, f"{name} must be an ISO-8601 timestamp") from exc
    return ts if ts.tzinfo else ts.replace(tzinfo=UTC)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/orders")
def list_orders(
    request: Request,
    updated_since: str | None = Query(None, description="exclusive lower bound (ISO-8601)"),
    updated_until: str | None = Query(None, description="inclusive upper bound (ISO-8601)"),
    as_of: str | None = Query(None, description="snapshot time; set by next_url"),
    page: int = Query(1, ge=1),
    page_size: int = Query(500, ge=1, le=MAX_PAGE_SIZE),
) -> dict:
    now = _parse_ts(as_of, "as_of") or datetime.now(UTC)
    start = history_start(now)
    since = _parse_ts(updated_since, "updated_since") or datetime(
        start.year, start.month, start.day, tzinfo=UTC
    ) - timedelta(microseconds=1)
    until = _parse_ts(updated_until, "updated_until") or now

    rows = generator.orders_updated_between(since, until, now, start)
    offset = (page - 1) * page_size
    data = rows[offset : offset + page_size]

    next_url = None
    if offset + page_size < len(rows):
        params = {
            "updated_since": since.isoformat(),
            "updated_until": until.isoformat(),
            "as_of": now.isoformat(),
            "page": page + 1,
            "page_size": page_size,
        }
        next_url = f"{request.url.scheme}://{request.url.netloc}/orders?{urlencode(params)}"

    return {"data": data, "page": page, "total": len(rows), "next_url": next_url}
