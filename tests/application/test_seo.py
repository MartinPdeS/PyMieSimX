"""Search metadata is available before JavaScript renders the application."""

from html.parser import HTMLParser
import json
import xml.etree.ElementTree as ET
import pytest
from PyMieSimX.gui.interface import create_studio_app
from PyMieSimX.gui.metadata import PAGE_METADATA


class HeadParser(HTMLParser):
    """Collect titles and descriptions without assuming HTML attribute order."""

    def __init__(self):
        super().__init__()
        self.in_title = False
        self.titles = []
        self.descriptions = []
        self.canonicals = []

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self.in_title = True
        attributes = dict(attrs)
        if tag == "link" and attributes.get("rel") == "canonical":
            self.canonicals.append(attributes.get("href"))
        if tag == "meta" and attributes.get("name") == "description":
            self.descriptions.append(attributes.get("content"))

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.titles.append(data)


@pytest.fixture(scope="module")
def client():
    return create_studio_app().test_client()


@pytest.mark.parametrize("path", PAGE_METADATA)
def test_direct_requests_have_unique_page_metadata(client, path, monkeypatch):
    if path == "/admin":
        monkeypatch.setenv("PYMIESIMX_ADMIN_TOKEN", "metadata-test")
        client.post("/admin/login", data={"token": "metadata-test"})
    response = client.get(path)
    assert response.status_code == 200
    parser = HeadParser()
    parser.feed(response.get_data(as_text=True))
    assert parser.titles == [PAGE_METADATA[path]["title"]]
    assert parser.descriptions == [PAGE_METADATA[path]["description"]]


def test_query_parameters_do_not_leak_into_head_metadata(client):
    response = client.get('/single?input=%22%3E%3Cscript%3Euntrusted%3C/script%3E')
    parser = HeadParser()
    parser.feed(response.get_data(as_text=True))
    assert parser.titles == [PAGE_METADATA["/single"]["title"]]
    assert parser.descriptions == [PAGE_METADATA["/single"]["description"]]



def test_shared_configuration_keeps_existing_page_canonical(client):
    response = client.get("/experiment?simulation=some-configuration")
    parser = HeadParser()
    parser.feed(response.get_data(as_text=True))
    assert parser.canonicals == ["https://pymiesim.onrender.com/experiment"]


def test_crawler_endpoints(client):
    """Only public routes belong in the hosted sitemap."""
    origin = "https://pymiesim.onrender.com"
    assert f"Sitemap: {origin}/sitemap.xml" in client.get("/robots.txt").text
    response = client.get("/sitemap.xml")
    assert response.mimetype == "application/xml"
    locations = ET.fromstring(response.data).findall("{*}url/{*}loc")
    assert sorted(item.text for item in locations) == sorted(origin + path for path in PAGE_METADATA.keys() - {"/admin", "/settings"})


def test_preview_and_structured_data(client):
    """Check the initial HTML before Studio loads."""
    head = client.get("/?simulation=private-input").text.split("</head>")[0]
    assert "private-input" not in head
    assert 'property="og:image"' in head
    assert 'property="og:url" content="https://pymiesim.onrender.com/"' in head
    schema = json.loads(head.split('type="application/ld+json">')[1].split("</script>")[0])
    assert schema["@type"] == "WebApplication"
    assert schema["name"] == "PyMieSim-Studio"


@pytest.mark.parametrize("path", ["/settings", "/unknown"])
def test_non_public_pages(client, path):
    """Keep local settings and fallback responses out of search results."""
    head = client.get(path).text.split("</head>")[0]
    assert 'name="robots" content="noindex"' in head
    assert 'rel="canonical"' not in head
