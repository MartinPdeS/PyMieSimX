"""Tests for the hidden, token-gated administration page."""

from collections import deque
from datetime import datetime, timedelta, timezone

from PyMieSimX.gui import admin, usage_metrics
from PyMieSimX.gui.admin import (
    ADMIN_TOKEN_ENV_VAR,
    collect_admin_dashboard_data,
    dashboard_values,
    is_admin_access_granted,
)
from PyMieSimX.gui.interface import create_studio_app


def test_admin_token_must_be_configured_and_match(monkeypatch):
    monkeypatch.delenv(ADMIN_TOKEN_ENV_VAR, raising=False)
    assert not is_admin_access_granted("anything")

    monkeypatch.setenv(ADMIN_TOKEN_ENV_VAR, "secret-token")
    assert is_admin_access_granted("secret-token")
    assert not is_admin_access_granted("secret-token-extra")
    assert not is_admin_access_granted(None)


def test_admin_dashboard_loads_metrics_and_rechecks_token(monkeypatch):
    monkeypatch.setenv(ADMIN_TOKEN_ENV_VAR, "secret-token")
    metrics = usage_metrics.UsageMetrics(12, 5, 7)
    monkeypatch.setattr(usage_metrics, "load_usage_metrics", lambda: metrics)

    data = collect_admin_dashboard_data()
    assert dashboard_values(data)[:3] == ("12", "5", "7")

    client = create_studio_app().test_client()
    endpoint = "/studio/api/v1/activity"
    assert client.get(endpoint).status_code == 401
    client.post("/admin/login", data={"token": "secret-token"})
    assert client.get(endpoint).json["totals"][:3] == ["12", "5", "7"]
    monkeypatch.setenv(ADMIN_TOKEN_ENV_VAR, "rotated")
    assert client.get(endpoint).status_code == 401


def test_admin_sign_in_and_redirect(monkeypatch):
    """Exercise direct navigation, form submission and session-backed routing."""
    monkeypatch.setenv(ADMIN_TOKEN_ENV_VAR, "secret-token")
    application = create_studio_app()
    with application.test_client() as client:
        assert client.get("/admin?token=secret-token").location == "/admin/login"
        assert b"Administrator sign-in" in client.get("/admin/login").data
        assert client.post("/admin/login", data={"token": "wrong"}).status_code == 403
        response = client.post("/admin/login", data={"token": "secret-token"})
        assert response.status_code == 303
        assert response.location == "/admin"
        assert "Max-Age=1800" in response.headers["Set-Cookie"]
        assert client.get("/admin").status_code == 200
        monkeypatch.delenv(ADMIN_TOKEN_ENV_VAR)
        assert client.get("/admin/login").status_code == 404
        assert client.get("/admin").location == "/admin/login"


def test_activity_windows_and_local_fallback(monkeypatch):
    """Filter UTC dates before counting views, grouping IPs and building the log."""
    today = datetime.now(timezone.utc).date()
    visits = [
        usage_metrics.PageVisit(
            visit_id=str(index), visited_at=f"{today - timedelta(days=age)} 00:00:00",
            route="/single", ip_address=address,
        )
        for index, (age, address) in enumerate([(0, "192.0.2.1"), (0, None), (6, "192.0.2.1"), (7, "192.0.2.2"), (30, None)])
    ]
    monkeypatch.setattr(usage_metrics, "load_page_visits", lambda: None)
    monkeypatch.setattr(admin, "_recent_visits", deque(visits, maxlen=200))
    for period, expected in (("today", 2), ("week", 3), ("month", 4), ("all", 5)):
        total, distinct, views_today, ips_today, traffic, pages, rows = admin.activity_values(theme="light", period=period)
        assert int(total) == len(rows) == sum(traffic.data[0].y) == sum(pages.data[0].x) == expected
        assert (views_today, ips_today) == ("2", "1")
        assert distinct == ("1" if expected < 4 else "2")
        assert "Server process" in traffic.layout.meta["scope"]
    monkeypatch.setattr(usage_metrics, "load_page_visits", lambda: [])
    empty = admin.activity_values(theme="dark", period="today")
    assert empty[:4] == ("0", "0", "0", "0")
    assert empty[-1] == []
    assert "PostgreSQL" in empty[4].layout.meta["scope"]



def test_admin_logout_and_unavailable_metrics(monkeypatch):
    """Sign out without disabling the server or changing other sessions."""
    monkeypatch.setenv(ADMIN_TOKEN_ENV_VAR, "secret-token")
    application = create_studio_app()
    with application.test_client() as client:
        client.post("/admin/login", data={"token": "secret-token"})
        assert client.get("/admin").status_code == 200
        assert client.post("/admin/logout").location == "/admin/login"
        assert client.get("/admin").location == "/admin/login"
    assert dashboard_values(admin.AdminDashboardData())[:3] == ("Unavailable",) * 3
