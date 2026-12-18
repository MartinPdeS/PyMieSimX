"""Exercise the production Studio routes, interaction and exports in Chrome."""

import json
from threading import Thread
import pytest
from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server
from PyMieSimX.gui.examples import EXAMPLES
from PyMieSimX.gui.interface import create_studio_app

pytestmark = pytest.mark.browser


@pytest.fixture(scope="module")
def studio():
    """Run a local Studio server on an ephemeral port with one browser."""
    with make_server("127.0.0.1", 0, create_studio_app(), threaded=True) as server, sync_playwright() as playwright:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            browser = playwright.chromium.launch(channel="chrome", args=["--enable-unsafe-swiftshader"])
            yield browser, f"http://127.0.0.1:{server.server_port}"
            browser.close()
        finally:
            server.shutdown()
            thread.join()


@pytest.fixture
def page(studio):
    """Use a fresh browser context per test and report uncaught exceptions."""
    browser, root = studio
    tab = browser.new_page(base_url=root, viewport={"width": 1440, "height": 960})
    errors = []
    tab.on("pageerror", lambda error: errors.append(str(error)))
    tab.set_default_timeout(15000)
    yield tab
    tab.close()
    assert not errors


@pytest.mark.parametrize("width", [390, 1440])
def test_gallery_filters_and_navigation(page, width):
    """Keep the chosen subset on reload and recover from empty searches."""
    page.set_viewport_size({"width": width, "height": 880})
    page.goto("/")
    expect(page.locator("canvas.is-ready")).to_be_visible()
    page.locator('nav a[href="/examples"]').click()
    cards = page.locator(".example-grid article:visible")
    expect(cards).to_have_count(len(EXAMPLES))
    page.locator('#filters button[data-page="/single"]').click()
    page.get_by_label("Topic", exact=True).select_option("Near fields")
    search = page.get_by_role("searchbox")
    search.fill("gold")
    expect(cards).to_have_count(1)
    page.reload()
    expect(cards).to_have_count(1)
    cards.locator("summary").click()
    expect(cards.locator("dl")).to_contain_text("532 nm")
    page.locator("#theme").click()
    expect(page.locator("body.dark")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    search.fill("nothing matches")
    page.get_by_text("Clear filters").click()
    expect(cards).to_have_count(len(EXAMPLES))
    for section, topic in [("Guided simulations", "/rayleigh-scattering"), ("Resources", "/citation")]:
        page.locator("nav").get_by_text(section).click()
        page.locator(f'.topics a[href="{topic}"]').click()
        expect(page.locator(".topics [aria-current]")).to_have_attribute("href", topic)
        assert page.locator("header").bounding_box()["y"] < page.locator(".topics").bounding_box()["y"]


@pytest.mark.parametrize("item", EXAMPLES, ids=lambda item: item["id"])
def test_open_example(page, item):
    """Run the actual shared setup once and export its numerical result."""
    requests = []
    page.on("request", lambda request: requests.append(request.post_data_json)
            if "/api/v1/run?" in request.url else None)
    page.goto("/examples")
    card = page.locator("#example-" + item["id"])
    card.scroll_into_view_if_needed()
    page.wait_for_function("id => document.querySelector(id + ' img').naturalWidth > 0", arg="#example-" + item["id"])
    card.locator("a").click()
    expect(page.locator("#csv")).to_be_enabled(timeout=30000)
    assert len(requests) == 1
    assert requests[0]["page"] == item["setup"]["page"]
    for key, value in item["setup"]["controls"].items():
        assert requests[0]["controls"][key] == value
    with page.expect_download() as download:
        page.locator("#csv").click()
    assert len(download.value.path().read_text().splitlines()) > 1


def test_preview_and_slice(page):
    """Keep the grid and camera aligned and limit the slice to near fields."""
    page.goto("/single")
    expect(page.locator("#csv")).to_be_enabled()
    floor = page.locator(".analysis-floor")
    canvas = page.locator("#optical-view canvas")
    expect(floor).to_be_visible()
    assert floor.bounding_box() == page.locator("#plot").bounding_box()
    assert floor.bounding_box()["y"] == canvas.bounding_box()["y"]
    initial = page.evaluate("document.querySelector('#plot').layout.scene.camera.eye")
    canvas.hover()
    page.mouse.down()
    page.mouse.move(640, 450, steps=6)
    page.mouse.up()
    page.wait_for_function("initial => document.querySelector('#plot').layout.scene.camera.eye.x !== initial", arg=initial["x"])
    page.locator("#camera").click()
    page.wait_for_function("initial => document.querySelector('#plot').layout.scene.camera.eye.x === initial", arg=initial["x"])
    page.locator("#inputs select").first.select_option("Gaussian")
    expect(canvas).to_have_attribute("role", "img")
    assert "Gaussian" in canvas.get_attribute("aria-label")
    representation = page.locator('#inputs label:has-text("Representation") select')
    for value in ("nearfields", "nearfields_ex", "nearfields_ey", "nearfields_ez"):
        representation.select_option(value)
        assert "z = 0" in canvas.get_attribute("aria-label")
    expect(page.locator("#csv")).to_be_disabled()
    representation.select_option("spf")
    assert "slice" not in canvas.get_attribute("aria-label")


def test_workspace_tools(page):
    """Change measures, rerun and verify editable exports and material access."""
    page.goto("/experiment")
    expect(page.locator("#csv")).to_be_enabled(timeout=30000)
    page.locator("#add-measure").click()
    page.locator("#measure-search").fill("Qext")
    page.locator("#measure-list input:visible").first.check()
    page.locator("#apply-measures").click()
    page.locator("#run").click()
    expect(page.locator("#csv")).to_be_enabled(timeout=30000)
    for button in ("save", "python"):
        with page.expect_download() as result:
            page.locator("#" + button).click()
        text = result.value.path().read_text()
        if button == "save":
            assert "Qext" in json.loads(text)["controls"]["measure-select"]
        else:
            compile(text, "simulation.py", "exec")
    page.locator("#materials").click()
    expect(page.locator("#target")).to_be_visible()
    page.locator("#close").click()


def test_invalid_link_and_edit_recovery(page):
    """Allow a bad shared link to be corrected without losing the setup."""
    page.goto("/population?simulation=invalid")
    expect(page.locator("#status.error")).to_be_visible()
    page.locator("#run").click()
    expect(page.locator("#csv")).to_be_enabled()
    wavelength = page.locator('#inputs label:has-text("Wavelength") input')
    wavelength.fill("-1")
    wavelength.press("Tab")
    expect(page.locator("#csv")).to_be_disabled()
    page.locator("#run").click()
    expect(page.locator("#status.error")).to_be_visible()
    wavelength.fill("633")
    wavelength.press("Tab")
    page.locator("#run").click()
    expect(page.locator("#csv")).to_be_enabled()


def test_projection_and_setup_round_trip(page):
    """Opening a saved setup restores its projection and runs the solver."""
    page.goto("/single")
    expect(page.locator("#csv")).to_be_enabled()
    page.get_by_text("Plot options", exact=True).click()
    projection = page.locator('details:has(summary:text-is("Plot options")) label:has-text("Projection") select')
    projection.select_option("2d")
    page.locator("#run").click()
    expect(page.locator(".analysis-floor")).to_be_hidden()
    expect(page.locator("#csv")).to_be_enabled()
    with page.expect_download() as download:
        page.locator("#save").click()
    projection.select_option("3d")
    page.locator("#file").set_input_files(download.value.path())
    expect(page.locator("#csv")).to_be_enabled()
    expect(projection).to_have_value("2d")


def test_surface_plot_options(page):
    """Apply the surface scale, grid, axes and font to the actual views."""
    page.goto("/single")
    expect(page.locator("#csv")).to_be_enabled(timeout=20000)
    page.get_by_text("Plot options", exact=True).click()
    plot = page.locator("#plot")
    options = page.locator('details:has(summary:text-is("Plot options"))')
    expect(options.get_by_label("Line width")).to_have_count(0)
    options.get_by_label("Grid").uncheck()
    options.get_by_label("Axes").check()
    options.get_by_label("Font size").fill("22")
    page.locator("#run").click()
    expect(page.locator("#csv")).to_be_enabled(timeout=20000)
    expect(page.locator(".analysis-floor")).to_be_hidden()
    assert plot.evaluate("p => p._fullLayout.scene.xaxis.visible")
    assert not plot.evaluate("p => p._fullLayout.scene.xaxis.showgrid")
    assert plot.evaluate("p => p._fullData[0].colorbar.tickfont.size") == 22
    options.get_by_label("Color scale").uncheck()
    options.get_by_label("Grid").check()
    page.locator("#run").click()
    expect(page.locator("#csv")).to_be_enabled(timeout=20000)
    expect(page.locator(".analysis-floor")).to_be_visible()
    assert not plot.evaluate("p => p._fullData[0].showscale")
    options.get_by_label("Projection").select_option("2d")
    expect(options.get_by_label("Axes")).to_have_count(0)
    page.locator("#run").click()
    expect(page.locator("#csv")).to_be_enabled(timeout=20000)
    assert not plot.evaluate("p => p._fullData[0].showscale")


def test_explicit_projection_overrides_saved_polar(page):
    """Switch from the preferred polar projection to Cartesian curves."""
    page.add_init_script("""localStorage.setItem("studio.plot./single", '{"coordinate_system":"polar"}')""")
    page.goto("/single")
    expect(page.locator("#csv")).to_be_enabled(timeout=20000)
    page.get_by_label("Representation").select_option("s1s2")
    page.get_by_text("Plot options", exact=True).click()
    projection = page.get_by_label("Projection")
    expect(projection).to_have_value("polar_1d")
    projection.select_option("2d")
    page.get_by_label("Legend").uncheck()
    page.get_by_label("Line width").fill("4.5")
    page.locator("#run").click()
    expect(page.locator("#csv")).to_be_enabled(timeout=20000)
    assert page.locator("#plot").evaluate("p => [p.data[0].type, p.data[0].line.width, p._fullLayout.showlegend]") == ["scatter", 4.5, False]


def test_parameter_scan_plot_options(page):
    """Explain nonangular fallback and apply scale and legend settings."""
    page.goto("/experiment")
    expect(page.locator("#csv")).to_be_enabled(timeout=30000)
    page.get_by_text("Plot options", exact=True).click()
    options = page.locator('details:has(summary:text-is("Plot options"))')
    options.get_by_label("Projection").select_option("polar")
    options.get_by_label("X scale").select_option("log")
    options.get_by_label("Legend").uncheck()
    options.get_by_label("Grid").uncheck()
    page.locator("#run").click()
    expect(page.locator("#csv")).to_be_enabled(timeout=30000)
    expect(page.locator("#status")).to_contain_text("angular X axis")
    plot = page.locator("#plot")
    assert plot.evaluate("p => p._fullLayout.xaxis.type") == "log"
    assert not plot.evaluate("p => p._fullLayout.xaxis.showgrid")
    expect(plot.locator(".legend")).to_have_count(0)
