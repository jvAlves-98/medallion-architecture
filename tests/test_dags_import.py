"""Every DAG must import cleanly and follow the platform conventions."""

import pytest
from airflow.dag_processing.dagbag import DagBag

from conftest import DAGS_DIR

LAYERS = {"bronze", "silver", "gold"}


@pytest.fixture(scope="session")
def dagbag():
    return DagBag(dag_folder=str(DAGS_DIR))


def test_no_import_errors(dagbag):
    assert dagbag.import_errors == {}


def test_expected_dags_exist(dagbag):
    assert {"bronze_shop_api", "bronze_shop_db", "silver_shop", "gold_shop"} <= set(dagbag.dag_ids)


def test_dags_are_born_paused(dagbag):
    for dag_id, dag in dagbag.dags.items():
        assert dag.is_paused_upon_creation is True, f"{dag_id} must be created paused"


def test_dags_alert_on_failure_and_are_tagged_by_layer(dagbag):
    for dag_id, dag in dagbag.dags.items():
        assert LAYERS & set(dag.tags), f"{dag_id} needs a layer tag"
        for task in dag.tasks:
            assert task.on_failure_callback, f"{dag_id}.{task.task_id} has no failure alert"


def test_bronze_tasks_use_their_source_pool_and_emit_assets(dagbag):
    for source in ("shop_api", "shop_db"):
        task = dagbag.dags[f"bronze_{source}"].get_task("extract_load")
        assert task.pool == source
        assert [a.name for a in task.outlets] == [f"bronze_{source}"]


def test_silver_is_triggered_by_either_bronze_source(dagbag):
    condition = dagbag.dags["silver_shop"].timetable.asset_condition
    assert type(condition).__name__ == "AssetAny"
    assert {a.name for a in condition.objects} == {"bronze_shop_api", "bronze_shop_db"}


@pytest.mark.parametrize("layer", ["silver", "gold"])
def test_dbt_tasks_share_the_compute_pool_and_emit_their_layer_asset(dagbag, layer):
    dag = dagbag.dags[f"{layer}_shop"]
    assert {t.pool for t in dag.tasks} == {"lakehouse_compute"}
    assert [a.name for a in dag.get_task(f"build_{layer}").outlets] == [f"{layer}_shop"]


def test_gold_is_triggered_by_silver(dagbag):
    condition = dagbag.dags["gold_shop"].timetable.asset_condition
    assert {a.name for a in condition.objects} == {"silver_shop"}
