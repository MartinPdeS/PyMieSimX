"""Regression tests for inline visit locations and trusted proxy resolution."""

from collections import deque
from io import BytesIO
from unittest.mock import Mock
from flask import Flask
from PyMieSimX.gui import admin, usage_metrics, visit_location
from PyMieSimX.gui.visit_location import request_connection, request_location


def test_lookup_uses_trusted_proxy_and_formats_partial_location(*, monkeypatch):
    """Use the client reported by the final trusted proxy, including partial records."""
    visit_location._lookup_location.cache_clear()
    lookup = Mock(return_value=BytesIO(b'{"city": "London", "country": "GB"}'))
    monkeypatch.setattr(visit_location, "urlopen", lookup)
    monkeypatch.setenv("PYMIESIMX_IPINFO_TOKEN", "test-token")
    monkeypatch.setenv("PYMIESIMX_TRUSTED_PROXY_COUNT", "1")
    with Flask(__name__).test_request_context(headers={"X-Forwarded-For": "1.1.1.1, 81.2.69.160"}):
        assert request_location() == "London, GB"
        assert request_location() == "London, GB"
    lookup.assert_called_once()
    sent_request = lookup.call_args.args[0]
    assert sent_request.full_url == "https://ipinfo.io/81.2.69.160/json"
    assert sent_request.get_header("Authorization") == "Bearer test-token"


def test_private_visits_and_failed_lookups(*, monkeypatch):
    """Skip private addresses and recover from a failed unauthenticated lookup."""
    visit_location._lookup_location.cache_clear()
    lookup = Mock(side_effect=[TimeoutError(), BytesIO(b'{"region":"England"}')])
    monkeypatch.setattr(visit_location, "urlopen", lookup)
    monkeypatch.delenv("PYMIESIMX_IPINFO_TOKEN", raising=False)
    monkeypatch.setenv("PYMIESIMX_TRUSTED_PROXY_COUNT", "0")
    app = Flask(__name__)
    with app.test_request_context(environ_base={"REMOTE_ADDR": "127.0.0.1"}):
        assert request_location() == "Unavailable"
    lookup.assert_not_called()
    with app.test_request_context(environ_base={"REMOTE_ADDR": "8.8.8.8"}):
        assert request_connection() == ("8.8.8.8", "Unavailable", "")
        assert request_location() == "England"
    assert lookup.call_args.args[0].get_header("Authorization") is None


def test_activity_displays_connections_including_legacy_rows(*, monkeypatch):
    """Match the RosettaX headers and keep visits with missing metadata visible."""
    visits = [
        usage_metrics.PageVisit(
            visit_id="2", visited_at="2026-01-02 12:00:00", route="/",
            location="London, GB", ip_address="81.2.69.160",
            organization="Example network", user_agent="Example browser",
        ),
        usage_metrics.PageVisit(visit_id="1", visited_at="2026-01-01 10:00:00", route="/single"),
    ]
    monkeypatch.setattr(usage_metrics, "load_page_visits", lambda: visits)
    total, unique_visitors, _, _, traffic, pages, rows = admin.activity_values(theme="dark")
    table = admin.build_recent_visits(rows=rows)
    assert [column["name"] for column in table.columns] == ["Time (UTC)", "Location", "IP address", "Page", "Details"]
    assert table.sort_action == "native"
    assert [row["location"] for row in table.data] == ["London, GB", "N/A"]
    assert [row["ip_address"] for row in table.data] == ["81.2.69.160", "N/A"]
    assert (total, unique_visitors) == ("2", "1")
    assert list(traffic.data[0].y) == [1, 1]
    assert list(traffic.data[1].y) == [0, 1]
    assert set(pages.data[0].y) == {"/", "/single"}
    details = admin.build_visit_details(row=table.data[0])
    assert [definition.children for definition in details[1].children[1::2]] == [
        "London, GB", "81.2.69.160", "Example network", "Example browser",
    ]


def test_record_page_visit_preserves_connection_in_both_backends(*, monkeypatch):
    """Store the same public IP, organization and user agent in both visit histories."""
    visit_location._lookup_location.cache_clear()
    monkeypatch.setattr(visit_location, "urlopen", Mock(return_value=BytesIO(
        b'{"city":"London","country":"GB","org":"Example network"}',
    )))
    monkeypatch.setenv("PYMIESIMX_TRUSTED_PROXY_COUNT", "0")
    save_visit = Mock()
    monkeypatch.setattr(usage_metrics, "save_page_visit", save_visit)
    monkeypatch.setattr(admin, "_recent_visits", deque(maxlen=200))
    app = Flask(__name__)
    with app.test_request_context(environ_base={"REMOTE_ADDR": "81.2.69.160"}, headers={"User-Agent": "Example browser"}):
        admin.record_page_visit(route="/single")
        admin.record_page_visit(route="/admin")
    save_visit.assert_called_once_with(
        route="/single", location="London, GB", ip_address="81.2.69.160",
        organization="Example network", user_agent="Example browser",
    )
    visit, = admin._recent_visits
    assert (visit.ip_address, visit.organization, visit.user_agent) == ("81.2.69.160", "Example network", "Example browser")
    visit_location._lookup_location.cache_clear()
