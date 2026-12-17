from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def client():
    # OLTP_DSN is unset in tests: the API runs without the database and simulator.
    with TestClient(app) as c:
        yield c


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_pagination_freezes_the_snapshot(client):
    first = client.get("/orders", params={"page_size": 50}).json()
    assert len(first["data"]) == 50
    assert first["total"] > 50

    query = parse_qs(urlparse(first["next_url"]).query)
    assert query["page"] == ["2"]
    assert "as_of" in query, "next_url must pin the snapshot time"

    second = client.get(first["next_url"]).json()
    assert second["total"] == first["total"]
    ids_first = {o["order_id"] for o in first["data"]}
    assert ids_first.isdisjoint(o["order_id"] for o in second["data"])


def test_last_page_has_no_next_url(client):
    body = client.get(
        "/orders",
        params={"updated_since": "2000-01-01T00:00:00Z", "updated_until": "2000-01-02T00:00:00Z"},
    ).json()
    assert body["data"] == [] and body["next_url"] is None


def test_invalid_timestamp_is_rejected(client):
    assert client.get("/orders", params={"updated_since": "yesterday"}).status_code == 422
