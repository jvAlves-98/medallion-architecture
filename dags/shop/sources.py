"""dlt sources for the shop's two systems.

Both extract incrementally on `updated_at`. In normal runs dlt keeps the cursor in its state
(stored next to the data in Bronze). When a window is given, it is a backfill: the window is
extracted as is and the stored cursor is left untouched.
"""

from __future__ import annotations

from dataclasses import dataclass

# First load: everything the source still has.
INITIAL_CURSOR = "2000-01-01T00:00:00+00:00"
SHOP_DB_TABLES = ("stores", "products", "customers")


@dataclass(frozen=True)
class Window:
    """Optional backfill window, ISO-8601 bounds: [since, until). Both or neither."""

    since: str | None = None
    until: str | None = None

    @property
    def is_backfill(self) -> bool:
        return self.since is not None

    def validate(self) -> Window:
        # With only a start, dlt would ignore it whenever a stored cursor exists: refuse it.
        if bool(self.since) != bool(self.until):
            raise ValueError("a backfill window needs both 'since' and 'until'")
        if self.since and self.until and self.since >= self.until:
            raise ValueError(f"empty backfill window: since={self.since} until={self.until}")
        return self


def shop_api_source(base_url: str, window: Window = Window()):
    from dlt.sources.rest_api import rest_api_source

    incremental = {
        "start_param": "updated_since",
        "end_param": "updated_until",
        "cursor_path": "updated_at",
        "initial_value": window.since or INITIAL_CURSOR,
    }
    if window.until:
        incremental["end_value"] = window.until

    return rest_api_source(
        {
            "client": {
                "base_url": base_url,
                "paginator": {"type": "json_link", "next_url_path": "next_url"},
            },
            "resource_defaults": {"write_disposition": "append"},
            "resources": [
                {
                    "name": "orders",
                    "primary_key": "order_id",
                    "endpoint": {
                        "path": "orders",
                        "data_selector": "data",
                        "params": {"page_size": 1000},
                        "incremental": incremental,
                    },
                }
            ],
        },
        name="shop_api",
    )


def shop_db_source(connection_url: str, window: Window = Window()):
    import dlt
    from dlt.sources.sql_database import sql_database

    source = sql_database(connection_url, table_names=list(SHOP_DB_TABLES))
    for table in SHOP_DB_TABLES:
        source.resources[table].apply_hints(
            incremental=dlt.sources.incremental(
                "updated_at",
                initial_value=_as_datetime(window.since or INITIAL_CURSOR),
                end_value=_as_datetime(window.until) if window.until else None,
            )
        )
    return source


def _as_datetime(value: str):
    import pendulum

    return pendulum.parse(value)
