from types import SimpleNamespace

import pytest

from common.alerts import build_alert
from common.bronze import LAYOUT, bronze_url
from common.env import validate_environment
from shop.sources import Window


@pytest.mark.parametrize("env", ["local", "dev", "prod"])
def test_valid_environments(env):
    assert validate_environment(env) == env


@pytest.mark.parametrize("env", [None, "", "production", "LOCAL"])
def test_environment_has_no_silent_default(env):
    with pytest.raises(ValueError, match="lakehouse_env"):
        validate_environment(env)


def test_bronze_is_partitioned_by_load_date_per_environment():
    assert bronze_url("dev") == "s3://bronze/dev"
    assert LAYOUT.startswith("{table_name}/load_date=")


def test_window_requires_both_bounds():
    assert Window().validate().is_backfill is False
    assert Window("2026-01-01T00:00:00Z", "2026-01-02T00:00:00Z").validate().is_backfill
    with pytest.raises(ValueError, match="both"):
        Window(since="2026-01-01T00:00:00Z").validate()
    with pytest.raises(ValueError, match="both"):
        Window(until="2026-01-02T00:00:00Z").validate()


def test_window_rejects_empty_range():
    with pytest.raises(ValueError, match="empty"):
        Window("2026-01-02T00:00:00Z", "2026-01-01T00:00:00Z").validate()


def test_build_alert_summarises_the_failure():
    context = {
        "task_instance": SimpleNamespace(dag_id="d", task_id="t", try_number=2),
        "dag_run": SimpleNamespace(run_id="r"),
        "exception": RuntimeError("boom"),
    }
    assert build_alert(context) == {
        "dag_id": "d",
        "task_id": "t",
        "run_id": "r",
        "try_number": 2,
        "error": "RuntimeError: boom",
    }


def test_dbt_command_uses_project_and_isolated_scratch_dirs(monkeypatch):
    from common.dbt import PROJECT_DIR, build_command

    monkeypatch.setenv("DBT_BIN", "/venv/bin/dbt")
    cmd = build_command(["build", "--select", "path:models/silver"], "/tmp/dbt-x")
    assert cmd[:4] == ["/venv/bin/dbt", "build", "--select", "path:models/silver"]
    assert cmd[cmd.index("--project-dir") + 1] == PROJECT_DIR
    assert cmd[cmd.index("--profiles-dir") + 1] == PROJECT_DIR
    assert cmd[cmd.index("--target-path") + 1] == "/tmp/dbt-x/target"
    assert cmd[cmd.index("--log-path") + 1] == "/tmp/dbt-x/logs"
    assert "--no-use-colors" in cmd
