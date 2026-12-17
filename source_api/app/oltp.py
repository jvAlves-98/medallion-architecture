"""The shop's operational database (OLTP): stores, products and customers.

Seeded once from the deterministic generator, then kept "alive" by a simulator that edits
customers and prices and signs up new customers, so downstream layers see real changes
(and Silver has history to track).
"""

from __future__ import annotations

import logging
import random
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import psycopg

from . import generator

log = logging.getLogger(__name__)

DDL = """
CREATE TABLE IF NOT EXISTS stores (
    store_id    integer PRIMARY KEY,
    name        text NOT NULL,
    city        text NOT NULL,
    state       char(2) NOT NULL,
    opened_at   date NOT NULL,
    updated_at  timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS products (
    product_id  integer PRIMARY KEY,
    sku         text NOT NULL UNIQUE,
    name        text NOT NULL,
    category    text NOT NULL,
    unit_price  numeric(12, 2) NOT NULL,
    updated_at  timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS customers (
    customer_id integer PRIMARY KEY,
    name        text NOT NULL,
    email       text,
    city        text NOT NULL,
    state       char(2) NOT NULL,
    segment     text NOT NULL,
    created_at  timestamptz NOT NULL,
    updated_at  timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS customers_updated_at_idx ON customers (updated_at);
CREATE INDEX IF NOT EXISTS products_updated_at_idx ON products (updated_at);
"""


def seed(conn: psycopg.Connection, history_days: int) -> None:
    """Create the schema and load the initial catalog once (no-op when already seeded)."""
    with conn.cursor() as cur:
        cur.execute(DDL)
        cur.execute("SELECT count(*) FROM customers")
        if cur.fetchone()[0] > 0:
            log.info("oltp already seeded")
            return

        start = datetime.now(UTC) - timedelta(days=history_days)
        cur.executemany(
            "INSERT INTO stores (store_id, name, city, state, opened_at, updated_at) VALUES (%s, %s, %s, %s, %s, %s)",
            [(s.store_id, s.name, s.city, s.state, s.opened_at, start) for s in generator.stores()],
        )
        cur.executemany(
            "INSERT INTO products (product_id, sku, name, category, unit_price, updated_at) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            [(p.product_id, p.sku, p.name, p.category, p.unit_price, start) for p in generator.products()],
        )
        rng = random.Random(f"{generator.SEED}-signup")
        rows = []
        for cid in range(1, generator.N_CUSTOMERS + 1):
            created = start - timedelta(days=rng.randint(0, 3 * 365))
            c = generator.make_customer(cid, created)
            rows.append((c.customer_id, c.name, c.email, c.city, c.state, c.segment, c.created_at, start))
        cur.executemany(
            "INSERT INTO customers (customer_id, name, email, city, state, segment, created_at, updated_at) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            rows,
        )
    conn.commit()
    log.info(
        "oltp seeded: %d stores, %d products, %d customers",
        generator.N_STORES,
        generator.N_PRODUCTS,
        generator.N_CUSTOMERS,
    )


def simulate_tick(conn: psycopg.Connection, rng: random.Random) -> dict:
    """One round of business activity: profile edits, price changes and new sign-ups."""
    now = datetime.now(UTC)
    fake = generator.Faker("pt_BR")
    fake.seed_instance(rng.random())
    with conn.cursor() as cur:
        cur.execute("SELECT max(customer_id) FROM customers")
        max_id = cur.fetchone()[0]

        moved = rng.sample(range(1, max_id + 1), k=min(5, max_id))
        for cid in moved:
            cur.execute(
                "UPDATE customers SET city = %s, state = %s, updated_at = %s WHERE customer_id = %s",
                (fake.city(), fake.estado_sigla(), now, cid),
            )
        upgraded = rng.sample(range(1, max_id + 1), k=min(2, max_id))
        for cid in upgraded:
            cur.execute(
                "UPDATE customers SET segment = %s, updated_at = %s WHERE customer_id = %s",
                (rng.choice(generator.SEGMENTS), now, cid),
            )

        repriced = []
        if rng.random() < 0.3:
            pid = rng.randint(1, generator.N_PRODUCTS)
            factor = Decimal(str(round(rng.uniform(0.85, 1.15), 2)))
            cur.execute(
                "UPDATE products SET unit_price = round(unit_price * %s, 2), updated_at = %s WHERE product_id = %s",
                (factor, now, pid),
            )
            repriced.append(pid)

        new_ids = list(range(max_id + 1, max_id + 1 + rng.randint(0, 3)))
        for cid in new_ids:
            c = generator.make_customer(cid, now)
            cur.execute(
                "INSERT INTO customers (customer_id, name, email, city, state, segment, created_at, updated_at) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                (c.customer_id, c.name, c.email, c.city, c.state, c.segment, now, now),
            )
    conn.commit()
    return {"moved": moved, "upgraded": upgraded, "repriced": repriced, "signed_up": new_ids}
