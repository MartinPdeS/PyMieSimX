"""Server-side usage counters, available only with PostgreSQL configured."""


import logging
import os
from dataclasses import dataclass
from typing import Any

try:
    import psycopg
except Exception:  # pragma: no cover - exercised through fallback behavior.
    psycopg = None


LOGGER = logging.getLogger(__name__)

METRICS_BACKEND_ENV_VAR = "PYMIESIMX_USAGE_METRICS_BACKEND"
SHOW_METRIC_ENV_VAR = "SHOW_METRIC"
METRICS_DATABASE_URL_ENV_VAR = "PYMIESIMX_USAGE_METRICS_DATABASE_URL"
DATABASE_URL_ENV_VAR = "DATABASE_URL"
METRICS_TABLE = "metrics_counters"

METRIC_HOME_PAGE_VISIT_COUNT = "pymiesimx_home_page_visit_count"
METRIC_EXPERIMENT_RUN_COUNT = "pymiesimx_experiment_run_count"
METRIC_SINGLE_RUN_COUNT = "pymiesimx_single_run_count"

@dataclass(frozen=True)
class UsageMetrics:
    """Aggregate PyMieSimX usage counters."""

    home_page_visit_count: int | float = float("nan")
    experiment_run_count: int | float = float("nan")
    single_run_count: int | float = float("nan")

    def to_dict(self) -> dict[str, int | float]:
        """Return a JSON-safe mapping."""
        return {
            "home_page_visit_count": self.home_page_visit_count,
            "experiment_run_count": self.experiment_run_count,
            "single_run_count": self.single_run_count,
        }

    def to_home_page_dict(self) -> dict[str, int | float]:
        """Return the field names expected by the Home page."""
        return {
            "home_page_visits": self.home_page_visit_count,
            "experiment_runs": self.experiment_run_count,
            "single_runs": self.single_run_count,
        }


def show_public_metrics() -> bool:
    """Expose the visit counter only when explicitly enabled for a hosted backend."""
    return os.getenv(SHOW_METRIC_ENV_VAR, "false").strip().lower() in {"true", "1", "yes", "on"} and _use_postgres_backend()


def load_usage_metrics() -> UsageMetrics:
    """Load hosted counters, or return unavailable values when run locally."""
    if _use_postgres_backend():
        try:
            return _load_from_postgres()
        except Exception:
            LOGGER.exception("Failed to load PyMieSimX usage metrics from PostgreSQL.")
    return UsageMetrics()


def record_home_page_visit() -> UsageMetrics:
    """Atomically increment the server-side home-page visit counter."""
    return _update(home_page_visit_delta=1, experiment_run_delta=0, single_run_delta=0)


def record_experiment_run() -> UsageMetrics:
    """Atomically increment the completed parameter-sweep counter."""
    return _update(home_page_visit_delta=0, experiment_run_delta=1, single_run_delta=0)


def record_single_run() -> UsageMetrics:
    """Atomically increment the completed particle-explorer counter."""
    return _update(home_page_visit_delta=0, experiment_run_delta=0, single_run_delta=1)


def _update(*, home_page_visit_delta: int, experiment_run_delta: int, single_run_delta: int) -> UsageMetrics:
    if _use_postgres_backend():
        try:
            return _update_postgres(
                home_page_visit_delta=home_page_visit_delta,
                experiment_run_delta=experiment_run_delta,
                single_run_delta=single_run_delta,
            )
        except Exception:
            LOGGER.exception("Failed to update PyMieSimX usage metrics in PostgreSQL.")

    # Local installations deliberately neither persist nor display usage data.
    return UsageMetrics()


@dataclass(frozen=True, kw_only=True)
class PageVisit:
    """A retained public-page visit with optional connection metadata."""

    visit_id: str
    visited_at: str
    route: str
    location: str | None = None
    ip_address: str | None = None
    organization: str | None = None
    user_agent: str | None = None


def save_page_visit(
    *,
    route: str,
    location: str = "Unavailable",
    ip_address: str = "",
    organization: str = "",
    user_agent: str = "",
) -> None:
    """Record a public page visit when shared storage is configured."""
    if not _use_postgres_backend():
        return
    try:
        with _connect_postgres() as connection, connection.cursor() as cursor:
            _ensure_activity_table(cursor)
            cursor.execute(
                """
                INSERT INTO pymiesimx_page_visits (route, location, ip_address, organization, user_agent)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (route, location, ip_address or None, organization or None, user_agent or None),
            )
            cursor.execute("""
                DELETE FROM pymiesimx_page_visits
                WHERE id < (SELECT id FROM pymiesimx_page_visits ORDER BY id DESC OFFSET 199 LIMIT 1)
                """)
    except Exception:
        LOGGER.exception("Failed to record shared PyMieSimX page activity.")


def load_page_visits() -> list[PageVisit] | None:
    """Return shared activity, or None when shared storage is unavailable."""
    if not _use_postgres_backend():
        return None
    try:
        with _connect_postgres() as connection, connection.cursor() as cursor:
            _ensure_activity_table(cursor)
            cursor.execute("""
                SELECT id, to_char(visited_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS'),
                       route, location, ip_address, organization, user_agent
                FROM pymiesimx_page_visits ORDER BY id DESC LIMIT 200
                """)
            return [
                PageVisit(
                    visit_id=f"database-{visit_id}", visited_at=visited_at, route=route,
                    location=location, ip_address=ip_address, organization=organization,
                    user_agent=user_agent,
                )
                for visit_id, visited_at, route, location, ip_address, organization, user_agent in cursor.fetchall()
            ]
    except Exception:
        LOGGER.exception("Failed to read shared PyMieSimX page activity.")
        return None


def _ensure_activity_table(cursor: Any) -> None:
    """Create or upgrade shared activity storage when needed."""
    cursor.execute("""
        SELECT COUNT(*) FROM pg_attribute
        WHERE attrelid = to_regclass('pymiesimx_page_visits') AND NOT attisdropped
          AND attname IN ('location', 'ip_address', 'organization', 'user_agent')
        """)
    if cursor.fetchone()[0] == 4:
        return

    # Multiple web workers can encounter an old schema on their first request.
    cursor.execute("SELECT pg_advisory_xact_lock(hashtext('pymiesimx_page_visits_schema'))")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pymiesimx_page_visits (
            id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            route TEXT NOT NULL,
            visited_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """)
    cursor.execute("""
        ALTER TABLE pymiesimx_page_visits
            ADD COLUMN IF NOT EXISTS location TEXT,
            ADD COLUMN IF NOT EXISTS ip_address TEXT,
            ADD COLUMN IF NOT EXISTS organization TEXT,
            ADD COLUMN IF NOT EXISTS user_agent TEXT
        """)


def _use_postgres_backend() -> bool:
    backend = os.getenv(METRICS_BACKEND_ENV_VAR, "file").strip().lower()
    if backend != "postgres":
        return False
    if psycopg is None:
        LOGGER.warning("PostgreSQL metrics requested but psycopg is unavailable; using file fallback.")
        return False
    return bool(_get_database_url())


def _get_database_url() -> str:
    return os.getenv(METRICS_DATABASE_URL_ENV_VAR, "").strip() or os.getenv(DATABASE_URL_ENV_VAR, "").strip()


def _connect_postgres():
    database_url = _get_database_url()
    if not database_url:
        raise RuntimeError("PostgreSQL metrics requested but no database URL is configured.")
    return psycopg.connect(database_url)


def _ensure_table(connection: Any) -> None:
    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {METRICS_TABLE} (
                metric_name TEXT PRIMARY KEY,
                metric_value BIGINT NOT NULL DEFAULT 0,
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
            """
        )


def _load_from_postgres() -> UsageMetrics:
    with _connect_postgres() as connection:
        _ensure_table(connection)
        with connection.cursor() as cursor:
            return _read_counters(cursor=cursor)


def _read_counters(*, cursor: Any) -> UsageMetrics:
    """Read the counters in the caller's transaction, including any increment."""
    names = [METRIC_HOME_PAGE_VISIT_COUNT, METRIC_EXPERIMENT_RUN_COUNT, METRIC_SINGLE_RUN_COUNT]
    cursor.execute("SELECT metric_name, metric_value FROM metrics_counters WHERE metric_name = ANY(%s)", (names,))
    values = {name: max(0, int(value)) for name, value in cursor.fetchall()}
    metrics = UsageMetrics(
        home_page_visit_count=values.get(METRIC_HOME_PAGE_VISIT_COUNT, 0),
        experiment_run_count=values.get(METRIC_EXPERIMENT_RUN_COUNT, 0),
        single_run_count=values.get(METRIC_SINGLE_RUN_COUNT, 0),
    )
    LOGGER.debug("Loaded PostgreSQL usage metrics=%s", metrics.to_dict())
    return metrics


def _update_postgres(*, home_page_visit_delta: int, experiment_run_delta: int, single_run_delta: int) -> UsageMetrics:
    deltas = {
        METRIC_HOME_PAGE_VISIT_COUNT: max(0, int(home_page_visit_delta)),
        METRIC_EXPERIMENT_RUN_COUNT: max(0, int(experiment_run_delta)),
        METRIC_SINGLE_RUN_COUNT: max(0, int(single_run_delta)),
    }
    with _connect_postgres() as connection:
        _ensure_table(connection)
        with connection.cursor() as cursor:
            for metric_name, delta in deltas.items():
                if delta <= 0:
                    continue
                cursor.execute(
                    f"""
                    INSERT INTO {METRICS_TABLE} (metric_name, metric_value)
                    VALUES (%s, %s)
                    ON CONFLICT (metric_name) DO UPDATE SET
                        metric_value = {METRICS_TABLE}.metric_value + EXCLUDED.metric_value,
                        updated_at = NOW()
                    """,
                    (metric_name, delta),
                )
            return _read_counters(cursor=cursor)


__all__ = [
    "UsageMetrics",
    "load_usage_metrics",
    "record_experiment_run",
    "record_home_page_visit",
    "record_single_run",
]
