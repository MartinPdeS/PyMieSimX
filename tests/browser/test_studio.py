"""Exercise the production Studio routes, interaction and exports in Chrome."""

import json
from io import StringIO
from threading import Thread
import pandas as pd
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
    exported = download.value.path().read_text()
    assert len(exported.splitlines()) > 1
    if requests[0]["controls"].get("single-representation") in {"nearfields", "spf"}:
        # Compare all browser-exported samples, including the grid orientation,
        # with the original API response for this exact setup.
        original = page.request.post("/studio/api/v1/run", data=requests[0]).json()["csv"]
        pd.testing.assert_frame_equal(
            pd.read_csv(StringIO(exported), float_precision="round_trip"),
            pd.read_csv(StringIO(original), float_precision="round_trip"),
            check_exact=True, check_dtype=False,
        )


def test_preview_and_slice(page):
    """Keep the grid and camera aligned and limit the slice to near fields."""
    page.goto("/single")
    expect(page.locator("#csv")).to_be_enabled()
    floor = page.locator(".analysis-floor")
    canvas = page.locator("#optical-view canvas")
    expect(floor).to_be_visible()
    assert floor.bounding_box() == page.locator("#plot").bounding_box()
    assert floor.bounding_box()["y"] == canvas.bounding_box()["y"]
    surface = page.locator(".field-surface")
    initial = surface.get_attribute("data-eye")
    canvas.hover()
    page.mouse.down()
    page.mouse.move(640, 450, steps=6)
    page.mouse.up()
    expect(surface).not_to_have_attribute("data-eye", initial)
    page.locator("#camera").click()
    expect(surface).to_have_attribute("data-eye", initial)
    page.locator("#plot > svg").hover()
    page.mouse.down()
    page.mouse.move(940, 510, steps=4)
    page.mouse.up()
    expect(surface).not_to_have_attribute("data-eye", initial)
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
    options.get_by_label("Font size").press("Tab")
    expect(page.locator("#status")).to_have_text("Plot updated")
    expect(page.locator("#csv")).to_be_enabled(timeout=20000)
    expect(page.locator(".analysis-floor")).to_be_hidden()
    expect(plot.locator(".scene-axes")).to_be_visible()
    expect(plot.locator(".color-scale")).to_have_attribute("font-size", "22")
    options.get_by_label("Color scale").uncheck()
    options.get_by_label("Grid").check()
    page.locator("#run").click()
    expect(page.locator("#csv")).to_be_enabled(timeout=20000)
    expect(page.locator(".analysis-floor")).to_be_visible()
    expect(plot.locator(".color-scale")).to_have_count(0)
    options.get_by_label("Projection").select_option("2d")
    expect(options.get_by_label("Axes")).to_have_count(0)
    page.locator("#run").click()
    expect(page.locator("#csv")).to_be_enabled(timeout=20000)
    expect(plot.locator(".color-scale")).to_have_count(0)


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
    plot = page.locator("#plot")
    expect(plot).to_have_attribute("data-kind", "scatter")
    expect(plot.locator(".series-line").first).to_have_attribute("stroke-width", "4.5")
    expect(plot.locator(".chart-legend")).to_be_hidden()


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
    expect(plot.locator("[data-panel]")).to_have_attribute("data-x-scale", "log")
    expect(plot.locator(".chart-grid")).to_have_count(0)
    expect(plot.locator(".chart-legend")).to_be_hidden()


def test_native_si_prefixes(page):
    """Use one scale per axis, including squared units, without changing samples."""
    page.goto("/experiment")
    expect(page.locator("#csv")).to_be_enabled(timeout=30000)
    expect(page.locator("#plot .chart-legend")).to_contain_text("diameter = 100 nm")
    labels = page.evaluate("""
        async () => {
            const { renderChart, displayScale } = await import("/studio/static/charts.js");
            const host = document.createElement("div");
            host.style.cssText = "width:640px;height:400px";
            document.body.append(host);
            const x = [1e-6, 2e-6, 3e-6], y = [1e-12, 2e-12, 3e-12];
            await renderChart(host, [{type:"scatter", x, y}], {
                xaxis: {title: {text: "Diameter [meter]"}},
                yaxis: {title: {text: "Csca [meter ** 2]"}}
            });
            return {
                axes: Array.from(host.querySelectorAll("svg text"), node => node.textContent),
                samples: [x[1], y[1]],
                values: [["watt", 2e-9], ["V/m", -2500], ["nm", 1500],
                         ["dimensionless", 3e-6], ["nm^2", 2e6], ["degree", 0],
                         ["dimensionless", 0.5], ["volt ** 2 / meter ** 2", 2e-6]]
                    .map(([unit, v]) => displayScale(unit, Math.abs(v)).read(v, 6))
            };
        }
    """)
    assert "Diameter [µm]" in labels["axes"]
    assert "Csca [µm²]" in labels["axes"]
    assert labels["axes"].count("2") == 2
    assert labels["samples"] == [2e-6, 2e-12]
    assert labels["values"] == ["2 nW", "-2.5 kV/m", "1.5 µm", "3µ", "2 µm²", "0 °", "0.5", "2 mV²/m²"]


def test_native_chart_tools(page):
    """Zoom, inspect, toggle series and export a native scan without Plotly.js."""
    page.goto("/experiment")
    expect(page.locator("#csv")).to_be_enabled(timeout=30000)
    assert page.evaluate("typeof window.Plotly") == "undefined"
    chart = page.locator("#plot")
    line = chart.locator(".series-line").first
    initial = line.get_attribute("d")
    chart.get_by_role("button", name="Zoom in").click()
    expect(line).not_to_have_attribute("d", initial)
    chart.get_by_role("button", name="Reset plot").click()
    expect(line).to_have_attribute("d", initial)
    chart.locator("svg").hover()
    expect(chart.locator(".plot-readout")).to_be_visible()
    legend = chart.locator(".chart-legend button").first
    legend.click()
    expect(chart.locator(".series-line")).to_have_count(1)
    legend.click()
    expect(chart.locator(".series-line")).to_have_count(2)
    for extension, signature in [("SVG", b"<svg"), ("PNG", b"\x89PNG")]:
        with page.expect_download() as downloaded:
            chart.get_by_role("button", name="Download " + extension).click()
        assert downloaded.value.path().read_bytes().startswith(signature)


def test_near_field_profiles_and_raster_export(page):
    """Inspect two perpendicular cuts without submitting another solver job."""
    runs = []
    page.on("request", lambda request: runs.append(request.url) if "/api/v1/run?" in request.url else None)
    page.goto("/examples")
    page.locator("#example-gold-near-field a").click()
    expect(page.locator("#csv")).to_be_enabled(timeout=30000)
    chart = page.locator("#plot")
    chart.get_by_role("button", name="Inspect near-field cross-sections").click()
    expect(page.locator("#results .series-line")).to_have_count(2)
    crosshair = chart.locator(".crosshair")
    initial = crosshair.get_attribute("d")
    chart.locator("svg").click(position={"x": 245, "y": 211})
    expect(crosshair).not_to_have_attribute("d", initial)
    assert len(runs) == 1
    with page.expect_download() as downloaded:
        chart.get_by_role("button", name="Download PNG").click()
    assert downloaded.value.path().read_bytes().startswith(b"\x89PNG")


def test_single_wavelength_recovery(page):
    """Correct an unsupported wavelength and recover from an HTML server error."""
    page.goto("/examples")
    page.locator("#example-bead-angular a").click()
    expect(page.locator("#csv")).to_be_enabled()
    wavelength = page.get_by_label("Wavelength (nm)", exact=True)
    wavelength.fill("233")
    page.locator("#run").click()
    expect(page.locator("#status")).to_contain_text("436.8–1052 nm")
    expect(page.locator("#csv")).to_be_disabled()
    wavelength.fill("633")
    page.route("**/api/v1/run?*", lambda route: route.fulfill(
        status=502, content_type="text/html", body="<!doctype html>Bad gateway"
    ), times=1)
    page.locator("#run").click()
    expect(page.locator("#status")).to_contain_text("HTTP 502")
    page.locator("#run").click()
    expect(page.locator("#status")).to_have_text("Completed")
    expect(page.locator("#csv")).to_be_enabled()


def test_layered_polarization(page):
    """Run a coated particle and transform a circular incident Stokes vector."""
    page.goto("/single")
    expect(page.locator("#csv")).to_be_enabled()
    page.locator("#inputs select").nth(1).select_option("ThreeLayerSphere")
    page.get_by_label("Representation").select_option("mueller_stokes")
    page.get_by_label("Incident Stokes").fill("1,0,0,1")
    page.get_by_label("Normalization").select_option("relative")
    page.locator("#run").click()
    expect(page.locator("#csv")).to_be_enabled()
    expect(page.locator("#plot .series-line")).to_have_count(4)
    expect(page.locator("#status")).to_have_text("Completed")


def test_mueller_and_analyzer_scans(page):
    """Switch between angular and finite-aperture measurements."""
    page.goto("/experiment")
    expect(page.locator("#csv")).to_be_enabled()
    page.locator("#inputs select").nth(1).select_option("ThreeLayerSphereSet")
    page.get_by_role("textbox", name="Wavelength (nm)").fill("530,610")
    page.get_by_label("Response").select_option("angular")
    page.get_by_label("Scattering angle").fill("0:180:7")
    page.locator("#run").click()
    expect(page.locator("#status")).to_contain_text("14 rows")
    page.locator("#inputs select").nth(2).select_option("PhotodiodeSet")
    page.get_by_label("Ordered optics").fill("QWP 45 | P 0:90:3")
    page.get_by_label("Ordered optics").press("Tab")
    page.locator("#add-measure").click()
    page.locator('input[value="coupling"]').check()
    page.locator("#apply-measures").click()
    page.get_by_role("combobox", name="X axis").select_option("optic_2:angle")
    page.locator("#run").click()
    expect(page.locator("#status")).to_contain_text("6 rows")
    expect(page.locator("#csv")).to_be_enabled()
