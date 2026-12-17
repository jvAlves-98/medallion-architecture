"""Provision Metabase through its HTTP API: admin user, Gold warehouse and the sales dashboard.

Runs once from the `metabase-init` container (standard library only). Safe to re-run: the admin
user, the database and the dashboard are created only when missing. Every question is native SQL
against the `gold` schema, read through a role that can only SELECT from it.

`--check` runs every card of the dashboard and fails if any errors or returns no rows: a smoke
test that the dashboard still works against the current Gold schema.
"""

from __future__ import annotations

import json
import os
import sys
import textwrap
import time
import urllib.error
import urllib.request

MB_URL = os.environ["MB_URL"].rstrip("/")
ADMIN_EMAIL = os.environ["MB_ADMIN_EMAIL"]
ADMIN_PASSWORD = os.environ["MB_ADMIN_PASSWORD"]
DATABASE_NAME = "Warehouse (Gold)"
DASHBOARD_NAME = "Sales overview"

BRL = {"number_style": "currency", "currency": "BRL", "currency_style": "symbol", "decimals": 0}
BRL_CENTS = {**BRL, "decimals": 2}
# Charts: no raw column names as axis titles, and every category shown (no "Other" bucket).
CHART_DEFAULTS = {
    "graph.x_axis.labels_enabled": False,
    "graph.y_axis.labels_enabled": False,
    "graph.max_categories_enabled": False,
}


def col(name: str) -> str:
    """Key Metabase uses for per-column visualization settings."""
    return json.dumps(["name", name])


# name, display, sql, visualization settings, (col, row, size_x, size_y) on a 24-column grid
CARDS = [
    (
        "Net revenue",
        "scalar",
        "select sum(net_revenue) as net_revenue from gold.agg_daily_store_sales",
        {"column_settings": {col("net_revenue"): BRL}},
        (0, 0, 6, 3),
    ),
    (
        "Orders",
        "scalar",
        "select sum(orders) as orders from gold.agg_daily_store_sales",
        {},
        (6, 0, 6, 3),
    ),
    (
        "Average ticket",
        "scalar",
        "select round(avg(net_amount), 2) as avg_ticket from gold.fct_orders where not is_cancelled",
        {"column_settings": {col("avg_ticket"): BRL_CENTS}},
        (12, 0, 6, 3),
    ),
    (
        "Cancellation rate",
        "scalar",
        "select round(avg(is_cancelled::int), 4) as cancellation_rate from gold.fct_orders",
        {"column_settings": {col("cancellation_rate"): {"number_style": "percent", "decimals": 1}}},
        (18, 0, 6, 3),
    ),
    (
        "Daily net revenue",
        "line",
        """
        select d.date_day, sum(a.net_revenue) as net_revenue
        from gold.agg_daily_store_sales a
        join gold.dim_date d using (date_key)
        group by d.date_day
        order by d.date_day
        """,
        {
            "graph.dimensions": ["date_day"],
            "graph.metrics": ["net_revenue"],
            "column_settings": {col("net_revenue"): BRL},
        },
        (0, 3, 24, 6),
    ),
    (
        "Net revenue by category",
        "bar",
        """
        select p.category, sum(s.net_amount) as net_revenue
        from gold.fct_sales s
        join gold.dim_product p using (product_sk)
        where not s.is_cancelled
        group by p.category
        order by net_revenue desc
        """,
        {
            "graph.dimensions": ["category"],
            "graph.metrics": ["net_revenue"],
            "column_settings": {col("net_revenue"): BRL},
        },
        (0, 9, 12, 6),
    ),
    (
        "Net revenue by channel",
        "pie",
        """
        select channel, sum(net_amount) as net_revenue
        from gold.fct_orders
        where not is_cancelled
        group by channel
        """,
        {"pie.dimension": "channel", "pie.metric": "net_revenue"},
        (12, 9, 12, 6),
    ),
    (
        "Top 10 stores by net revenue",
        "row",
        """
        select st.store_name, sum(a.net_revenue) as net_revenue
        from gold.agg_daily_store_sales a
        join gold.dim_store st using (store_sk)
        group by st.store_name
        order by net_revenue desc
        limit 10
        """,
        {
            "graph.dimensions": ["store_name"],
            "graph.metrics": ["net_revenue"],
            "column_settings": {col("net_revenue"): BRL},
        },
        (0, 15, 12, 7),
    ),
    (
        "Net revenue by customer segment (as of the sale)",
        "bar",
        """
        -- point-in-time: the segment the customer had when the order was placed
        select c.segment, sum(s.net_amount) as net_revenue
        from gold.fct_sales s
        join gold.dim_customer c using (customer_sk)
        where not s.is_cancelled
        group by c.segment
        order by net_revenue desc
        """,
        {
            "graph.dimensions": ["segment"],
            "graph.metrics": ["net_revenue"],
            "column_settings": {col("net_revenue"): BRL},
        },
        (12, 15, 12, 7),
    ),
    (
        "Average hours to deliver by store",
        "bar",
        """
        select st.store_name, round(avg(o.hours_to_deliver), 1) as avg_hours_to_deliver
        from gold.fct_orders o
        join gold.dim_store st using (store_sk)
        where o.is_delivered
        group by st.store_name
        order by avg_hours_to_deliver
        """,
        {"graph.dimensions": ["store_name"], "graph.metrics": ["avg_hours_to_deliver"]},
        (0, 22, 24, 7),
    ),
]


class Metabase:
    def __init__(self, url: str):
        self.url = url
        self.session: str | None = None

    def call(self, method: str, path: str, body: dict | None = None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(f"{self.url}{path}", data=data, method=method)
        req.add_header("Content-Type", "application/json")
        if self.session:
            req.add_header("X-Metabase-Session", self.session)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as exc:
            # never echo the request body: it may carry credentials
            raise SystemExit(f"{method} {path} failed: HTTP {exc.code} {exc.read()[:300]!r}") from None
        return json.loads(raw) if raw else None


def wait_until_healthy(mb: Metabase, attempts: int = 60) -> None:
    for _ in range(attempts):
        try:
            if mb.call("GET", "/api/health").get("status") == "ok":
                return
        except (SystemExit, urllib.error.URLError, ConnectionError):
            pass
        time.sleep(5)
    raise SystemExit("Metabase did not become healthy")


def log_in(mb: Metabase) -> None:
    props = mb.call("GET", "/api/session/properties")
    if not props.get("has-user-setup"):
        print("first start: creating the admin user")
        result = mb.call(
            "POST",
            "/api/setup",
            {
                "token": props["setup-token"],
                "user": {
                    "email": ADMIN_EMAIL,
                    "password": ADMIN_PASSWORD,
                    "first_name": "Lakehouse",
                    "last_name": "Admin",
                    "site_name": "Medallion Lakehouse",
                },
                "prefs": {"site_name": "Medallion Lakehouse", "site_locale": "en", "allow_tracking": False},
            },
        )
    else:
        result = mb.call("POST", "/api/session", {"username": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    mb.session = result["id"]


def ensure_database(mb: Metabase) -> int:
    listing = mb.call("GET", "/api/database")
    databases = listing["data"] if isinstance(listing, dict) else listing
    for db in databases:
        if db["name"] == DATABASE_NAME:
            print(f"database exists: {DATABASE_NAME} (id {db['id']})")
            return db["id"]
    db = mb.call(
        "POST",
        "/api/database",
        {
            "engine": "postgres",
            "name": DATABASE_NAME,
            "details": {
                "host": os.environ["WAREHOUSE_HOST"],
                "port": int(os.environ["WAREHOUSE_PORT"]),
                "dbname": os.environ["WAREHOUSE_DB"],
                "user": os.environ["WAREHOUSE_USER"],
                "password": os.environ["WAREHOUSE_PASSWORD"],
                "schema-filters-type": "inclusion",
                "schema-filters-patterns": "gold",
                "ssl": False,
            },
        },
    )
    mb.call("POST", f"/api/database/{db['id']}/sync_schema")
    print(f"database created: {DATABASE_NAME} (id {db['id']})")
    return db["id"]


def find_dashboard(mb: Metabase) -> int | None:
    found = mb.call("GET", f"/api/search?models=dashboard&q={urllib.request.quote(DASHBOARD_NAME)}")
    for item in found.get("data", []):
        if item["name"] == DASHBOARD_NAME and not item.get("archived"):
            return item["id"]
    return None


def create_dashboard(mb: Metabase, database_id: int) -> int:
    dashboard = mb.call(
        "POST",
        "/api/dashboard",
        {"name": DASHBOARD_NAME, "description": "Gold layer: sales, customers and fulfilment."},
    )
    dashcards = []
    for i, (name, display, sql, settings, (col_, row, size_x, size_y)) in enumerate(CARDS, start=1):
        card = mb.call(
            "POST",
            "/api/card",
            {
                "name": name,
                "display": display,
                "dataset_query": {
                    "type": "native",
                    "database": database_id,
                    "native": {"query": textwrap.dedent(sql).strip()},
                },
                "visualization_settings": {**CHART_DEFAULTS, **settings}
                if display in ("line", "bar", "row")
                else settings,
            },
        )
        dashcards.append({"id": -i, "card_id": card["id"], "col": col_, "row": row, "size_x": size_x, "size_y": size_y})
    mb.call("PUT", f"/api/dashboard/{dashboard['id']}", {"dashcards": dashcards})
    return dashboard["id"]


def check_dashboard(mb: Metabase, dashboard_id: int) -> int:
    failures = 0
    for dashcard in mb.call("GET", f"/api/dashboard/{dashboard_id}")["dashcards"]:
        card = dashcard["card"]
        result = mb.call("POST", f"/api/card/{card['id']}/query", {})
        rows = len(result.get("data", {}).get("rows", []))
        ok = result.get("status") == "completed" and rows > 0
        failures += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {card['name']}: {rows} rows {result.get('error') or ''}")
    return 1 if failures else 0


def main() -> int:
    mb = Metabase(MB_URL)
    wait_until_healthy(mb)
    log_in(mb)
    if "--check" in sys.argv[1:]:
        dashboard_id = find_dashboard(mb)
        if not dashboard_id:
            raise SystemExit(f"dashboard not found: {DASHBOARD_NAME}")
        return check_dashboard(mb, dashboard_id)
    database_id = ensure_database(mb)
    dashboard_id = find_dashboard(mb)
    if dashboard_id:
        print(f"dashboard exists: {DASHBOARD_NAME} (id {dashboard_id}), left untouched")
    else:
        dashboard_id = create_dashboard(mb, database_id)
        print(f"dashboard created: {DASHBOARD_NAME} (id {dashboard_id}) with {len(CARDS)} cards")
    print(f"dashboard path: /dashboard/{dashboard_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
