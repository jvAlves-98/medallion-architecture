"""Failure alerting shared by every DAG.

Always logs a structured alert. When the Airflow Variable `alert_webhook_url` is set (Slack,
Teams, Discord or any JSON webhook), the alert is also posted there.
"""

from __future__ import annotations

import json
import logging

log = logging.getLogger(__name__)

WEBHOOK_VARIABLE = "alert_webhook_url"


def build_alert(context: dict) -> dict:
    ti = context.get("task_instance") or context.get("ti")
    dag_run = context.get("dag_run")
    exception = context.get("exception")
    return {
        "dag_id": getattr(ti, "dag_id", None),
        "task_id": getattr(ti, "task_id", None),
        "run_id": getattr(dag_run, "run_id", None),
        "try_number": getattr(ti, "try_number", None),
        "error": f"{type(exception).__name__}: {exception}" if exception else None,
    }


def notify_failure(context: dict) -> None:
    alert = build_alert(context)
    log.error("PIPELINE FAILURE %s", json.dumps(alert))

    from airflow.sdk import Variable

    url = Variable.get(WEBHOOK_VARIABLE, default=None)
    if not url:
        return
    import requests

    text = f":red_circle: {alert['dag_id']}.{alert['task_id']} failed ({alert['run_id']}): {alert['error']}"
    try:
        requests.post(url, json={"text": text, **alert}, timeout=10).raise_for_status()
    except Exception:  # an alert must never mask the original failure
        log.exception("could not deliver failure alert")
