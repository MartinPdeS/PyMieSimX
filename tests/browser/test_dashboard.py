"""Small browser-level smoke suite for the critical dashboard workflow."""

import pytest
import numpy as np
import pandas as pd
from pathlib import Path
from io import StringIO
from selenium.webdriver.common.keys import Keys
from selenium.common.exceptions import StaleElementReferenceException
from selenium.webdriver.support.ui import WebDriverWait

from PyMieSimX.gui.interface import create_dash_app
from PyMieSimX.gui.jobs import ExperimentJobManager
from PyMieSimX.gui.pages.experiment import callbacks as experiment_callbacks
from PyMieSimX.gui.seo import PAGE_METADATA


@pytest.fixture(autouse=True)
def isolated_experiment_jobs(dash_duo, monkeypatch):
    """Finish each worker before Dash's runner tears down its server threads."""
    manager = ExperimentJobManager()
    monkeypatch.setattr(experiment_callbacks, "experiment_jobs", manager)
    yield manager
    manager._executor.shutdown(wait=True)


@pytest.mark.parametrize("viewport", [(1440, 1000), (1280, 900), (390, 844), (320, 740)],
                         ids=["desktop", "compact-desktop", "mobile", "small-mobile"])
def test_workspace_cards_and_action_buttons_align_across_pages(dash_duo, viewport):
    dash_duo.driver.set_window_size(*viewport)
    if viewport[0] < 500:
        dash_duo.driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
            "width": viewport[0], "height": viewport[1], "deviceScaleFactor": 1, "mobile": False,
        })
    dash_duo.start_server(create_dash_app())
    for route in ("single", "experiment", "population"):
        dash_duo.driver.get(dash_duo.server_url + "/" + route)
        dash_duo.wait_for_element(".workspace-header")
        dash_duo.wait_for_element(f"#{route}-run-actions")
        summary_tab = "distribution" if route == "population" else "source"
        summary = "Lognormal" if route == "population" else "Plane wave"
        dash_duo.wait_for_text_to_equal(f"#{route}-tab-{summary_tab}-summary", summary)
        geometry = WebDriverWait(dash_duo.driver, 10).until(lambda driver: driver.execute_script(
            "if (document.fonts.status !== 'loaded') return null;"
            "const card = document.querySelector('.workspace-header').getBoundingClientRect();"
            "const setup = document.querySelector('.simulation-setup').getBoundingClientRect();"
            "const tabs = Array.from(document.querySelectorAll('.simulation-setup-tab'));"
            "const buttons = Array.from(document.querySelectorAll('.graph-toolbar .toolbar-button'))"
            ".filter(button => button.getClientRects().length > 0);"
            "return {top: card.top, height: card.height, bottom: card.bottom,"
            "setupTop: setup.top, setupBottom: setup.bottom,"
            "tabs: tabs.map(tab => {const rect = tab.getBoundingClientRect();"
            "return {left: rect.left, right: rect.right, top: rect.top, height: rect.height,"
            "writingMode: getComputedStyle(tab).writingMode, expanded: tab.getAttribute('aria-expanded')};}),"
            "buttons: buttons.map(button => button.getBoundingClientRect().top)};"
        ))
        assert len(geometry["buttons"]) == 1
        assert geometry["bottom"] <= geometry["setupTop"] <= geometry["setupBottom"] <= geometry["buttons"][0]
        assert len(geometry["tabs"]) == (4 if route == "population" else 3)
        assert len({tab["top"] for tab in geometry["tabs"]}) == (2 if route == "population" and viewport[0] <= 760 else 1)
        assert len(dash_duo.find_elements(".bench-sketch")) == len(geometry["tabs"])
        if route == "experiment":
            dash_duo.wait_for_text_to_equal("#experiment-source-detail", "400–1000 nm")
            dash_duo.wait_for_text_to_equal("#experiment-scatterer-detail", "100, 200 nm")
        for tab in geometry["tabs"]:
            assert 0 <= tab["left"] < tab["right"] <= viewport[0]
            assert tab["height"] >= 44
            assert tab["writingMode"] == "horizontal-tb"
            assert tab["expanded"] == "false"
    assert dash_duo.get_logs() == []


def test_setup_summary_tracks_the_selected_source(dash_duo):
    """Keep the live source summary visible after the configuration closes."""
    dash_duo.driver.set_window_size(1440, 1000)
    dash_duo.start_server(create_dash_app())
    dash_duo.driver.get(f"{dash_duo.server_url}/experiment")
    dash_duo.wait_for_text_to_equal("#experiment-tab-source-summary", "Plane wave")
    dash_duo.find_element("#experiment-tab-source").click()
    dash_duo.wait_for_element("#experiment-tab-source[aria-expanded='true']")
    dash_duo.wait_for_element("#source-type")
    controls = dash_duo.find_elements("#source-type, #source-fields .field-input")
    assert len(controls) == 4
    controls_width = controls[0].rect["width"]
    assert all(control.rect["width"] == pytest.approx(controls_width, abs=1) for control in controls)
    assert max(control.rect["y"] for control in controls) - min(control.rect["y"] for control in controls) <= 2
    source = dash_duo.find_element("#source-type")
    source.click()
    _wait_for_aligned_dropdown(dash_duo, control=source)
    source.send_keys(Keys.ESCAPE)
    dash_duo.select_dcc_dropdown("#source-type", "Gaussian")
    dash_duo.wait_for_text_to_equal("#experiment-tab-source-summary", "Gaussian")
    dash_duo.find_element("#experiment-tab-scatterer").click()
    dash_duo.wait_for_element("#experiment-tab-source[aria-expanded='false']")
    dash_duo.wait_for_element("#experiment-tab-scatterer[aria-expanded='true']")
    dash_duo.wait_for_element("#scatterer-type")
    assert not dash_duo.find_element("#experiment-panel-source").is_displayed()
    dash_duo.find_element("#experiment-tab-scatterer").click()
    dash_duo.wait_for_element("#experiment-tab-scatterer[aria-expanded='false']")
    assert dash_duo.find_element("#experiment-tab-source-summary").text == "Gaussian"
    assert dash_duo.get_logs() == []


def _wait_for_aligned_dropdown(dash_duo, *, control):
    """Wait for the option list to match the position and width of its field."""
    WebDriverWait(dash_duo.driver, 10).until(lambda driver: driver.execute_script(
        "const box = arguments[0].getBoundingClientRect();"
        "const menu = [...document.querySelectorAll('.dash-dropdown-content')]"
        ".find(element => element.getBoundingClientRect().height > 2);"
        "if (!menu) return false;"
        "const options = menu.getBoundingClientRect();"
        "return Math.abs(options.left - box.left) <= 1 && "
        "Math.abs(options.width - box.width) <= 1 && "
        "Math.min(Math.abs(options.top - box.bottom), Math.abs(options.bottom - box.top)) <= 8;",
        control,
    ))

@pytest.mark.parametrize("viewport", [(1440, 1000), (390, 844)], ids=["desktop", "mobile"])
def test_other_workspace_dropdowns_align_with_their_fields(dash_duo, viewport):
    dash_duo.driver.set_window_size(*viewport)
    if viewport[0] < 500:
        dash_duo.driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
            "width": viewport[0], "height": viewport[1], "deviceScaleFactor": 1, "mobile": False,
        })
    dash_duo.start_server(create_dash_app())
    dash_duo.driver.get(f"{dash_duo.server_url}/single")
    representation = dash_duo.wait_for_element("#single-representation")
    sampling_box = dash_duo.find_element(".sampling-field .field-input").rect
    assert representation.rect["height"] == pytest.approx(sampling_box["height"], abs=1)
    if viewport[0] > 500:
        assert representation.rect["y"] == pytest.approx(sampling_box["y"], abs=1)
    _scroll_to_clickable(dash_duo, representation).click()
    _wait_for_aligned_dropdown(dash_duo, control=representation)

    dash_duo.driver.get(f"{dash_duo.server_url}/population")
    for section, control_id in (("distribution", "distribution"), ("concentration", "concentration-basis")):
        setup_tab = dash_duo.wait_for_element(f"#population-tab-{section}")
        _scroll_to_clickable(dash_duo, setup_tab).click()
        control = dash_duo.wait_for_element(f"#population-{control_id}")
        _scroll_to_clickable(dash_duo, control).click()
        _wait_for_aligned_dropdown(dash_duo, control=control)
        dash_duo.driver.switch_to.active_element.send_keys(Keys.ESCAPE)


def test_material_mode_keeps_parameter_boxes_aligned(dash_duo):
    """Keep scalar inputs and both material modes on the same baseline."""
    dash_duo.driver.set_window_size(1440, 1000)
    dash_duo.start_server(create_dash_app())
    dash_duo.driver.get(f"{dash_duo.server_url}/experiment")
    dash_duo.wait_for_element("#experiment-tab-scatterer").click()
    dash_duo.wait_for_element("#scatterer-type")
    dash_duo.select_dcc_dropdown("#scatterer-type", "CoreShell")
    dash_duo.wait_for_text_to_equal("#experiment-tab-scatterer-summary", "Core–shell")
    dash_duo.wait_for_element("#scatterer-fields .material-mode-toggle")

    def row_geometry():
        return dash_duo.driver.execute_script(
            "return [...document.querySelectorAll('#scatterer-fields .field-grid > .field-block')]"
            ".map(field => {"
            "const input = [...field.querySelectorAll('.field-input, .material-name-select')]"
            ".find(control => control.getClientRects().length);"
            "const rect = input.getBoundingClientRect();"
            "const toggle = field.querySelector('.material-mode-toggle')?.getBoundingClientRect();"
            "return [rect.top + scrollY, rect.height, rect.width, toggle ? toggle.top + scrollY : null];"
            "});"
        )

    before = row_geometry()
    assert len(before) >= 4
    assert before[0][0] == pytest.approx(before[1][0], abs=1)
    for top, height, width, switch_top in before:
        assert (height, width) == pytest.approx(before[0][1:3], abs=1)
        if switch_top is not None:
            assert switch_top > top + height

    selector = "#scatterer-fields .field-block:nth-child(3)"
    dash_duo.find_element(f"{selector} .material-mode-toggle").click()
    dash_duo.wait_for_element(f"{selector} .material-name-select")
    after = row_geometry()
    for before_field, after_field in zip(before, after):
        assert after_field[:2] == pytest.approx(before_field[:2], abs=1)
    assert dash_duo.get_logs() == []


def test_page_metadata_tracks_navigation_and_direct_visits(dash_duo):
    dash_duo.driver.set_window_size(1440, 1000)
    dash_duo.start_server(create_dash_app())

    def wait_for_metadata(path):
        metadata = PAGE_METADATA[path]
        WebDriverWait(dash_duo.driver, 10).until(
            lambda driver: driver.title == metadata["title"]
            and driver.execute_script(
                'return Array.from(document.head.querySelectorAll(\'meta[name="description"]\'))'
                '.map(element => element.content);'
            ) == [metadata["description"]]
        )

    wait_for_metadata("/")
    for route, label in (("single", "Single Scatterer"), ("experiment", "Parameter Scan")):
        dash_duo.wait_for_text_to_equal(f"#sidebar-link-{route}", label)
        dash_duo.find_element(f"#sidebar-link-{route}").click()
        dash_duo.wait_for_element(".workspace-header")
        wait_for_metadata(f"/{route}")
        dash_duo.driver.refresh()
        dash_duo.wait_for_element(".workspace-header")
        wait_for_metadata(f"/{route}")

    dash_duo.find_element("#sidebar-link-home").click()
    dash_duo.wait_for_text_to_equal("h1", "Light scattering simulation")
    wait_for_metadata("/")


@pytest.mark.parametrize("viewport", [(1440, 1000), (390, 844), (1440, 320)], ids=["desktop", "mobile", "short-desktop"])
def test_sidebar_icons_and_settings_navigation(dash_duo, viewport):
    """Render decorative icons and keep Settings reachable at all viewport sizes."""
    dash_duo.driver.set_window_size(*viewport)
    dash_duo.start_server(create_dash_app())
    settings = dash_duo.wait_for_element("#sidebar-link-settings")
    links = dash_duo.find_elements(".sidebar-nav .sidebar-link")
    assert len(links) == 17
    for link in links:
        icon = link.find_element("css selector", ".sidebar-link-icon")
        assert icon.get_attribute("aria-hidden") == "true"
        assert "data:image/svg+xml" in dash_duo.driver.execute_script(
            "return getComputedStyle(arguments[0]).maskImage;", icon,
        )

    groups = dash_duo.find_elements(".sidebar-nav .sidebar-group")
    assert [group.get_attribute("aria-label") for group in groups] == ["Simulations", "Guided simulations", "Resources"]
    assert [
        [link.text for link in group.find_elements("css selector", ".sidebar-link")]
        for group in (groups[0], groups[2])
    ] == [
        ["Single Scatterer", "Parameter Scan", "Ensemble Optics"],
        ["Examples", "Documentation", "Interactive tutorials", "Citation"],
    ]

    assert dash_duo.find_element(".sidebar-footer > #sidebar-link-settings") == settings
    if viewport == (1440, 1000):
        assert dash_duo.driver.execute_script(
            "const sidebar = document.querySelector('.dashboard-sidebar').getBoundingClientRect();"
            "const footer = document.querySelector('.sidebar-footer').getBoundingClientRect();"
            "return sidebar.bottom - footer.bottom;"
        ) == pytest.approx(16, abs=2)

    settings.click()
    dash_duo.wait_for_text_to_equal(".settings-page h1", "Settings")
    dash_duo.wait_for_contains_class("#sidebar-link-settings", "active")
    assert dash_duo.get_logs() == []


@pytest.mark.parametrize("viewport", [(1440, 1000), (390, 844)], ids=["desktop", "mobile"])
def test_examples_cards_open_all_simulations_and_run_automatically(dash_duo, viewport):
    from PyMieSimX.gui.pages.examples import EXAMPLES
    dash_duo.driver.set_window_size(*viewport)
    dash_duo.start_server(create_dash_app())
    dash_duo.find_element("#sidebar-link-examples").click()
    dash_duo.wait_for_text_to_equal(".examples-page h1", "Examples")
    assert len(dash_duo.find_elements(".example-card")) == len(EXAMPLES)
    columns = dash_duo.driver.execute_script(
        "return getComputedStyle(document.querySelector('.examples-grid')).gridTemplateColumns.split(' ').length"
    )
    assert columns == (5 if viewport[0] == 1440 else 1)
    assert all(value.is_displayed() for value in dash_duo.find_elements(".example-parameters dd"))
    dash_duo.wait_for_contains_class("#sidebar-link-examples", "active")
    WebDriverWait(dash_duo.driver, 10).until(lambda driver: driver.title == PAGE_METADATA["/examples"]["title"])
    assert dash_duo.driver.execute_script("return document.documentElement.scrollWidth <= window.innerWidth;")
    for example in EXAMPLES:
        dash_duo.driver.get(dash_duo.server_url + "/examples")
        link = dash_duo.wait_for_element(f"#example-{example['id']} .example-open")
        dash_duo.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", link)
        WebDriverWait(dash_duo.driver, 10).until(lambda driver: driver.execute_script(
            "if (document.fonts.status !== 'loaded') return false;"
            "const element = arguments[0], rect = element.getBoundingClientRect();"
            "const hit = document.elementFromPoint(rect.left + rect.width / 2, rect.top + rect.height / 2);"
            "return hit === element || element.contains(hit);", link,
        ))
        link.click()
        path = example["setup"]["page"]
        export_id = {"/experiment": "export-csv", "/single": "export-single-csv", "/population": "population-export"}[path]
        WebDriverWait(dash_duo.driver, 30).until(lambda driver: driver.find_element("id", export_id).is_enabled())
        assert dash_duo.driver.current_url.startswith(dash_duo.server_url + path + "?simulation=")
        if path == "/population":
            assert "mu_s" in dash_duo.find_element("#population-results").text
        else:
            graph_id = "result-graph" if path == "/experiment" else "single-graph"
            WebDriverWait(dash_duo.driver, 10).until(lambda driver: driver.execute_script(
                "const graph = document.querySelector('#' + arguments[0] + ' .js-plotly-plot');"
                "return graph && graph.data && graph.data.length > 0;", graph_id,
            ))
    assert dash_duo.get_logs() == []


@pytest.mark.parametrize("viewport", [(1440, 1000), (390, 844)], ids=["desktop", "mobile"])
def test_home_project_actions_inside_banner(dash_duo, viewport):
    dash_duo.driver.set_window_size(*viewport)
    if viewport[0] < 500:
        dash_duo.driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
            "width": viewport[0], "height": viewport[1], "deviceScaleFactor": 1, "mobile": False,
        })
    dash_duo.start_server(create_dash_app())
    support = dash_duo.wait_for_element(".home-page-hero .home-hero-actions #home-support-developer")
    star = dash_duo.wait_for_element(".home-page-hero .home-hero-actions #home-star-repository")
    assert support.is_displayed()
    assert star.is_displayed()
    assert star.find_element("css selector", ".home-support-label").text == "Star on GitHub"
    assert star.get_attribute("href") == "https://github.com/MartinPdeS/PyMieSim"
    assert star.get_attribute("target") == "_blank"
    assert set(star.get_attribute("rel").split()) == {"noopener", "noreferrer"}
    WebDriverWait(dash_duo.driver, 10).until(lambda driver: driver.execute_script(
        "const support = arguments[0].getBoundingClientRect(), star = arguments[1].getBoundingClientRect();"
        "return document.fonts.status === 'loaded' && Math.abs(star.top - support.top) < 1 "
        "&& star.left >= support.right && star.right <= innerWidth;", support, star,
    ))
    links = dash_duo.find_elements(".home-resource-links a")
    assert len(links) == 3
    assert all(link.find_element("css selector", ".home-small-icon").is_displayed() for link in links)


@pytest.mark.parametrize("viewport", [(1440, 1000), (960, 1000)], ids=["desktop", "compact"])
def test_navigation_validation_execution_plot_and_export_controls(dash_duo, viewport):
    # Chrome's default headless window puts Run below the visible compact header.
    dash_duo.driver.set_window_size(*viewport)
    dash_duo.start_server(create_dash_app())
    dash_duo.wait_for_text_to_equal("h1", "Light scattering simulation")
    assert dash_duo.find_elements(".home-metric-value") == []

    def click_control(*, selector):
        _scroll_to_clickable(dash_duo, dash_duo.wait_for_element(selector)).click()

    click_control(selector="#sidebar-link-experiment")
    dash_duo.wait_for_element("#result-graph")
    click_control(selector="#experiment-run-actions")
    WebDriverWait(dash_duo.driver, 30).until(lambda _: dash_duo.find_element("#export-csv").is_enabled())
    dash_duo.find_element("#experiment-run-actions").send_keys(Keys.ESCAPE)
    assert not dash_duo.find_element("#export-csv").is_displayed()
    click_control(selector="#experiment-tab-source")
    dash_duo.wait_for_contains_class("#experiment-right-sidebar", "open")
    field = dash_duo.wait_for_element("#source-fields .field-input")

    input_element = field if field.tag_name == "input" else field.find_element("css selector", "input")
    _scroll_to_clickable(dash_duo, input_element).click()
    input_element.clear()
    input_element.send_keys("-1", Keys.ENTER)
    dash_duo.wait_for_element("#source-fields .field-input-invalid")
    click_control(selector="#experiment-tab-source")
    dash_duo.wait_for_class_to_equal("#experiment-right-sidebar", "simulation-setup-panels")
    click_control(selector="#run-experiment-button")
    dash_duo.wait_for_element("#experiment-run-status .status-banner.error")
    assert "wavelength" in dash_duo.find_element("#experiment-run-status").text

    dash_duo.wait_for_class_to_equal("#experiment-right-sidebar", "simulation-setup-panels")
    click_control(selector="#experiment-tab-source")
    dash_duo.wait_for_contains_class("#experiment-right-sidebar", "open")
    _scroll_to_clickable(dash_duo, input_element).click()
    input_element.clear()
    input_element.send_keys("600:700:3", Keys.ENTER)
    dash_duo.wait_for_no_elements("#source-fields .field-input-invalid")
    click_control(selector="#experiment-tab-source")
    dash_duo.wait_for_class_to_equal("#experiment-right-sidebar", "simulation-setup-panels")
    dash_duo.wait_for_text_to_equal("#experiment-source-detail", "600–700 nm")
    for measure in ("Absorption efficiency (Qabs)", "Extinction efficiency (Qext)"):
        measure_select = _scroll_to_clickable(dash_duo, dash_duo.find_element("#measure-select"))
        dash_duo.select_dcc_dropdown(measure_select, measure)
        dash_duo.driver.switch_to.active_element.send_keys(Keys.ESCAPE)
        WebDriverWait(dash_duo.driver, 10).until(lambda driver: not any(
            option.is_displayed() for option in driver.find_elements("css selector", "#measure-select [role='option']")
        ))
    click_control(selector="#run-experiment-button")
    dash_duo.wait_for_element("#experiment-run-status .status-banner.success", timeout=30)
    assert "6 result rows" in dash_duo.find_element("#experiment-run-status").text
    assert dash_duo.find_element("#run-experiment-button").is_enabled()
    assert dash_duo.find_element("#export-csv").is_enabled()
    dash_duo.wait_for_element("#result-graph .scatterlayer .trace")
    groups = dash_duo.driver.execute_script("return document.querySelector('#result-graph .js-plotly-plot').data.map(trace => trace.legendgroup)")
    assert set(groups) == {"Qsca", "Qabs", "Qext"}

    click_control(selector="#experiment-tab-source")
    _scroll_to_clickable(dash_duo, input_element).click()
    input_element.clear()
    input_element.send_keys("650", Keys.ENTER)
    click_control(selector="#experiment-tab-source")
    dash_duo.wait_for_class_to_equal("#experiment-right-sidebar", "simulation-setup-panels")
    assert not dash_duo.driver.find_elements("css selector", "#experiment-stale-status")
    assert dash_duo.find_element("#export-csv").is_enabled()
    dash_duo.wait_for_element("#result-graph .scatterlayer .trace")

    click_control(selector="#sidebar-link-single")
    dash_duo.wait_for_element("#single-graph .plotly")
    assert not dash_duo.find_element("#export-single-csv").is_displayed()


@pytest.mark.parametrize("representation, projection, columns, row_count", [
    ("S1 / S2 amplitudes", None, ["series", "x", "value"], 48),
    ("Stokes I intensity", "2D heatmap", ["series", "x", "y", "value"], 576),
    ("Stokes I intensity", "3D radial surface", ["series", "x", "y", "z", "value"], 576),
])
def test_particle_explorer_downloads_csv(dash_duo, representation, projection, columns, row_count):
    dash_duo.driver.set_window_size(1440, 1000)
    dash_duo.start_server(create_dash_app())
    dash_duo.find_element("#sidebar-link-single").click()
    dash_duo.wait_for_element("#single-run-actions")
    WebDriverWait(dash_duo.driver, 30).until(lambda _: dash_duo.find_element("#export-single-csv").is_enabled())
    dash_duo.select_dcc_dropdown("#single-representation", representation)
    if projection:
        dash_duo.find_element("#single-tab-plot-options").click()
        dash_duo.wait_for_contains_class("#single-right-sidebar", "open")
        dash_duo.select_dcc_dropdown("#single-projection", projection)
        dash_duo.find_element("#single-tab-plot-options").click()
        dash_duo.wait_for_class_to_equal("#single-right-sidebar", "simulation-setup-panels")
    sampling = dash_duo.find_element("#single-sampling")
    sampling.clear()
    sampling.send_keys("24", Keys.ENTER)
    dash_duo.find_element("#run-single-button").click()
    WebDriverWait(dash_duo.driver, 30).until(lambda _: dash_duo.find_element("#export-single-csv").is_enabled())
    _open_run_menu(dash_duo)
    _scroll_to_clickable(dash_duo, dash_duo.find_element("#export-single-csv")).click()
    downloaded = Path(dash_duo.download_path) / "pymiesim_particle_explorer.csv"
    WebDriverWait(dash_duo.driver, 10).until(lambda _: downloaded.exists() and downloaded.stat().st_size > 0)
    frame = pd.read_csv(downloaded)
    assert list(frame.columns) == columns
    assert len(frame) == row_count
    assert np.isfinite(frame[columns[1:]].to_numpy()).all()
    if representation == "S1 / S2 amplitudes":
        assert set(frame.series) == {"|S1|", "|S2|"}
        assert frame.x.min() == pytest.approx(-180)
        assert frame.x.max() == pytest.approx(180)
    elif projection == "2D heatmap":
        assert frame.x.nunique() == 24
        assert frame.y.nunique() == 24
    else:
        assert (frame.value >= 0).all()
        assert frame.value.nunique() > 1
    assert dash_duo.get_logs() == []


def _scroll_to_clickable(dash_duo, element):
    """Scroll to an element and wait until its center receives pointer events."""
    dash_duo.driver.execute_script("arguments[0].scrollIntoView({block: 'center', behavior: 'instant'})", element)
    WebDriverWait(dash_duo.driver, 10).until(lambda driver: driver.execute_script(
        "const e = arguments[0], r = e.getBoundingClientRect();"
        "const hit = document.elementFromPoint(r.x + r.width/2, r.y + r.height/2);"
        "return r.y >= 0 && r.bottom <= innerHeight && (hit === e || e.contains(hit));", element,
    ))
    return element


def _population_control(dash_duo, selector):
    """Open the matching setup panel and wait for real hit testing before interaction."""
    if selector in {"#population-compute", "#population-export"}:
        active_tabs = dash_duo.find_elements(".population-page .simulation-setup-tab[aria-expanded='true']")
        if active_tabs:
            _scroll_to_clickable(dash_duo, active_tabs[0]).click()
            dash_duo.wait_for_class_to_equal("#population-right-sidebar", "simulation-setup-panels")
        if selector == "#population-export":
            _open_run_menu(dash_duo)
    else:
        if selector == "#population-wavelength" or selector.startswith(("#population-material-field", "#population-medium-field")):
            panel = "particle"
        elif selector.startswith("#population-concentration"):
            panel = "concentration"
        else:
            panel = "distribution"
        tab_selector = f"#population-tab-{panel}"
        tab = dash_duo.find_element(tab_selector)
        if tab.get_attribute("aria-expanded") != "true":
            _scroll_to_clickable(dash_duo, tab).click()
            dash_duo.wait_for_element(f"{tab_selector}[aria-expanded='true']")
    return _scroll_to_clickable(dash_duo, dash_duo.find_element(selector))


@pytest.mark.parametrize("viewport", [(1440, 1000), (390, 844)], ids=["desktop", "mobile"])
def test_population_optics_preview_validation_compute_and_export(dash_duo, viewport):
    dash_duo.driver.set_window_size(*viewport)
    dash_duo.driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
        "width": viewport[0], "height": viewport[1], "deviceScaleFactor": 1, "mobile": False,
    })
    assert dash_duo.driver.execute_script("return window.innerWidth") == viewport[0]
    dash_duo.start_server(create_dash_app())
    dash_duo.find_element("#sidebar-link-population").click()
    dash_duo.wait_for_text_to_equal(".population-page h1", "Ensemble optics")
    dash_duo.wait_for_element("#population-preview .barlayer .trace")
    assert dash_duo.find_element("#population-export").get_attribute("disabled")
    assert dash_duo.find_elements("#measure-select") == []
    dash_duo.wait_for_class_to_equal("#population-right-sidebar", "simulation-setup-panels")
    assert not dash_duo.find_element("#population-wavelength").is_displayed()
    assert not dash_duo.find_element("#population-width").is_displayed()
    width = _population_control(dash_duo, "#population-width")
    assert dash_duo.find_element("#population-panel-distribution").is_displayed()
    assert not dash_duo.find_element("#population-panel-particle").is_displayed()
    # The active tab collapses the panel, and reopening preserves the inputs.
    _scroll_to_clickable(dash_duo, dash_duo.find_element("#population-tab-distribution")).click()
    dash_duo.wait_for_class_to_equal("#population-right-sidebar", "simulation-setup-panels")
    assert not width.is_displayed()
    _population_control(dash_duo, "#population-width")
    assert width.get_attribute("value") == "1.2"
    assert dash_duo.find_element("#population-width-label").text == "Geometric standard deviation"
    wavelength = dash_duo.find_element("#population-wavelength")
    _population_control(dash_duo, "#population-wavelength").clear()
    wavelength.send_keys("-1", Keys.TAB)
    _population_control(dash_duo, "#population-compute").click()
    WebDriverWait(dash_duo.driver, 10).until(lambda driver: "Unable to compute" in dash_duo.find_element("#population-status").text)
    assert dash_duo.find_element("#population-compute").is_enabled()
    _population_control(dash_duo, "#population-wavelength").clear()
    wavelength.send_keys("650", Keys.TAB)
    _population_control(dash_duo, "#population-compute").click()
    WebDriverWait(dash_duo.driver, 20).until(lambda driver: "Completed" in dash_duo.find_element("#population-status").text)
    rows = dash_duo.find_elements("#population-results tbody tr")
    assert len(rows) == 18
    table = dash_duo.find_element("#population-results").text
    for property_name in ("mu_s", "mu_a", "mu_ext", "mu_s_prime", "albedo", "g", "mean_Qsca_number", "mean_Qsca_area"):
        assert property_name in table
    assert "mm^-1" in table
    assert dash_duo.find_element("#population-export").is_enabled()
    _population_control(dash_duo, "#population-export").click()
    download = Path(dash_duo.download_path) / "ensemble-optics.csv"
    WebDriverWait(dash_duo.driver, 10).until(lambda driver: download.exists())
    csv_text = download.read_text()
    exported = pd.read_csv(StringIO(csv_text.split("\n\n")[0]))
    assert len(exported) == 18
    assert exported.loc[0, "parameter"] == "mu_s"
    assert exported.loc[0, "unit"] == "mm^-1"
    assert "diameter_nm,number_fraction" in csv_text
    assert dash_duo.find_element("#population-compute").is_enabled()
    _population_control(dash_duo, "#population-distribution")
    dash_duo.select_dcc_dropdown("#population-distribution", "Gaussian (truncated)")
    dash_duo.wait_for_text_to_equal("#population-width-label", "Standard deviation [nm]")
    WebDriverWait(dash_duo.driver, 10).until(lambda driver: dash_duo.find_element("#population-width").get_attribute("value") == "50")
    dash_duo.wait_for_no_elements("#population-results tbody tr")
    assert dash_duo.find_element("#population-export").get_attribute("disabled")
    _population_control(dash_duo, "#population-width").clear()
    width.send_keys("0", Keys.TAB)
    dash_duo.wait_for_text_to_equal("#population-preview-error", "Gaussian standard deviation must be finite and positive.")
    _population_control(dash_duo, "#population-width").clear()
    width.send_keys("50", Keys.TAB)
    dash_duo.wait_for_text_to_equal("#population-preview-error", "")
    _population_control(dash_duo, "#population-concentration-basis")
    dash_duo.select_dcc_dropdown("#population-concentration-basis", "Particle volume fraction")
    dash_duo.wait_for_text_to_equal("#population-concentration-label", "Particle volume fraction [0–1]")
    WebDriverWait(dash_duo.driver, 10).until(lambda driver: dash_duo.find_element("#population-concentration").get_attribute("value") == "0.001")
    _population_control(dash_duo, "#population-compute").click()
    WebDriverWait(dash_duo.driver, 20).until(lambda driver: "Completed" in dash_duo.find_element("#population-status").text)
    assert "volume_fraction" in dash_duo.find_element("#population-results").text
    model_tab = dash_duo.find_element("#population-tab-model")
    _scroll_to_clickable(dash_duo, model_tab).click()
    dash_duo.wait_for_contains_class("#population-right-sidebar", "open")
    assert "independent scattering" in dash_duo.find_element("#population-panel-model").text
    assert not dash_duo.find_element("#population-panel-concentration").is_displayed()
    _scroll_to_clickable(dash_duo, model_tab).click()
    dash_duo.wait_for_class_to_equal("#population-right-sidebar", "simulation-setup-panels")
    assert dash_duo.driver.execute_script("return document.documentElement.scrollWidth <= window.innerWidth")
    assert dash_duo.get_logs() == []


@pytest.mark.parametrize("viewport", [(1440, 1000), (390, 844)], ids=["desktop", "mobile"])
def test_home_ensemble_card_and_scientific_workspace_names(dash_duo, viewport):
    dash_duo.driver.set_window_size(*viewport)
    if viewport[0] < 500:
        dash_duo.driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
            "width": viewport[0], "height": viewport[1], "deviceScaleFactor": 1, "mobile": False,
        })
    dash_duo.start_server(create_dash_app())
    dash_duo.wait_for_text_to_equal("h1", "Light scattering simulation")
    dash_duo.wait_for_element(".home-hero-surface.is-ready")
    explore = dash_duo.find_element(".home-hero-link")
    assert explore.text.startswith("Explore example")
    assert explore.get_attribute("href").endswith("/examples")
    assert dash_duo.find_element(".home-page-hero .home-hero-version strong").text
    for route, title in (("single", "Single Scatterer"), ("experiment", "Parameter Scan"), ("population", "Ensemble Optics")):
        dash_duo.wait_for_text_to_equal(f"#sidebar-link-{route}", title)
        dash_duo.wait_for_text_to_equal(f"#home-workflow-{route} h2", title)
        illustration = dash_duo.find_element(f"#home-workflow-{route} img")
        assert illustration.get_attribute("src").endswith(f"/assets/home-sketch-{route}.webp")
        WebDriverWait(dash_duo.driver, 10).until(lambda driver: illustration.get_property("naturalWidth") > 0)
    card = dash_duo.find_element("#home-workflow-population")
    assert "albedo" in card.text
    assert "concentration" in card.text
    assert card.rect["x"] + card.rect["width"] <= viewport[0]
    assert dash_duo.driver.execute_script("return document.documentElement.scrollWidth <= window.innerWidth")
    cards = dash_duo.find_elements(".home-workflow-tile")
    if viewport[0] > 500:
        assert len({card.rect["y"] for card in cards}) == 1
    else:
        assert len({card.rect["y"] for card in cards}) == 3
    link = card
    assert link.get_attribute("aria-label") == "Open Ensemble Optics"
    assert link.get_attribute("href").endswith("/population")
    dash_duo.driver.execute_script("arguments[0].scrollIntoView({block: 'center', behavior: 'instant'})", link)
    WebDriverWait(dash_duo.driver, 10).until(lambda driver: driver.execute_script(
        "const e = arguments[0], r = e.getBoundingClientRect();"
        "return e.contains(document.elementFromPoint(r.x+r.width/2, r.y+r.height/2));", link,
    ))
    link.click()
    dash_duo.wait_for_element("#population-preview .barlayer .trace")
    dash_duo.wait_for_contains_class("#sidebar-link-population", "active")
    dash_duo.wait_for_text_to_equal(".population-page h1", "Ensemble optics")
    assert dash_duo.get_logs() == []



@pytest.mark.parametrize("viewport", [(1440, 1000), (390, 844)], ids=["desktop", "mobile"])
def test_ensemble_optical_material_toggles_preserve_ri_and_compute_named_materials(dash_duo, viewport):
    from PyMieSimX.gui.material_catalog import material_dropdown_options

    dash_duo.driver.set_window_size(*viewport)
    if viewport[0] < 500:
        dash_duo.driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
            "width": viewport[0], "height": viewport[1], "deviceScaleFactor": 1, "mobile": False,
        })
    dash_duo.start_server(create_dash_app())
    dash_duo.find_element("#sidebar-link-population").click()
    dash_duo.wait_for_element("#population-preview .barlayer .trace")
    for name, ri, replacement in (("material", "1.5+0.01j", "1.6+0.02j"), ("medium", "1.33", "1.34")):
        wrapper = f"#population-{name}-field"
        input_selector = f"{wrapper} input"
        toggle_selector = f"{wrapper} .material-mode-toggle"
        dropdown_selector = f"{wrapper} .material-name-select"
        ri_input = _population_control(dash_duo, input_selector)
        assert ri_input.get_attribute("value") == ri
        assert not dash_duo.find_element(dropdown_selector).is_displayed()
        ri_input.clear()
        ri_input.send_keys(replacement, Keys.TAB)
        _population_control(dash_duo, toggle_selector).click()
        dash_duo.wait_for_contains_class(toggle_selector, "is-material")
        WebDriverWait(dash_duo.driver, 10).until(lambda driver: dash_duo.find_element(dropdown_selector).is_displayed())
        assert not ri_input.is_displayed()
        options = material_dropdown_options(medium=name == "medium")
        # Pick a different value so Dash commits a selection and closes the menu.
        option = next(option for option in options if option["label"].startswith("Water")) if name == "medium" else options[1]
        _population_control(dash_duo, dropdown_selector)
        dash_duo.select_dcc_dropdown(dropdown_selector, option["label"])
        WebDriverWait(dash_duo.driver, 10).until(lambda driver: ri_input.get_attribute("value") == option["value"])
        dash_duo.wait_for_element(f"{dropdown_selector}[aria-expanded='false']")
        assert not dash_duo.find_elements(f"{wrapper} .field-input-invalid")
        _population_control(dash_duo, toggle_selector).click()
        dash_duo.wait_for_contains_class(toggle_selector, "is-index")
        WebDriverWait(dash_duo.driver, 10).until(lambda driver: ri_input.get_attribute("value") == replacement)
        assert ri_input.is_displayed()
        assert not dash_duo.find_element(dropdown_selector).is_displayed()
        _population_control(dash_duo, toggle_selector).click()
        dash_duo.wait_for_contains_class(toggle_selector, "is-material")
        WebDriverWait(dash_duo.driver, 10).until(lambda driver: ri_input.get_attribute("value") == option["value"])
    _population_control(dash_duo, "#population-compute").click()
    WebDriverWait(dash_duo.driver, 20).until(lambda driver: "Completed" in dash_duo.find_element("#population-status").text)
    rows = dash_duo.find_elements("#population-results tbody tr")
    assert len(rows) == 18
    assert float(rows[0].find_elements("css selector", "td")[1].text) > 0
    assert dash_duo.find_element("#population-export").is_enabled()
    # Returning to RI after a named-material run invalidates results and restores the typed index.
    _population_control(dash_duo, "#population-material-field .material-mode-toggle").click()
    WebDriverWait(dash_duo.driver, 10).until(lambda driver: dash_duo.find_element("#population-material-field input").get_attribute("value") == "1.6+0.02j")
    dash_duo.wait_for_no_elements("#population-results tbody tr")
    assert dash_duo.find_element("#population-export").get_attribute("disabled")
    assert dash_duo.get_logs() == []


def _shared_url(dash_duo, path, controls, plot_settings=None):
    from urllib.parse import urlencode
    from PyMieSimX.gui.sharing import encode_simulation
    token = encode_simulation({"v": 1, "page": path, "controls": controls, "plot_settings": plot_settings or {}})
    return dash_duo.server_url + path + "?" + urlencode({"simulation": token})


def _shared_field_id(section, name):
    from PyMieSimX.gui.sharing import control_key
    return control_key({"kind": "field", "section": section, "name": name})


def _open_run_menu(dash_duo):
    """Expose the current workspace’s copy and export actions."""
    trigger = dash_duo.wait_for_element(".bench-run-menu > summary")
    if not dash_duo.find_element("#simulation-clipboard").is_displayed():
        _scroll_to_clickable(dash_duo, trigger).click()
    return trigger


def _copy_shared_link(dash_duo):
    dash_duo.driver.execute_cdp_cmd("Browser.grantPermissions", {
        "origin": dash_duo.server_url, "permissions": ["clipboardReadWrite", "clipboardSanitizedWrite"],
    })
    dash_duo.driver.execute_async_script(
        "const done = arguments[0], clipboard = navigator.clipboard || window.simulationTestClipboard;"
        "clipboard.writeText('').then(() => done(true), error => done(String(error)));"
    )
    action_menu = _open_run_menu(dash_duo)
    clipboard = dash_duo.find_element("#simulation-clipboard")
    dash_duo.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", clipboard)
    WebDriverWait(dash_duo.driver, 10).until(lambda driver: driver.execute_script(
        "const element = arguments[0], rect = element.getBoundingClientRect();"
        "const hit = document.elementFromPoint(rect.left + rect.width / 2, rect.top + rect.height / 2);"
        "return hit === element || element.contains(hit);", clipboard,
    ))
    initial_width = clipboard.rect["width"]
    clipboard.click()
    dash_duo.wait_for_text_to_equal("#simulation-clipboard", "✓ Copied")
    dash_duo.wait_for_contains_class("#simulation-clipboard", "simulation-copy-success")
    assert clipboard.rect["width"] == pytest.approx(initial_width, abs=1)
    def copied_link(driver):
        value = driver.execute_async_script(
            "const done = arguments[0], clipboard = navigator.clipboard || window.simulationTestClipboard;"
            "clipboard.readText().then(done, error => done(String(error)));"
        )
        return value if value.startswith(dash_duo.server_url + "/") and "?simulation=" in value else False
    link = WebDriverWait(dash_duo.driver, 10).until(copied_link)
    assert link.startswith(dash_duo.server_url + "/")
    assert "?simulation=" in link
    assert not dash_duo.driver.find_elements("css selector", "#simulation-share-link")
    assert not dash_duo.driver.find_elements("css selector", "#simulation-share-feedback, #simulation-link-fallback")
    dash_duo.wait_for_text_to_equal("#simulation-clipboard", "Copy link")
    action_menu.send_keys(Keys.ESCAPE)
    return link


@pytest.mark.parametrize("viewport", [(1440, 1000), (390, 844)], ids=["desktop", "mobile"])
def test_shared_sweep_restores_saved_inputs_and_runs_once(dash_duo, viewport, isolated_experiment_jobs, monkeypatch):
    from urllib.parse import urlsplit
    from PyMieSimX.gui.sharing import read_simulation
    dash_duo.driver.set_window_size(*viewport)
    submitted = []
    original_submit = isolated_experiment_jobs.submit

    def record_submit(*, request):
        submitted.append(request)
        return original_submit(request=request)

    monkeypatch.setattr(isolated_experiment_jobs, "submit", record_submit)
    dash_duo.start_server(create_dash_app())
    controls = {
        "source-type": "PlaneWaveSet", "scatterer-type": "SphereSet", "detector-type": "None",
        "measure-select": ["Qsca", "Qext"], "x-axis-select": "diameter",
        _shared_field_id("source", "wavelength"): "600:700:3",
        _shared_field_id("scatterer", "diameter"): "80,120",
        _shared_field_id("scatterer", "material"): "main/SiO2/Malitson",
        "plot-experiment-font-size": 22, "plot-experiment-grid": False,
    }
    link = _shared_url(dash_duo, "/experiment", controls, {"font_size": 22, "show_grid": False, "template": "plotly_dark"})
    dash_duo.driver.get(link)
    WebDriverWait(dash_duo.driver, 30).until(lambda _: dash_duo.find_element("#export-csv").is_enabled())
    assert not dash_duo.driver.find_elements("css selector", ".simulation-link-notice")
    WebDriverWait(dash_duo.driver, 10).until(lambda driver: "diameter" in dash_duo.find_element("#x-axis-select").text)
    _scroll_to_clickable(dash_duo, dash_duo.find_element("#measure-select")).click()
    dash_duo.wait_for_element(".dash-dropdown-option[aria-selected=true]")
    selected = dash_duo.find_elements(".dash-dropdown-option[aria-selected=true]")
    assert {option.text for option in selected} == {"Scattering efficiency (Qsca)", "Extinction efficiency (Qext)"}
    dash_duo.driver.switch_to.active_element.send_keys(Keys.ESCAPE)
    assert len(submitted) == 1
    request = submitted[0]
    np.testing.assert_allclose(request.source_set.wavelength.to("nanometer").magnitude, [600, 650, 700])
    np.testing.assert_allclose(request.scatterer_set.diameter.to("nanometer").magnitude, [80, 120])
    assert request.measures == ("Qsca", "Qext")
    copied_link = _copy_shared_link(dash_duo)
    restored = read_simulation(urlsplit(copied_link).query, "/experiment")
    assert restored["controls"].items() >= controls.items()
    assert restored["plot_settings"]["template"] == "plotly_dark"
    # Save a conflicting ordinary-session preference, then reopen the link.
    dash_duo.driver.get(dash_duo.server_url + "/experiment")
    dash_duo.wait_for_element("#experiment-tab-source").click()
    dash_duo.wait_for_contains_class("#experiment-right-sidebar", "open")
    field = dash_duo.driver.find_element("xpath", "//input[@id='" + _shared_field_id("source", "wavelength") + "']")
    field.clear()
    field.send_keys("777", Keys.TAB)
    WebDriverWait(dash_duo.driver, 10).until(lambda driver: field.get_attribute("value") == "777")
    dash_duo.driver.get(copied_link)
    dash_duo.wait_for_element("#experiment-run-actions")
    copied_again = _copy_shared_link(dash_duo)
    again = read_simulation(urlsplit(copied_again).query, "/experiment")
    assert again["controls"][_shared_field_id("source", "wavelength")] == "600:700:3"
    assert again["controls"]["measure-select"] == ["Qsca", "Qext"]
    assert dash_duo.driver.execute_script("return document.documentElement.scrollWidth <= window.innerWidth")
    WebDriverWait(dash_duo.driver, 30).until(lambda _: dash_duo.find_element("#export-csv").is_enabled())
    assert len(submitted) == 2
    assert dash_duo.get_logs() == []


def test_shared_single_setup_runs_once_with_restored_projection_and_remains_editable(dash_duo, monkeypatch):
    from urllib.parse import urlsplit
    from PyMieSimX.gui.sharing import read_simulation
    dash_duo.driver.set_window_size(1440, 1000)
    from PyMieSimX.gui import callbacks
    runs = []
    original_run = callbacks.execute_single_callback

    def record_run(**kwargs):
        runs.append(kwargs)
        return original_run(**kwargs)

    monkeypatch.setattr(callbacks, "execute_single_callback", record_run)
    dash_duo.start_server(create_dash_app())
    controls = {"single-source-type": "PlaneWave", "single-scatterer-type": "Sphere",
                "single-representation": "s1s2", "single-projection": "polar_1d", "single-sampling": "24",
                _shared_field_id("single-scatterer", "diameter"): "180",
                _shared_field_id("single-scatterer", "material"): "1.47+0.02j",
                "plot-single-font-size": 21, "plot-single-grid": False}
    dash_duo.driver.get(_shared_url(dash_duo, "/single", controls, {"font_size": 21, "show_grid": False}))
    WebDriverWait(dash_duo.driver, 30).until(lambda _: dash_duo.find_element("#export-single-csv").is_enabled())
    assert not dash_duo.driver.find_elements("css selector", ".simulation-link-notice")
    assert len(runs) == 1
    assert runs[0]["projection"] == "polar_1d"
    assert runs[0]["sampling"] == "24"
    assert "180" in runs[0]["scatterer_values"]
    copied = read_simulation(urlsplit(_copy_shared_link(dash_duo)).query, "/single")
    assert copied["controls"].items() >= controls.items()
    dash_duo.find_element("#single-tab-plot-options").click()
    dash_duo.wait_for_contains_class("#single-right-sidebar", "open")
    font = dash_duo.find_element("#plot-single-font-size")
    font.clear()
    font.send_keys("25", Keys.TAB)
    dash_duo.select_dcc_dropdown("#single-projection", "2D plot")
    WebDriverWait(dash_duo.driver, 10, ignored_exceptions=(StaleElementReferenceException,)).until(
        lambda _: dash_duo.find_element("#plot-single-font-size").get_attribute("value") == "25"
    )
    dash_duo.find_element("#single-tab-plot-options").click()
    dash_duo.wait_for_class_to_equal("#single-right-sidebar", "simulation-setup-panels")
    assert len(runs) == 1
    dash_duo.find_element("#run-single-button").click()
    WebDriverWait(dash_duo.driver, 30).until(lambda _: len(runs) == 2 and dash_duo.find_element("#run-single-button").is_enabled())
    assert dash_duo.find_element("#export-single-csv").is_enabled()
    assert len(runs) == 2
    assert dash_duo.get_logs() == []


def test_shared_population_runs_with_restored_values_and_invalid_link_recovers(dash_duo, monkeypatch):
    from urllib.parse import urlsplit
    from PyMieSimX.gui.sharing import read_simulation
    dash_duo.driver.set_window_size(1440, 1000)
    from PyMieSimX.gui.pages import population
    runs = []
    original_compute = population.compute_population_optics

    def record_compute(**kwargs):
        runs.append(kwargs)
        return original_compute(**kwargs)

    monkeypatch.setattr(population, "compute_population_optics", record_compute)
    dash_duo.start_server(create_dash_app())
    controls = {"population-distribution": "gaussian", "population-width": "37",
                "population-diameter": "210", "population-concentration-basis": "volume",
                "population-concentration": "0.0023"}
    dash_duo.driver.get(_shared_url(dash_duo, "/population", controls))
    dash_duo.wait_for_text_to_equal("#population-status", "Completed. All population properties are shown below.")
    assert not dash_duo.driver.find_elements("css selector", ".simulation-link-notice")
    copied = read_simulation(urlsplit(_copy_shared_link(dash_duo)).query, "/population")
    assert copied["controls"].items() >= controls.items()
    assert dash_duo.find_element("#population-export").is_enabled()
    assert len(runs) == 1
    assert runs[0]["width"] == "37"
    assert runs[0]["concentration"] == "0.0023"
    dash_duo.driver.get(dash_duo.server_url + "/experiment?simulation=broken")
    dash_duo.wait_for_element(".simulation-link-notice")
    assert "could not be read" in dash_duo.find_element(".simulation-link-notice").text
    assert dash_duo.find_element("#run-experiment-button").is_enabled()
    assert dash_duo.get_logs() == []


def test_simulation_link_available_without_clipboard_api(dash_duo):
    from urllib.parse import urlsplit
    from PyMieSimX.gui.sharing import read_simulation
    dash_duo.driver.set_window_size(1440, 1000)
    dash_duo.driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
        "source": "window.simulationTestClipboard = navigator.clipboard; Object.defineProperty(navigator, 'clipboard', {value: undefined});",
    })
    dash_duo.start_server(create_dash_app())
    dash_duo.find_element("#sidebar-link-single").click()
    link = _copy_shared_link(dash_duo)
    assert read_simulation(urlsplit(link).query, "/single")["page"] == "/single"
    WebDriverWait(dash_duo.driver, 30).until(lambda _: dash_duo.find_element("#export-single-csv").is_enabled())
    assert dash_duo.get_logs() == []


def test_copy_button_reports_failure_without_showing_a_card(dash_duo):
    dash_duo.driver.set_window_size(1440, 1000)
    dash_duo.driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
        "source": "Object.defineProperty(navigator, 'clipboard', {value: {writeText: () => Promise.reject(new Error('denied'))}});"
                  "document.execCommand = () => false;",
    })
    dash_duo.start_server(create_dash_app())
    dash_duo.find_element("#sidebar-link-single").click()
    _open_run_menu(dash_duo)
    button = dash_duo.wait_for_element("#simulation-clipboard")
    button.click()
    dash_duo.wait_for_text_to_equal("#simulation-clipboard", "Unable to copy")
    dash_duo.wait_for_contains_class("#simulation-clipboard", "simulation-copy-error")
    assert not dash_duo.find_elements("#simulation-share-feedback, #simulation-share-link")
    dash_duo.wait_for_text_to_equal("#simulation-clipboard", "Copy link")
    assert dash_duo.get_logs() == []


def test_shared_auto_run_validation_error_recovers_without_repeating(dash_duo, isolated_experiment_jobs):
    dash_duo.driver.set_window_size(1440, 1000)
    dash_duo.start_server(create_dash_app())
    link = _shared_url(dash_duo, "/experiment", {
        "source-type": "PlaneWaveSet", "scatterer-type": "SphereSet", "detector-type": "None",
        "measure-select": ["Qsca"], _shared_field_id("source", "wavelength"): "0",
    })
    dash_duo.driver.get(link)
    dash_duo.wait_for_element("#experiment-run-status .status-banner.error")
    assert "wavelength" in dash_duo.find_element("#experiment-run-status").text
    assert dash_duo.find_element("#run-experiment-button").is_enabled()
    assert not isolated_experiment_jobs._jobs
    dash_duo.find_element("#experiment-tab-source").click()
    dash_duo.wait_for_contains_class("#experiment-right-sidebar", "open")
    field = dash_duo.driver.find_element("xpath", "//input[@id='" + _shared_field_id("source", "wavelength") + "']")
    field.clear()
    field.send_keys("650", Keys.TAB)
    dash_duo.wait_for_no_elements("#source-fields .field-input-invalid")
    assert not isolated_experiment_jobs._jobs
    dash_duo.find_element("#experiment-tab-source").click()
    dash_duo.wait_for_class_to_equal("#experiment-right-sidebar", "simulation-setup-panels")
    dash_duo.find_element("#run-experiment-button").click()
    WebDriverWait(dash_duo.driver, 30).until(lambda _: dash_duo.find_element("#export-csv").is_enabled())
    assert len(isolated_experiment_jobs._jobs) == 1
    assert dash_duo.get_logs() == []


@pytest.mark.parametrize(
    ("route", "tab", "sidebar", "run", "status"),
    [
        ("single", "single-tab-source", "single-right-sidebar", "run-single-button", "single-graph"),
        ("experiment", "experiment-tab-source", "experiment-right-sidebar", "run-experiment-button", "experiment-run-status"),
        ("population", "population-tab-particle", "population-right-sidebar", "population-compute", "population-status"),
    ],
)
def test_setup_panel_stays_open_on_run_and_closes_on_background(dash_duo, route, tab, sidebar, run, status):
    """Running keeps the configuration open; clicking page background dismisses it."""
    dash_duo.driver.set_window_size(1440, 1000)
    dash_duo.start_server(create_dash_app())
    dash_duo.driver.get(f"{dash_duo.server_url}/{route}")
    dash_duo.wait_for_element(f"#{tab}").click()
    dash_duo.wait_for_contains_class(f"#{sidebar}", "open")
    button_positions = "return [...document.querySelectorAll('.graph-toolbar .toolbar-button')].filter(button => button.getClientRects().length).map(button => button.getBoundingClientRect().left)"
    initial_positions = dash_duo.driver.execute_script(button_positions)
    controls = dash_duo.find_elements(".bench-run-controls button")
    assert [control.get_attribute("id") for control in controls if control.is_displayed()] == [run]
    assert len(initial_positions) == 1
    initial_status = dash_duo.find_element(f"#{status}").text
    dash_duo.find_element(f"#{run}").click()
    WebDriverWait(dash_duo.driver, 30).until(
        lambda driver: driver.find_element("id", status).text != initial_status
    )
    assert "open" in dash_duo.find_element(f"#{sidebar}").get_attribute("class").split()
    WebDriverWait(dash_duo.driver, 30).until(
        lambda driver: driver.find_element("id", run).is_enabled()
    )
    assert dash_duo.driver.execute_script(button_positions) == pytest.approx(initial_positions, abs=1)
    dash_duo.find_element(".workspace-header").click()
    dash_duo.wait_for_class_to_equal(f"#{sidebar}", "simulation-setup-panels")


def test_single_plot_edits_wait_for_run(dash_duo):
    """Keep the rendered surface stable and the plot options open across Run."""
    dash_duo.driver.set_window_size(1440, 1100)
    dash_duo.start_server(create_dash_app())
    dash_duo.driver.get(f"{dash_duo.server_url}/single")
    dash_duo.wait_for_element("#single-representation-card #single-projection")
    dash_duo.find_element("#single-tab-plot-options").click()
    dash_duo.wait_for_element("#plot-single-axes")
    wait = WebDriverWait(dash_duo.driver, 30)
    graph = "const plot = document.querySelector('#single-graph .js-plotly-plot');"
    # Plotly assigns the new data before its asynchronous WebGL draw completes.
    wait.until(lambda driver: driver.execute_script(graph + "return Boolean(plot?.on);"))
    dash_duo.driver.execute_script(graph + """
        window.surfaceReady = false;
        plot.on('plotly_afterplot', () => {
            if (plot.data.length > 1 && plot.layout.scene?.xaxis.visible === false) window.surfaceReady = true;
        });
    """)
    dash_duo.find_element("#run-single-button").click()
    wait.until(lambda driver: driver.execute_script(graph + "return window.surfaceReady && plot.data.length > 1 && plot.layout.scene.xaxis.visible === false;"))
    # WebGL can repaint an unchanged scene on resize. Check every rendered state
    # against the submitted traces, projection geometry, axes and grid settings.
    dash_duo.driver.execute_script(graph + """
        const snapshot = () => JSON.stringify([
            plot.data,
            ...['xaxis', 'yaxis', 'zaxis'].map(key => {
                const axis = plot.layout.scene[key];
                return [axis.visible, axis.showgrid, axis.range];
            })
        ]);
        const submitted = snapshot();
        window.plotUnchanged = () => snapshot() === submitted;
        window.plotUpdates = 0;
        plot.on('plotly_afterplot', () => {
            if (!window.plotUnchanged()) window.plotUpdates++;
        });
    """)
    dash_duo.select_dcc_dropdown("#plot-single-axes", "Show")
    dash_duo.select_dcc_dropdown("#plot-single-grid", "Hide")
    dash_duo.select_dcc_dropdown("#plot-single-source", "Hide")
    dash_duo.select_dcc_dropdown("#single-projection", "3D sphere")
    dash_duo.wait_for_text_to_equal("#plot-single-source", "Hide")
    assert dash_duo.driver.execute_script(graph + "return window.plotUpdates === 0 && window.plotUnchanged() && plot.layout.scene.xaxis.visible === false;")
    dash_duo.find_element("#run-single-button .toolbar-button-icon").click()
    wait.until(lambda driver: driver.execute_script(
        graph + "return plot?.data?.length === 1 && plot.layout.scene.xaxis.visible && !plot.layout.scene.zaxis.showgrid;"
    ))
    assert dash_duo.find_element("#single-panel-plot-options").is_displayed()
    assert dash_duo.get_logs() == []


@pytest.mark.parametrize("width", [1440, 390])
def test_calculator_navigation(dash_duo, width):
    """Check calculation, a changed scan axis, a saved URL and the advanced handoff."""
    dash_duo.driver.set_window_size(width, 950)
    if width == 390:
        dash_duo.driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
            "width": width, "height": 844, "deviceScaleFactor": 1, "mobile": False,
        })
    dash_duo.start_server(create_dash_app())
    wait = WebDriverWait(dash_duo.driver, 25)
    dash_duo.wait_for_text_to_equal("#calculator-menu summary", "Guided simulations")
    dash_duo.find_element("#calculator-menu summary").click()
    icons = dash_duo.find_elements("#calculator-menu .sidebar-link-icon")
    assert len({icon.get_attribute("style") for icon in icons}) == 8
    assert all(icon.is_displayed() for icon in icons)
    dash_duo.wait_for_text_to_equal("#calculator-menu #sidebar-link-studio", "Sphere Explorer")
    _scroll_to_clickable(dash_duo, dash_duo.find_element('a[href="/scattering-efficiency"]')).click()
    dash_duo.wait_for_text_to_equal(".calc-page h1", "Scattering efficiency calculator")
    dash_duo.wait_for_text_to_equal(".calc-graph .xtitle", "Diameter (nm)")
    _scroll_to_clickable(dash_duo, dash_duo.find_element(".guide-detail summary")).click()
    dash_duo.wait_for_text_to_equal(".guide-detail .ytitle", "Cross section (nm²)")
    _scroll_to_clickable(dash_duo, dash_duo.find_element("#calculator-tab-1")).click()
    dash_duo.wait_for_element("#calculator-panel-1 input[name=diameter]")
    dash_duo.wait_for_text_to_equal("#calculator-detail-1", "500 nm")
    axis = _scroll_to_clickable(dash_duo, dash_duo.find_element(".calc-axis .dashboard-dropdown"))
    dash_duo.select_dcc_dropdown(axis, "Wavelength")
    _scroll_to_clickable(dash_duo, dash_duo.find_element(".calc-page .toolbar-button-primary")).click()
    dash_duo.wait_for_text_to_equal(".calc-graph .xtitle", "Vacuum wavelength (nm)")
    _scroll_to_clickable(dash_duo, dash_duo.find_element("#calculator-run-actions")).click()
    export_link = dash_duo.find_element(".calc-actions a[download]")
    assert export_link.get_attribute("href").startswith("data:text/csv")
    assert dash_duo.driver.execute_script(
        "return document.querySelector('.calc-graph .main-svg').getBoundingClientRect().bottom <= arguments[0].getBoundingClientRect().top + 1",
        dash_duo.find_element(".calc-metrics"),
    )
    _scroll_to_clickable(dash_duo, dash_duo.find_element(".calc-share a")).click()
    wait.until(lambda driver: "axis=wavelength" in driver.current_url)
    dash_duo.wait_for_text_to_equal(".calc-graph .xtitle", "Vacuum wavelength (nm)")
    dash_duo.wait_for_text_to_equal(".calc-advanced", "Open in Parameter Scan →")
    _scroll_to_clickable(dash_duo, dash_duo.find_element(".calc-advanced")).click()
    wait.until(lambda driver: driver.find_elements("css selector", "#export-csv:enabled"))
    assert "/experiment?simulation=" in dash_duo.driver.current_url
    assert dash_duo.get_logs() == []

def test_guided_presets(dash_duo):
    """Switch presets on the same page and inspect the resulting comparison."""
    dash_duo.driver.set_window_size(1440, 1000)
    dash_duo.start_server(create_dash_app())
    dash_duo.driver.get(f"{dash_duo.server_url}/mie-scattering-calculator")
    dash_duo.wait_for_element(".guide-finding h3")
    _scroll_to_clickable(dash_duo, dash_duo.find_elements(".guide-trial")[2]).click()
    dash_duo.wait_for_text_to_equal(".guide-finding h3", "The particle is optically invisible")
    _scroll_to_clickable(dash_duo, dash_duo.find_element(".calc-python summary")).click()
    assert "from PyMieSim import" in dash_duo.wait_for_element(".calc-python pre").text
    _scroll_to_clickable(dash_duo, dash_duo.find_element("#calculator-run-actions")).click()
    assert len(dash_duo.find_elements(".calc-actions a[download]")) == 2
    assert dash_duo.get_logs() == []

def test_guided_radial_surfaces(dash_duo):
    """Render a radial surface for each polarization and retain the angular difference."""
    dash_duo.driver.set_window_size(1440, 1000)
    dash_duo.start_server(create_dash_app())
    dash_duo.driver.get(f"{dash_duo.server_url}/phase-function")
    dash_duo.wait_for_element(".guide-maps")
    WebDriverWait(dash_duo.driver, 30).until(lambda driver: driver.execute_script("""
        const plots = Array.from(document.querySelectorAll('.guide-maps .js-plotly-plot'));
        return plots.length === 2 && plots.every(plot =>
            plot.data?.[0]?.type === 'surface' && plot._fullLayout?.scene?._scene
        );
    """))
    _scroll_to_clickable(dash_duo, dash_duo.find_element(".guide-detail summary")).click()
    dash_duo.wait_for_text_to_equal(".guide-detail .xtitle", "Azimuth (°)")
    assert dash_duo.get_logs() == []


def test_studio_numeric_comparison(dash_duo):
    """Compare two sizes and recover from an invalid typed wavelength."""
    dash_duo.driver.set_window_size(1440, 1000)
    dash_duo.start_server(create_dash_app())
    dash_duo.driver.get(dash_duo.server_url + "/studio")
    dash_duo.driver.switch_to.frame(dash_duo.wait_for_element("#sphere-explorer"))
    try:
        dash_duo.wait_for_element("#export:enabled")
        assert len(dash_duo.find_elements("#parameters input[type=number]")) == 5
        dash_duo.find_element("#pin").click()
        diameter = dash_duo.find_element("#diameter")
        diameter.clear()
        diameter.send_keys("780")
        dash_duo.wait_for_element("#export:enabled")
        assert "900 nm" in dash_duo.find_element("#reference").text
        wavelength = dash_duo.find_element("#wave")
        wavelength.clear()
        wavelength.send_keys("561")
        dash_duo.wait_for_element("#export:disabled")
        wavelength.clear()
        wavelength.send_keys("612")
        dash_duo.wait_for_element("#export:enabled")
        assert "612 nm" in dash_duo.find_element("#selected").text
    finally:
        dash_duo.driver.switch_to.default_content()


def test_single_system_preview_after_opening(dash_duo):
    """Expand the live preview independently of the computed result."""
    dash_duo.driver.set_window_size(1440, 1000)
    dash_duo.start_server(create_dash_app())
    dash_duo.driver.get(dash_duo.server_url + "/single")
    dash_duo.wait_for_element("#system-graph .plotly")
    WebDriverWait(dash_duo.driver, 30).until(lambda _: dash_duo.find_element("#export-single-csv").is_enabled())
    dash_duo.find_element("#expand-setup").click()
    dash_duo.wait_for_contains_class("#analysis-grid", "expand-setup")
    assert not dash_duo.find_element("#single-graph").is_displayed()
    dash_duo.find_element("#expand-setup").click()
    dash_duo.wait_for_class_to_equal("#analysis-grid", "analysis-grid")
    assert dash_duo.find_element("#single-graph").is_displayed()


def test_studio_cameras_follow_rotation_and_reset(dash_duo):
    """Keep the optical setup aligned with the three-dimensional result."""
    dash_duo.driver.set_window_size(1440, 960)
    dash_duo.start_server(create_dash_app())
    dash_duo.driver.get(dash_duo.server_url + "/studio/single")
    dash_duo.wait_for_element("#plot.spatial .plot-container")
    dash_duo.wait_for_element("#csv:enabled")
    assert len(dash_duo.find_elements(".orientation")) == 2
    assert dash_duo.find_element(".analysis-floor").is_displayed()
    floor = dash_duo.find_element(".analysis-floor").rect
    assert floor == dash_duo.find_element("#plot").rect
    setup = dash_duo.find_element("#optical-view").rect
    assert (setup["y"], setup["height"]) == (floor["y"], floor["height"])
    assert not dash_duo.find_element("#scale").text
    state = dash_duo.driver.execute_async_script("""
        const done = arguments[0];
        import('/studio/static/optics.js').then(async ({sharedCamera}) => {
            const plot = document.querySelector('#plot');
            const initial = sharedCamera();
            const eye = {x: 1.42, y: 0.67, z: -0.5};
            await Plotly.relayout(plot, {'scene.camera': {...initial, eye}});
            const rotated = sharedCamera();
            document.querySelector('#camera').click();
            requestAnimationFrame(() => done({initial, rotated, reset:plot.layout.scene.camera}));
        });
    """)
    assert state["rotated"]["eye"] == pytest.approx({"x": 1.42, "y": 0.67, "z": -0.5})
    assert state["reset"]["eye"] == pytest.approx(state["initial"]["eye"])


def test_studio_source_schematics(dash_duo):
    """Switch illumination and rotate polarization without rerunning the solver."""
    dash_duo.driver.set_window_size(1440, 960)
    dash_duo.start_server(create_dash_app())
    dash_duo.driver.get(dash_duo.server_url + "/studio/single")
    dash_duo.wait_for_element("#csv:enabled")
    canvas = dash_duo.wait_for_element("#optical-view canvas")
    assert "parallel plane wavefronts" in canvas.get_attribute("aria-label")
    plane = canvas.screenshot_as_png
    dash_duo.find_element("#inputs select option[value='Gaussian']").click()
    dash_duo.wait_for_element("#optical-view canvas[aria-label^='Gaussian envelope']")
    focused = canvas.screenshot_as_png
    assert focused != plane
    angle = dash_duo.driver.find_element("xpath", "//form[@id='inputs']//label[contains(., 'Polarization')]/input")
    angle.clear()
    angle.send_keys("90", Keys.TAB)
    assert canvas.screenshot_as_png != focused
    assert not dash_duo.find_element("#csv").is_enabled()


def test_studio_nearfield_slice(dash_duo):
    """Show the section only while a near-field component is selected."""
    dash_duo.start_server(create_dash_app())
    dash_duo.driver.get(dash_duo.server_url + "/studio/single")
    dash_duo.wait_for_element("#csv:enabled")
    canvas = dash_duo.find_element("#optical-view canvas")
    original = canvas.screenshot_as_png
    for component in ("nearfields", "nearfields_ex", "nearfields_ey", "nearfields_ez"):
        dash_duo.find_element(f"#inputs option[value='{component}']").click()
        assert "z = 0" in canvas.get_attribute("aria-label")
        assert "u = +y, v = −x" in canvas.get_attribute("aria-label")
        assert canvas.screenshot_as_png != original
    dash_duo.find_element("#inputs option[value='spf']").click()
    assert "slice" not in canvas.get_attribute("aria-label")


def test_studio_scan_measure_picker(dash_duo):
    """Select multiple measures by name and keep edits reversible."""
    dash_duo.driver.set_window_size(1440, 960)
    dash_duo.start_server(create_dash_app())
    dash_duo.driver.get(dash_duo.server_url + "/studio/experiment")
    dash_duo.wait_for_element("#csv:enabled")
    dash_duo.find_element("#add-measure").click()
    search = dash_duo.wait_for_element("#measure-search")
    search.send_keys("absorption")
    assert not dash_duo.find_element("#measure-list input[value='Qsca']").is_displayed()
    dash_duo.find_element("#measure-list input[value='Qabs']").click()
    dash_duo.wait_for_text_to_equal("#measure-count", "2 selected")
    dash_duo.find_element("#apply-measures").click()
    dash_duo.find_element("#run").click()
    dash_duo.wait_for_text_to_equal("#title", "Qsca · Qabs")
    dash_duo.wait_for_element("#csv:enabled")
    dash_duo.find_element("[aria-label='Remove Qabs']").click()
    assert len(dash_duo.find_elements("#selected-measures span")) == 1
    dash_duo.find_element("#undo").click()
    assert len(dash_duo.find_elements("#selected-measures span")) == 2
    dash_duo.find_element("#add-measure").click()
    dash_duo.find_element("#measure-list input[value='Qabs']").click()
    dash_duo.find_element("#measure-list input[value='Qsca']").click()
    assert not dash_duo.find_element("#apply-measures").is_enabled()
    dash_duo.find_element("#cancel-measures").click()
    assert len(dash_duo.find_elements("#selected-measures span")) == 2
