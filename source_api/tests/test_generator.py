from datetime import UTC, date, datetime, timedelta

from app import generator

DAY = date(2026, 3, 10)
UTC = UTC


def test_orders_are_deterministic():
    generator.orders_for_day.cache_clear()
    first = generator.orders_for_day(DAY)
    generator.orders_for_day.cache_clear()
    assert generator.orders_for_day(DAY) == first


def test_orders_have_unique_ids_and_valid_references():
    orders = generator.orders_for_day(DAY)
    assert len({o["order_id"] for o in orders}) == len(orders)
    for o in orders:
        assert 1 <= o["customer_id"] <= generator.N_CUSTOMERS
        assert 1 <= o["store_id"] <= generator.N_STORES
        assert o["items"], "every order has at least one item"


def test_status_history_moves_forward_in_time():
    for o in generator.orders_for_day(DAY):
        times = [ts for _, ts in o["history"]]
        assert times == sorted(times)
        assert o["history"][0][0] == "placed"
        assert o["history"][-1][0] in {"delivered", "cancelled"}


def test_order_is_invisible_before_it_is_placed():
    order = generator.orders_for_day(DAY)[0]
    assert generator.order_as_of(order, order["placed_at"] - timedelta(seconds=1)) is None
    assert generator.order_as_of(order, order["placed_at"])["status"] == "placed"


def test_order_as_of_end_of_lifecycle_shows_final_status():
    order = generator.orders_for_day(DAY)[0]
    final_status, final_ts = order["history"][-1]
    current = generator.order_as_of(order, final_ts + timedelta(days=30))
    assert current["status"] == final_status
    assert current["updated_at"] == final_ts.isoformat()


def test_orders_updated_between_respects_bounds_and_order():
    now = datetime(2026, 3, 20, tzinfo=UTC)
    since = datetime(2026, 3, 12, tzinfo=UTC)
    until = datetime(2026, 3, 13, tzinfo=UTC)
    rows = generator.orders_updated_between(since, until, now, date(2026, 3, 1))
    assert rows
    for row in rows:
        assert since < datetime.fromisoformat(row["updated_at"]) <= until
    keys = [(r["updated_at"], r["order_id"]) for r in rows]
    assert keys == sorted(keys)


def test_consecutive_windows_do_not_overlap_or_leave_gaps():
    now = datetime(2026, 3, 20, tzinfo=UTC)
    start = date(2026, 3, 1)
    a, b, c = (datetime(2026, 3, d, tzinfo=UTC) for d in (10, 11, 12))
    whole = generator.orders_updated_between(a, c, now, start)
    parts = generator.orders_updated_between(a, b, now, start) + generator.orders_updated_between(b, c, now, start)
    assert [r["order_id"] for r in parts] == [r["order_id"] for r in whole]
