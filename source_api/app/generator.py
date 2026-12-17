"""Deterministic synthetic data for a fictional retail chain.

Everything is derived from a seed, so the same day always yields the same orders on every
machine. "Now" only decides how far each order has progressed through its lifecycle, which is
what makes the API behave like a live system for incremental extraction.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from functools import lru_cache

from faker import Faker

SEED = 42
N_STORES = 12
N_PRODUCTS = 150
N_CUSTOMERS = 1500

CATEGORIES = {
    "Electronics": (80, 2500),
    "Home": (15, 600),
    "Books": (8, 90),
    "Sports": (20, 900),
    "Beauty": (5, 150),
    "Toys": (10, 300),
}
SEGMENTS = ("consumer", "small_business", "corporate")
CHANNELS = ("web", "app", "store")
PAYMENT_METHODS = ("credit_card", "debit_card", "pix", "boleto")


def _faker(key: str) -> Faker:
    fake = Faker("pt_BR")
    fake.seed_instance(f"{SEED}-{key}")
    return fake


@dataclass(frozen=True)
class Store:
    store_id: int
    name: str
    city: str
    state: str
    opened_at: date


@dataclass(frozen=True)
class Product:
    product_id: int
    sku: str
    name: str
    category: str
    unit_price: Decimal


@dataclass(frozen=True)
class Customer:
    customer_id: int
    name: str
    email: str
    city: str
    state: str
    segment: str
    created_at: datetime


@lru_cache(maxsize=1)
def stores() -> tuple[Store, ...]:
    fake = _faker("stores")
    out = []
    for i in range(1, N_STORES + 1):
        city = fake.city()
        out.append(
            Store(
                store_id=i,
                name=f"Store {city}",
                city=city,
                state=fake.estado_sigla(),
                opened_at=fake.date_between(date(2015, 1, 1), date(2024, 12, 31)),
            )
        )
    return tuple(out)


@lru_cache(maxsize=1)
def products() -> tuple[Product, ...]:
    fake = _faker("products")
    rng = random.Random(f"{SEED}-products")
    out = []
    for i in range(1, N_PRODUCTS + 1):
        category = rng.choice(list(CATEGORIES))
        low, high = CATEGORIES[category]
        price = Decimal(str(round(rng.uniform(low, high), 2)))
        out.append(
            Product(
                product_id=i,
                sku=f"SKU-{i:05d}",
                name=f"{fake.word().title()} {category[:-1] if category.endswith('s') else category}",
                category=category,
                unit_price=price,
            )
        )
    return tuple(out)


def make_customer(customer_id: int, created_at: datetime) -> Customer:
    fake = _faker(f"customer-{customer_id}")
    rng = random.Random(f"{SEED}-customer-{customer_id}")
    name = fake.name()
    email = fake.email()
    # Real sources are messy: Silver has to normalise these.
    if rng.random() < 0.05:
        email = f"  {email.upper()} "
    if rng.random() < 0.02:
        email = ""
    return Customer(
        customer_id=customer_id,
        name=name,
        email=email,
        city=fake.city(),
        state=fake.estado_sigla(),
        segment=rng.choices(SEGMENTS, weights=(80, 15, 5))[0],
        created_at=created_at,
    )


# ---------------------------------------------------------------------------- orders

# (status, min hours after previous step, max hours after previous step)
LIFECYCLE = (("placed", 0, 0), ("paid", 0.05, 2), ("shipped", 12, 48), ("delivered", 24, 120))
CANCEL_RATE = 0.06


def _orders_per_day(day: date) -> int:
    rng = random.Random(f"{SEED}-volume-{day.isoformat()}")
    weekend_boost = 1.3 if day.weekday() >= 5 else 1.0
    return int(rng.randint(120, 220) * weekend_boost)


@lru_cache(maxsize=512)
def orders_for_day(day: date) -> tuple[dict, ...]:
    """All orders placed on `day`, with their full (future included) status history."""
    rng = random.Random(f"{SEED}-orders-{day.isoformat()}")
    catalog = products()
    day_start = datetime(day.year, day.month, day.day, tzinfo=UTC)
    out = []
    for seq in range(1, _orders_per_day(day) + 1):
        placed_at = day_start + timedelta(seconds=rng.randint(0, 86_399))
        history = []
        ts = placed_at
        cancelled_after = rng.randint(1, 2) if rng.random() < CANCEL_RATE else None
        for step, (status, lo, hi) in enumerate(LIFECYCLE):
            ts = ts + timedelta(hours=rng.uniform(lo, hi))
            if cancelled_after is not None and step == cancelled_after:
                history.append(("cancelled", ts))
                break
            history.append((status, ts))

        items = []
        for line, product in enumerate(rng.sample(catalog, k=rng.choices((1, 2, 3, 4, 5), (45, 25, 15, 10, 5))[0])):
            quantity = rng.choices((1, 2, 3), (75, 20, 5))[0]
            discount = Decimal(str(rng.choice((0, 0, 0, 0.05, 0.10))))
            items.append(
                {
                    "line_number": line + 1,
                    "product_id": product.product_id,
                    "quantity": quantity,
                    "unit_price": str(product.unit_price),
                    "discount_rate": str(discount),
                }
            )
        out.append(
            {
                "order_id": f"ORD-{day:%Y%m%d}-{seq:05d}",
                "customer_id": rng.randint(1, N_CUSTOMERS),
                "store_id": rng.randint(1, N_STORES),
                "channel": rng.choices(CHANNELS, (55, 30, 15))[0],
                "payment_method": rng.choice(PAYMENT_METHODS),
                "placed_at": placed_at,
                "history": tuple(history),
                "items": items,
            }
        )
    return tuple(out)


def order_as_of(order: dict, now: datetime) -> dict | None:
    """The order as the source system would show it at `now` (None if not placed yet)."""
    reached = [(status, ts) for status, ts in order["history"] if ts <= now]
    if not reached:
        return None
    status, updated_at = reached[-1]
    return {
        "order_id": order["order_id"],
        "customer_id": order["customer_id"],
        "store_id": order["store_id"],
        "channel": order["channel"],
        "payment_method": order["payment_method"],
        "status": status,
        "placed_at": order["placed_at"].isoformat(),
        "updated_at": updated_at.isoformat(),
        "status_history": [{"status": s, "at": t.isoformat()} for s, t in reached],
        "items": order["items"],
    }


# Orders keep changing for at most this long after they are placed.
MAX_LIFECYCLE = timedelta(hours=sum(hi for _, _, hi in LIFECYCLE))


def orders_updated_between(since: datetime, until: datetime, now: datetime, history_start: date) -> list[dict]:
    """Orders whose latest change (as of `now`) falls in (since, until], oldest change first."""
    until = min(until, now)
    first_day = max(history_start, (since - MAX_LIFECYCLE).date())
    out = []
    day = first_day
    while day <= until.date():
        for order in orders_for_day(day):
            current = order_as_of(order, now)
            if current is None:
                continue
            updated = datetime.fromisoformat(current["updated_at"])
            if since < updated <= until:
                out.append(current)
        day += timedelta(days=1)
    out.sort(key=lambda o: (o["updated_at"], o["order_id"]))
    return out
