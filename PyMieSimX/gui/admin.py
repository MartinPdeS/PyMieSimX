"""Token-gated administration dashboard for server-side usage counters."""

import hmac
import os
from collections import Counter, defaultdict, deque
from threading import Lock
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4
from dash import dash_table, dcc, html
from plotly import graph_objects as go
from flask import Response, has_request_context, redirect, request
from itsdangerous import BadData, URLSafeTimedSerializer
from PyMieSimX.gui import usage_metrics
from PyMieSimX.gui.components import Card
from PyMieSimX.gui.visit_location import request_connection


ADMIN_TOKEN_ENV_VAR = "PYMIESIMX_ADMIN_TOKEN"
ADMIN_COOKIE = "pymiesimx-admin"
ADMIN_SESSION_SECONDS = 30 * 60
REFRESH_INTERVAL_MILLISECONDS = 30_000


_PUBLIC_PAGES = frozenset({
    "/", "/experiment", "/single", "/population", "/examples", "/documentation", "/settings",
})
_recent_visits: deque[usage_metrics.PageVisit] = deque(maxlen=200)
_recent_visits_lock = Lock()


def record_page_visit(*, route: str) -> None:
    """Record a public-page visit in the process history and shared storage."""
    if route not in _PUBLIC_PAGES:
        return
    address, location, organization = request_connection()
    user_agent = request.headers.get("User-Agent", "")[:1024] if address else ""
    visit = usage_metrics.PageVisit(
        visit_id=uuid4().hex,
        visited_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        route=route,
        location=location,
        ip_address=address,
        organization=organization,
        user_agent=user_agent,
    )
    with _recent_visits_lock:
        _recent_visits.appendleft(visit)
    usage_metrics.save_page_visit(route=route, location=location, ip_address=address, organization=organization, user_agent=user_agent)


def activity_values(*, theme: str) -> tuple[str, str, str, str, go.Figure, go.Figure, list[dict[str, str]]]:
    """Build traffic summaries and table rows from the same retained visit history."""
    visits = usage_metrics.load_page_visits()
    if visits is None:
        with _recent_visits_lock:
            visits = list(_recent_visits)

    visit_counts: Counter[str] = Counter()
    unique_by_date: dict[str, set[str]] = defaultdict(set)
    unique_addresses: set[str] = set()
    page_counts: Counter[str] = Counter()
    rows = []
    for visit in visits:
        date = visit.visited_at[:10]
        visit_counts[date] += 1
        page_counts[visit.route] += 1
        if visit.ip_address:
            unique_by_date[date].add(visit.ip_address)
            unique_addresses.add(visit.ip_address)
        rows.append({
            "id": visit.visit_id,
            "visited_at": visit.visited_at,
            "location": visit.location if visit.location and visit.location != "Unavailable" else "N/A",
            "ip_address": visit.ip_address or "N/A",
            "path": visit.route,
            "details": "View details",
            "organization": visit.organization or "N/A",
            "user_agent": visit.user_agent or "N/A",
        })

    dates = sorted(visit_counts)
    traffic = go.Figure()
    traffic.add_bar(x=dates, y=[visit_counts[date] for date in dates], name="Visits", marker_color="#0d6efd")
    traffic.add_scatter(
        x=dates, y=[len(unique_by_date[date]) for date in dates],
        name="Unique visitors", mode="lines+markers", line={"color": "#20c997"},
    )
    traffic.update_layout(xaxis_title="Date (UTC)", yaxis_title="Visits", legend={"orientation": "h", "y": 1.15})
    traffic.update_xaxes(type="category")
    page_totals = list(reversed(page_counts.most_common()))
    pages = go.Figure(go.Bar(
        x=[count for _, count in page_totals], y=[path for path, _ in page_totals],
        orientation="h", marker_color="#0d6efd",
    ))
    pages.update_layout(xaxis_title="Visits", yaxis_title="Page")
    for figure in (traffic, pages):
        figure.update_layout(
            template="plotly_dark" if theme == "dark" else "plotly_white",
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            margin={"l": 60, "r": 30, "t": 45, "b": 50},
        )
        if not visits:
            figure.add_annotation(text="No visits recorded yet.", x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False)

    today = datetime.now(timezone.utc).date().isoformat()
    return (
        str(len(visits)), str(len(unique_addresses)), str(visit_counts[today]), str(len(unique_by_date[today])),
        traffic, pages, rows,
    )


def build_recent_visits(*, rows: list[dict[str, str]]) -> dash_table.DataTable:
    """Render a sortable table of the most recent page visits."""
    return dash_table.DataTable(
        id="admin-recent-visits-table",
        columns=[
            {"name": "Time (UTC)", "id": "visited_at"},
            {"name": "Location", "id": "location"},
            {"name": "IP address", "id": "ip_address"},
            {"name": "Page", "id": "path"},
            {"name": "Details", "id": "details"},
        ],
        data=rows,
        page_size=200,
        sort_action="native",
        style_table={"maxHeight": "32rem", "overflow": "auto"},
        style_cell={
            "textAlign": "left", "fontFamily": "inherit", "padding": "8px 12px",
            "color": "var(--ink)", "backgroundColor": "var(--panel)", "border": "1px solid var(--line)",
        },
        style_header={"fontWeight": "700"},
        style_cell_conditional=[
            {"if": {"column_id": "details"}, "cursor": "pointer", "textDecoration": "underline"},
        ],
    )


def build_visit_details(*, row: dict[str, str]) -> list:
    """Render connection metadata for the selected visit."""
    return [
        html.H2(f"Visit details · {row['visited_at']} UTC", id="admin-visit-title"),
        html.Dl([
            html.Dt("Location"), html.Dd(row["location"]),
            html.Dt("IP address"), html.Dd(row["ip_address"]),
            html.Dt("Organization"), html.Dd(row["organization"]),
            html.Dt("User agent"), html.Dd(row["user_agent"]),
        ]),
    ]


@dataclass(frozen=True)
class AdminDashboardData:
    """Snapshot displayed by the administration dashboard."""

    metrics: usage_metrics.UsageMetrics = field(default_factory=usage_metrics.UsageMetrics)
    generated_at: str = ""


def is_admin_access_granted(provided_token: Any) -> bool:
    """Return whether the provided token exactly matches server configuration."""
    configured_token = os.getenv(ADMIN_TOKEN_ENV_VAR, "").strip()
    candidate_token = str(provided_token or "").strip()
    return bool(configured_token and candidate_token and hmac.compare_digest(configured_token.encode(), candidate_token.encode()))


def _admin_serializer(*, token: str) -> URLSafeTimedSerializer:
    """Build the signer used by all workers for administrator sessions."""
    return URLSafeTimedSerializer(token, salt="pymiesimx-admin-session")


def has_admin_session() -> bool:
    """Verify the signed administrator cookie and its expiry on every request."""
    token = os.getenv(ADMIN_TOKEN_ENV_VAR, "").strip()
    if not token or not has_request_context():
        return False
    cookie = request.cookies.get(ADMIN_COOKIE)
    if not cookie:
        return False
    try:
        session_value: object = _admin_serializer(token=token).loads(cookie, max_age=ADMIN_SESSION_SECONDS)
        return session_value == "admin"
    except BadData:
        return False


def admin_login() -> Response:
    """Exchange a submitted administrator credential for a short-lived cookie."""
    token = os.getenv(ADMIN_TOKEN_ENV_VAR, "").strip()
    error = ""
    status = 200
    if not token:
        error = "Administrator access is unavailable on this server."
        status = 404
    elif request.method == "POST":
        if is_admin_access_granted(request.form.get("token", "")):
            response = redirect("/admin", code=303)
            response.set_cookie(
                ADMIN_COOKIE,
                _admin_serializer(token=token).dumps("admin"),
                max_age=ADMIN_SESSION_SECONDS,
                secure=os.getenv("RENDER") == "true" or request.is_secure,
                httponly=True,
                samesite="Strict",
            )
            response.headers["Cache-Control"] = "no-store"
            return response
        error = "The administrator token was incorrect."
        status = 403

    form = ""
    if token:
        form = """
        <form method="post" action="/admin/login">
            <label for="token">Administrator token</label>
            <input id="token" name="token" type="password" autocomplete="current-password" required>
            <button type="submit">Sign in</button>
        </form>"""
    return Response(
        f"""<!doctype html>
        <html lang="en"><head><meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <link rel="stylesheet" href="/assets/admin-login.css">
        <title>Administrator sign-in · PyMieSimX</title></head>
        <body class="pymiesimx-admin-login"><main><h1>Administrator sign-in</h1>
        <p role="status">{error}</p>{form}
        <a href="/">Return to PyMieSimX</a></main></body></html>""",
        status=status,
        mimetype="text/html",
        headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
    )


def collect_admin_dashboard_data() -> AdminDashboardData:
    """Load the current server-side usage counters."""
    return AdminDashboardData(
        metrics=usage_metrics.load_usage_metrics(),
        generated_at=f"{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} UTC",
    )


def metric_text(value: object) -> str:
    """Format a metric for display, including unavailable local values."""
    if isinstance(value, float) and value != value:
        return "NaN"
    return str(value)


def dashboard_values(data: AdminDashboardData) -> tuple[str, str, str, str]:
    """Return callback-ready metric values and update timestamp."""
    metrics = data.metrics
    return (
        metric_text(metrics.home_page_visit_count),
        metric_text(metrics.experiment_run_count),
        metric_text(metrics.single_run_count),
        f"Last updated: {data.generated_at}",
    )


def build_admin_page(token: str | None = None, *, theme: str = "light") -> html.Div:
    """Build the hidden dashboard or an intentionally generic denial page."""
    if not has_admin_session() and not is_admin_access_granted(token):
        return html.Div(
            html.Section(
                className=Card.classes(color="blue", extra="admin-access-card"),
                children=[
                    html.H2("Page not available"),
                    html.P("The requested page is not available on this server."),
                ],
            ),
            className="page-content-stack admin-page",
        )

    values = dashboard_values(collect_admin_dashboard_data())
    total_visits, unique_visitors, visits_today, unique_today, traffic, pages, rows = activity_values(theme=theme)
    tiles = (
        ("admin-total-visits", total_visits, "Total visits"),
        ("admin-unique-visitors", unique_visitors, "Unique visitors"),
        ("admin-visits-today", visits_today, "Visits today"),
        ("admin-unique-visitors-today", unique_today, "Unique visitors today"),
        ("admin-home-page-visits", values[0], "Home page visits"),
        ("admin-experiment-runs", values[1], "Parameter sweeps"),
        ("admin-single-runs", values[2], "Particle explorations"),
    )
    return html.Div(
        className="page-content-stack admin-page",
        children=[
            dcc.Interval(id="admin-refresh-interval", interval=REFRESH_INTERVAL_MILLISECONDS, n_intervals=0),
            html.Section(
                className="admin-header",
                children=[
                    html.H1("Administration"),
                    html.P("Traffic summaries use the latest 200 recorded visits.", className="admin-description"),
                    html.Div(
                        [
                            html.Span(values[3], id="admin-last-updated"),
                            html.Button("Refresh", id="admin-refresh-button", n_clicks=0, className="admin-refresh"),
                        ],
                        className="admin-toolbar",
                    ),
                ],
            ),
            html.Div(
                [
                    html.Section(
                        className="admin-metric-card",
                        children=[
                            html.Div(value, id=value_id, className="admin-metric-value"),
                            html.Div(label, className="admin-metric-label"),
                        ],
                    )
                    for value_id, value, label in tiles
                ],
                className="admin-metric-grid",
            ),
            html.Section([
                html.Header(html.H2("Traffic")),
                dcc.Graph(id="admin-visits-over-time-graph", figure=traffic, config={"displayModeBar": False}),
            ], className="admin-activity-card"),
            html.Section([
                html.Header(html.H2("Pages")),
                dcc.Graph(id="admin-page-breakdown-graph", figure=pages, config={"displayModeBar": False}),
            ], className="admin-activity-card"),
            html.Section([
                html.Header([
                    html.H2("Recent activity"),
                    html.P("Latest 200 public page visits. Without PostgreSQL, activity is limited to the current server process."),
                ]),
                html.Div(build_recent_visits(rows=rows), id="admin-recent-visits"),
                html.Dialog(
                    [html.Div(id="admin-visit-details-content"), html.Button("Close", id="admin-close-visit", className="admin-refresh")],
                    id="admin-visit-details", className="admin-visit-details", open=False,
                    **{"aria-labelledby": "admin-visit-title"},
                ),
            ], className="admin-activity-card"),
        ],
    )


__all__ = [
    "ADMIN_TOKEN_ENV_VAR",
    "AdminDashboardData",
    "build_admin_page",
    "collect_admin_dashboard_data",
    "dashboard_values",
    "is_admin_access_granted",
]
