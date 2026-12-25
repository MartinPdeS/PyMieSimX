"""Public Studio routes, guided workflows and private reporting."""

import json
import subprocess
import sys
from urllib.parse import urlsplit
import pytest
from PyMieSimX.gui.calculators import CALCULATORS
from PyMieSimX.gui.examples import EXAMPLES, example_link
from PyMieSimX.gui.interface import create_studio_app
from PyMieSimX.gui.metadata import PUBLIC_PATHS, PUBLIC_URL
from PyMieSimX.gui.sharing import read_simulation


@pytest.fixture(scope="module")
def studio_client():
    """Serve the production application without a network socket."""
    return create_studio_app().test_client()


def test_wsgi_serves_public_routes():
    """Load all public routes through the production server."""
    subprocess.run([sys.executable, "-c", """
from PyMieSimX.application.wsgi import server
from PyMieSimX.gui.metadata import PUBLIC_PATHS
client = server.test_client()
for path in PUBLIC_PATHS:
    assert client.get(path).status_code == 200, path
"""], check=True)


@pytest.mark.parametrize("path", ["/single", "/experiment", "/population"])
def test_workspace_navigation_order(studio_client, path):
    """Keep primary navigation above every workspace banner."""
    html = studio_client.get(path).text
    assert html.count("<header>") == 1
    assert html.index("</nav>") < html.index("<header>")


def test_home_workspace_shortcuts(studio_client):
    """Offer five runnable examples across all workspaces and retain the guided links."""
    page = studio_client.get("/").text
    featured = [item for item in EXAMPLES if example_link(item) in page]
    assert len(featured) == 5
    assert {item["setup"]["page"] for item in featured} == {"/experiment", "/population", "/single"}
    for item in featured:
        assert f'/assets/example-{item["id"]}.webp' in page
    for route in CALCULATORS:
        assert f'href="{route}"' in page


def test_home_scattering_banner(studio_client):
    """Serve the interactive mesh and its static fallback from Studio."""
    home = studio_client.get("/").text
    banner = home.split("</header>")[0]
    assert "Support the developer" in banner
    assert "Star on GitHub" in banner
    assert 'class="workspace-guide"' not in studio_client.get("/single").text
    for asset in ("home-banner-motion.js", "home-angular-mesh.json", "home-angular-scattering.webp"):
        assert f"/assets/{asset}" in home
        assert studio_client.get(f"/assets/{asset}").status_code == 200


def test_studio_identity_assets(studio_client):
    """Serve the browser, launcher and workspace artwork with the site."""
    home = studio_client.get("/").text
    for asset in ("pymiesim-favicon.svg", "studio-180.png", "studio.webmanifest"):
        assert f"/assets/{asset}" in home
        assert studio_client.get(f"/assets/{asset}").status_code == 200
    assert "PyMieSim-Studio" in home
    manifest = json.loads(studio_client.get("/assets/studio.webmanifest").data)
    assert manifest["name"] == "PyMieSim-Studio"
    for icon in manifest["icons"]:
        data = studio_client.get(icon["src"]).data
        width = int.from_bytes(data[16:20], "big")
        height = int.from_bytes(data[20:24], "big")
        assert icon["sizes"] == f"{width}x{height}"
    css = studio_client.get("/studio/static/banners.css").text
    for name in ("illuminated-particle", "resonances", "particle-distribution", "optical-geometry", "wavefronts"):
        assert f"/assets/{name}.svg" in css
        assert studio_client.get(f"/assets/{name}.svg").status_code == 200


@pytest.mark.parametrize("path", PUBLIC_PATHS)
def test_studio_public_routes_and_navigation(studio_client, path):
    """Serve canonical content and direct links to guided simulations and resources."""
    response = studio_client.get(path + "?simulation=private-query")
    assert response.status_code == 200
    assert f'<link rel="canonical" href="{PUBLIC_URL}{path}">' in response.text
    assert "private-query" not in response.text
    nav = response.text.split("</nav>")[0]
    assert '<a href="/studio"' in nav
    assert '<a href="/documentation"' in nav
    assert "<summary>" not in nav
    if path.startswith("/documentation") or path == "/citation":
        topics = response.text.split("</header>")[1].split("<main")[0]
        assert 'aria-label="Resource topics"' in topics
        assert f'href="{path}" aria-current="page"' in topics
        assert "Interactive tutorials" in topics
    assert "<h1" in response.text
    if path == "/studio" or path in CALCULATORS:
        assert response.text.index("</header>") < response.text.index('class="topics"')
        for route in ("/studio", *CALCULATORS):
            assert f'href="{route}"' in response.text.split('class="topics"')[1]


@pytest.mark.parametrize("path", CALCULATORS)
def test_guided_content_and_calculation(studio_client, path):
    """Keep the original calculator, formula, comparisons and workspace handoff."""
    page = studio_client.get(path).text
    schema = json.loads(page.split('type="application/ld+json">')[1].split("</script>")[0])
    assert schema["url"] == PUBLIC_URL + path
    assert CALCULATORS[path].equation in page
    assert "Model assumptions" in page
    response = studio_client.get("/studio/api/v1/guided" + path)
    assert response.status_code == 200
    result = response.json
    assert result["figures"][0]["data"] and result["detail"]["data"]
    assert result["csv"] and result["code"]
    advanced = urlsplit(result["advanced"])
    assert read_simulation(advanced.query, advanced.path)
    assert "workspace.js" in studio_client.get(result["advanced"]).text


def test_studio_examples_and_aliases(studio_client):
    """Resolve the gallery links and prefixed bookmarks to Studio."""
    gallery = studio_client.get("/examples").text
    for item in EXAMPLES:
        url = example_link(item)
        assert url in gallery
        for address in (url, "/studio" + url):
            assert "workspace.js" in studio_client.get(address).text


def test_admin_activity_requires_a_live_session(studio_client, monkeypatch):
    """Protect private data even while browser updates are paused."""
    monkeypatch.setenv("PYMIESIMX_ADMIN_TOKEN", "studio-test")
    endpoint = "/studio/api/v1/activity"
    assert studio_client.get("/admin").location == "/admin/login"
    assert studio_client.get(endpoint).status_code == 401
    assert studio_client.post("/admin/login", data={"token": "studio-test"}).status_code == 303
    assert "activity.js" in studio_client.get("/admin").text
    activity = studio_client.get(endpoint + "?period=week")
    assert activity.status_code == 200 and activity.cache_control.no_store
    assert len(activity.json["plots"]) == 2
    assert studio_client.get(endpoint + "?paused=true").status_code == 204
    studio_client.post("/admin/logout")
    assert studio_client.get(endpoint + "?paused=true").status_code == 401
