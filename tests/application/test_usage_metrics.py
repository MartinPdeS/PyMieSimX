"""Tests for hosted and local usage-metric behavior."""

from math import isnan
from unittest.mock import MagicMock

from PyMieSimX.gui import usage_metrics
from PyMieSimX.gui.admin import metric_text


def test_local_metrics_are_unavailable_and_not_persisted(tmp_path, monkeypatch):
    metrics_path = tmp_path / "metrics.json"
    monkeypatch.setenv("PYMIESIMX_USAGE_METRICS_BACKEND", "file")
    monkeypatch.setenv("PYMIESIMX_USAGE_METRICS_PATH", str(metrics_path))

    for metrics in (
        usage_metrics.load_usage_metrics(),
        usage_metrics.record_home_page_visit(),
        usage_metrics.record_experiment_run(),
        usage_metrics.record_single_run(),
    ):
        assert all(isnan(value) for value in metrics.to_home_page_dict().values())
    assert not metrics_path.exists()
    assert metric_text(float("nan")) == "NaN"


def test_postgres_backend_uses_standard_database_url(monkeypatch):
    monkeypatch.setenv("PYMIESIMX_USAGE_METRICS_BACKEND", "postgres")
    monkeypatch.delenv("PYMIESIMX_USAGE_METRICS_DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgresql://example/metrics")
    monkeypatch.setattr(usage_metrics, "psycopg", object())

    assert usage_metrics._use_postgres_backend() is True



def test_postgres_visit_history_upgrades_legacy_rows(*, monkeypatch):
    """Upgrade shared storage and load visits with or without connection metadata."""
    connection = MagicMock()
    cursor = connection.__enter__.return_value.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = (1,)
    cursor.fetchall.return_value = [
        (2, "2026-01-02 12:00:00", "/", "London, GB", "81.2.69.160", "Example network", "Example browser"),
        (1, "2026-01-01 10:00:00", "/single", "London, GB", None, None, None),
    ]
    monkeypatch.setattr(usage_metrics, "_use_postgres_backend", lambda: True)
    monkeypatch.setattr(usage_metrics, "_connect_postgres", lambda: connection)

    visits = usage_metrics.load_page_visits()

    assert visits == [
        usage_metrics.PageVisit(
            visit_id="database-2", visited_at="2026-01-02 12:00:00", route="/", location="London, GB",
            ip_address="81.2.69.160", organization="Example network", user_agent="Example browser",
        ),
        usage_metrics.PageVisit(
            visit_id="database-1", visited_at="2026-01-01 10:00:00", route="/single", location="London, GB",
        ),
    ]
    statements = [call.args[0] for call in cursor.execute.call_args_list]
    assert any("ADD COLUMN IF NOT EXISTS ip_address TEXT" in statement for statement in statements)
    assert any("ADD COLUMN IF NOT EXISTS organization TEXT" in statement for statement in statements)
    assert any("ADD COLUMN IF NOT EXISTS user_agent TEXT" in statement for statement in statements)


def test_counter_update_uses_one_connection(*, monkeypatch):
    """Read the incremented counters before leaving the write transaction."""
    connect = MagicMock()
    cursor = connect.return_value.__enter__.return_value.cursor.return_value.__enter__.return_value
    cursor.fetchall.return_value = [(usage_metrics.METRIC_SINGLE_RUN_COUNT, 19)]
    monkeypatch.setattr(usage_metrics, "_use_postgres_backend", lambda: True)
    monkeypatch.setattr(usage_metrics, "_connect_postgres", connect)

    assert usage_metrics.record_single_run().single_run_count == 19
    connect.assert_called_once_with()
    statements = [call.args[0] for call in cursor.execute.call_args_list]
    assert "INSERT INTO" in statements[-2]
    assert "SELECT metric_name" in statements[-1]
