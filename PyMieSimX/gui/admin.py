"""Token-gated administration dashboard for server-side usage counters."""

import hmac
import os
from collections import Counter, defaultdict, deque
from threading import Lock
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4
from plotly import graph_objects as go
from flask import Response, has_request_context, redirect, request
from itsdangerous import BadData, URLSafeTimedSerializer
from PyMieSimX.gui import usage_metrics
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


def activity_values(*, theme: str, period: str = "all") -> tuple[str, str, str, str, go.Figure, go.Figure, list[dict[str, str]]]:
    """Build traffic summaries and table rows from the same retained visit history."""
    visits = usage_metrics.load_page_visits()
    source = "Server process" if visits is None else "PostgreSQL"
    if visits is None:
        with _recent_visits_lock:
            visits = list(_recent_visits)

    now = datetime.now(timezone.utc)
    today = now.date()
    days = {"today": 1, "week": 7, "month": 30}.get(period)
    if days:
        first_day = (today - timedelta(days=days - 1)).isoformat()
        visits = [visit for visit in visits if first_day <= visit.visited_at[:10] <= today.isoformat()]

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

    # Use hourly buckets for a single day. Do not extrapolate beyond retained records.
    dates = sorted(visit_counts)
    hourly = len(dates) == 1
    if hourly:
        buckets = [f"{hour:02d}:00" for hour in range(24)]
        counts = Counter(visit.visited_at[11:13] + ":00" for visit in visits)
        addresses: dict[str, set[str]] = defaultdict(set)
        for visit in visits:
            if visit.ip_address:
                addresses[visit.visited_at[11:13] + ":00"].add(visit.ip_address)
        if dates[0] == today.isoformat():
            buckets = buckets[:now.hour + 1]
    else:
        buckets = dates
        counts = visit_counts
        addresses = unique_by_date

    dark = theme == "dark"
    ink = "#c9dbef" if dark else "#435a76"
    blue = "#70acff" if dark else "#326ae1"
    teal = "#52e0c3" if dark else "#008578"
    grid = "#34495e" if dark else "#e8eef5"
    scope = f"{source} · Up to 200 recent visits"
    if hourly:
        scope += f" · {dates[0]} UTC"
    traffic = go.Figure()
    traffic.add_bar(
        x=buckets, y=[counts[key] for key in buckets], name="Page views",
        marker_color=blue, opacity=0.86, hovertemplate="%{y} views<extra></extra>",
    )
    traffic.add_scatter(
        x=buckets, y=[len(addresses[key]) for key in buckets], name="Distinct IPs",
        mode="lines+markers", line={"color": teal, "width": 2.5}, marker_size=6,
        hovertemplate="%{y} distinct IPs<extra></extra>",
    )
    traffic.update_layout(
        meta={"scope": scope}, hovermode="x unified", bargap=0.35,
        legend={"orientation": "h", "y": 1.04, "yanchor": "bottom"},
        margin={"l": 38, "r": 18, "t": 44, "b": 42},
    )
    traffic.update_xaxes(type="category", nticks=5, tickangle=0, showgrid=False)
    traffic.update_yaxes(gridcolor=grid, rangemode="tozero", dtick=1 if max(counts.values(), default=0) < 5 else None, nticks=5)
    page_totals = list(reversed(page_counts.most_common()))
    pages = go.Figure(go.Bar(
        x=[count for _, count in page_totals], y=[path for path, _ in page_totals],
        orientation="h", marker_color=blue, text=[str(count) for _, count in page_totals],
        textposition="outside", cliponaxis=False, hovertemplate="%{y} · %{x} views<extra></extra>",
    ))
    pages.update_layout(bargap=0.48, margin={"l": 12, "r": 42, "t": 10, "b": 12})
    pages.update_xaxes(visible=False, rangemode="tozero")
    pages.update_yaxes(automargin=True, showgrid=False, ticks="outside", ticklen=9, tickcolor="rgba(0,0,0,0)")
    for figure in (traffic, pages):
        figure.update_layout(
            template="plotly_dark" if dark else "plotly_white", height=238,
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font={"family": "system-ui, sans-serif", "size": 11, "color": ink},
            hoverlabel={"font_family": "system-ui, sans-serif"},
        )
        if not visits:
            figure.update_xaxes(visible=False)
            figure.update_yaxes(visible=False)
            figure.update_layout(showlegend=False)
            figure.add_annotation(text="No recorded visits in this period.", x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False)

    today_key = today.isoformat()
    return (
        str(len(visits)), str(len(unique_addresses)), str(visit_counts[today_key]), str(len(unique_by_date[today_key])),
        traffic, pages, rows,
    )


def build_recent_visits(*, rows: list[dict[str, str]]):
    """Render a sortable table of the most recent page visits."""
    from dash import dash_table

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
        page_size=10,
        hidden_columns=["ip_address"],
        sort_action="native",
        style_table={"overflowX": "auto"},
        style_cell={
            "textAlign": "left", "fontFamily": "inherit", "padding": "8px 12px",
            "color": "var(--surface-ink)", "backgroundColor": "var(--surface)",
            "border": "none", "borderBottom": "1px solid var(--surface-edge)", "fontSize": "13px",
        },
        style_header={"fontWeight": "600", "backgroundColor": "var(--admin-soft)", "color": "var(--admin-muted)"},
        style_cell_conditional=[
            {"if": {"column_id": "details"}, "cursor": "pointer", "color": "var(--admin-link)", "fontWeight": "600"},
        ],
    )


def build_visit_details(*, row: dict[str, str]) -> list:
    """Render connection metadata for the selected visit."""
    from dash import html

    return [
        html.H2(f"Visit details · {row['visited_at']} UTC", id="admin-visit-title"),
        html.Dl([
            html.Dt("Location"), html.Dd(row["location"]),
            html.Dt("IP address"), html.Dd(row["ip_address"]),
            html.Dt("Organization"), html.Dd(row["organization"]),
            html.Dt("User agent"), html.Dd(row["user_agent"]),
        ]),
        html.P(row.get("path", ""), className="admin-path"),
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


def admin_logout() -> Response:
    """Remove the administrator cookie from this browser."""
    response = redirect("/admin/login", code=303)
    response.delete_cookie(ADMIN_COOKIE, httponly=True, samesite="Strict")
    response.headers["Cache-Control"] = "no-store"
    return response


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
        <body class="pymiesimx-admin-login"><main>
        <header><img src="/assets/pymiesim-favicon.svg" width="32" alt="">PyMieSimX</header>
        <section><h1>Administrator sign-in</h1>
        <p role="status">{error}</p>{form}
        <a href="/">← Return to PyMieSimX</a></section></main></body></html>""",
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
    counters = (metrics.home_page_visit_count, metrics.experiment_run_count, metrics.single_run_count)
    home, sweeps, single = ("Unavailable" if metric_text(value) == "NaN" else f"{value:,}" for value in counters)
    return home, sweeps, single, f"Updated {data.generated_at}"


def build_admin_page(token: str | None = None, *, theme: str = "light"):
    """Build the hidden dashboard or an intentionally generic denial page."""
    from dash import dcc, html
    from PyMieSimX.gui.components import Card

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
        ("admin-total-visits", total_visits, "Page views"),
        ("admin-unique-visitors", unique_visitors, "Distinct IPs"),
        ("admin-visits-today", visits_today, "Views today"),
        ("admin-unique-visitors-today", unique_today, "Distinct IPs today"),
    )
    counters = (
        ("admin-home-page-visits", values[0], "Home views"),
        ("admin-experiment-runs", values[1], "Parameter scans"),
        ("admin-single-runs", values[2], "Single scatterer runs"),
    )
    return html.Div(className="admin-page", children=[
        dcc.Location(id="admin-session-location", refresh=True),
        dcc.Interval(id="admin-session-check", interval=REFRESH_INTERVAL_MILLISECONDS),
        dcc.Interval(id="admin-refresh-interval", interval=REFRESH_INTERVAL_MILLISECONDS),
        dcc.Store(id="admin-visit-snapshot", data=rows),
        html.Header(className="admin-banner", children=[
            html.Div([html.H1("Administration"), html.Span(values[3], id="admin-last-updated")]),
            html.Div(className="admin-actions", children=[
                html.Button("Pause updates", id="admin-pause", n_clicks=0, title="Automatic refresh every 30 seconds"),
                html.Button("Refresh", id="admin-refresh-button", n_clicks=0),
                html.Form(html.Button("Sign out", type="submit"), method="post", action="/admin/logout"),
            ]),
        ]),
        html.Section(className="admin-counters", children=[
            html.Div([html.H2("Server totals"), html.P("Cumulative · PostgreSQL")]),
            *[html.Div([html.Span(label), html.Strong(value, id=identifier)]) for identifier, value, label in counters],
        ]),
        html.Div(className="admin-range", children=[
            html.Div([html.H2("Traffic overview"), html.P(traffic.layout.meta["scope"], id="admin-scope")]),
            dcc.RadioItems(
                id="admin-period", value="all", className="admin-period",
                options=[{"value": key, "label": label} for key, label in (
                    ("today", "Today"), ("week", "7 days"), ("month", "30 days"), ("all", "All retained"),
                )],
            ),
        ]),
        html.Div(className="admin-metrics", children=[
            html.Div([html.Span(label), html.Strong(value, id=identifier)], className="admin-stat")
            for identifier, value, label in tiles
        ]),
        html.Div(className="admin-charts", children=[
            html.Section(className="admin-block", children=[
                html.Header([html.H2(title), html.Span(caption)]),
                dcc.Graph(id=identifier, figure=figure, responsive=True, config={"displayModeBar": False}),
            ]) for identifier, figure, title, caption in (
                ("admin-visits-over-time-graph", traffic, "Traffic over time", "UTC"),
                ("admin-page-breakdown-graph", pages, "Top pages", "Views"),
            )
        ]),
        html.P("Time filters use UTC calendar days within the retained history. Distinct IPs exclude missing addresses and may represent multiple people.", className="admin-note"),
        html.Section(className="admin-block admin-log", children=[
            html.Header([
                html.Div([html.H2("Visit log"), html.Span(id="admin-log-count", role="status")]),
                html.Div(className="admin-tools", children=[
                    dcc.Input(id="admin-search", type="search", placeholder="Search location, page or network", autoComplete="off", value=""),
                    dcc.Checklist(id="admin-addresses", options=[{"label": "Show IPs", "value": "visible"}], value=[]),
                    html.Button("Clear", id="admin-clear", n_clicks=0),
                ]),
            ]),
            html.Div(build_recent_visits(rows=rows), id="admin-recent-visits"),
            html.Dialog([
                html.Div(id="admin-visit-details-content"),
                html.Button("Close", id="admin-close-visit", className="admin-refresh"),
            ], id="admin-visit-details", className="admin-visit-details", open=False, **{"aria-labelledby": "admin-visit-title"}),
        ]),
    ])


__all__ = [
    "ADMIN_TOKEN_ENV_VAR",
    "AdminDashboardData",
    "build_admin_page",
    "collect_admin_dashboard_data",
    "dashboard_values",
    "is_admin_access_granted",
]
