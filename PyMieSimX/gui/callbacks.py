"""Dash callback registration for the experiment dashboard."""


import logging
from math import isfinite

from dash import ALL, MATCH, Dash, Input, Output, State, ctx, dcc, html, no_update, set_props

from PyMieSimX.gui.single_service import build_single_setup
from PyMieSimX.gui.layout import THEME_DARK, THEME_LIGHT, build_page_with_footer, render_fields
from PyMieSimX.gui.defaults import DEFAULT_PARTICLE_PLOT_SETTINGS, DEFAULT_SWEEP_PLOT_SETTINGS
from PyMieSimX.gui.calculators import CALCULATORS
from PyMieSimX.gui.pages.calculators import build_calculator, register_calculators
from PyMieSimX.gui.pages.documentation import build_documentation_page
from PyMieSimX.gui.pages.sellmeier import build_sellmeier_page
from PyMieSimX.gui.pages.field_syntax import build_field_syntax_page
from PyMieSimX.gui.pages.citation import build_citation_page
from PyMieSimX.gui.pages.home import build_home_page
from PyMieSimX.gui.pages.examples import build_examples_page
from PyMieSimX.gui.pages.install_local import build_install_local_page
from PyMieSimX.gui.pages.experiment import build_experiment_page
from PyMieSimX.gui.pages.settings import build_settings_page
from PyMieSimX.gui.pages.single import build_single_page
from PyMieSimX.gui.pages.single.sections.representations import projection_options
from PyMieSimX.gui.material_browser import register_material_browser
from PyMieSimX.gui.pages.population import build_population_page, register_population_callbacks
from PyMieSimX.gui.parsing import is_numeric_material_value, parse_numeric_expression
from PyMieSimX.gui.population_service import parse_population_material
from PyMieSimX.gui.schemas import POPULATION_OPTICAL_FIELDS, DETECTOR_FIELDS, SCATTERER_FIELDS, SINGLE_SCATTERER_FIELDS, SINGLE_SOURCE_FIELDS, SOURCE_FIELDS
from PyMieSimX.gui.callback_helpers import (
    execute_single_callback,
    merge_local_plot_values as _merge_local_plot_values,
    pair_ids_with_values as _pair_ids_with_values,
)
from PyMieSimX.gui.pages.experiment.callbacks import register_scan_callbacks
from PyMieSimX.gui.validation import normalize_measures
from PyMieSimX.gui import usage_metrics
from PyMieSimX.gui.sharing import register_sharing_callbacks, read_simulation, shared_setup, shared_plot_settings, restore_controls
from PyMieSimX.gui.admin import (
    activity_values, build_admin_page, build_visit_details, collect_admin_dashboard_data, dashboard_values,
    has_admin_session, record_page_visit,
)
from PyMieSimX.gui.services import (
    available_measures,
    apply_plot_settings,
    build_figure,
    export_result_to_csv,
    export_single_result_to_csv,
    infer_variable_fields,
    _parse_field_value,
    _validate_positive_field,
    _is_angular_unit,
    NEARFIELD_SCATTERER_TYPES,
)


LOGGER = logging.getLogger(__name__)


def _counter(value: object) -> int:
    """Normalize browser counter state without failing on local ``NaN``."""
    try:
        numeric = float(value or 0)
    except (TypeError, ValueError):
        return 0
    return int(numeric) if isfinite(numeric) else 0


def _setup_summary(*, value: str, options: list[dict]) -> str:
    """Return a short label for the selected setup option.

    Parameters
    ----------
    value : str
        Selected option value.
    options : list of dict
        Dropdown labels and values.

    Returns
    -------
    str
        Selected option label, shortened when needed.
    """
    label = next((option["label"] for option in options if option["value"] == value), "")
    return {
        "PlaneWave": "Plane wave",
        "InfiniteCylinder": "Infinite cylinder",
        "CoreShell": "Core–shell",
        "CoherentMode": "Coherent mode",
        "Number concentration": "Number density",
        "Particle volume fraction": "Volume fraction",
    }.get(label, label)


def _length_summary(*, value, prefix: str = "") -> str:
    """Format a nanometre field for a collapsed setup card."""
    if value is None or not str(value).strip():
        return ""
    try:
        values = parse_numeric_expression(value)
    except (TypeError, ValueError, OverflowError):
        return ""
    if ":" in str(value) and len(values) > 1:
        label = f"{values[0]:g}–{values[-1]:g}"
    else:
        label = str(value).strip().replace(",", ", ")
    return f"{prefix}{label} nm"


def _bench_details(source_values, scatterer_values, source_ids, scatterer_ids):
    """Show the current wavelength and particle diameter in nanometres."""
    source = _pair_ids_with_values(source_ids, source_values)
    particle = _pair_ids_with_values(scatterer_ids, scatterer_values)
    diameter = particle.get("diameter")
    if "core_diameter" in particle:
        diameter = particle["core_diameter"]
    return _length_summary(value=source.get("wavelength")), _length_summary(
        value=diameter, prefix="Core " if "core_diameter" in particle else "",
    )

def register_callbacks(app: Dash, default_measure_options: list[str]) -> None:
    """Register all dashboard callbacks."""
    register_population_callbacks(app)
    register_material_browser(app)
    register_calculators(app)
    LOGGER.debug("Registering dashboard callbacks")

    @app.callback(
        Output("theme-link", "href"),
        Output("theme-store", "data"),
        Output("sidebar-logo", "src"),
        Output("theme-label", "children"),
        Input("theme-toggle", "n_clicks"),
        Input("settings-theme-mode", "value", allow_optional=True),
        State("theme-store", "data"),
    )
    def _sync_theme(clicks, selection, stored):
        """Apply the shared session theme even when Settings is unmounted."""
        mode = (stored or {}).get("theme", "light")
        if ctx.triggered_id == "theme-toggle" and clicks:
            mode = "light" if mode == "dark" else "dark"
            if selection is not None:
                set_props("settings-theme-mode", {"value": mode})
        elif selection in {"light", "dark"}:
            mode = selection
        if mode == "dark":
            return THEME_DARK, {"theme": mode}, "/assets/pymiesim-logo-dark.svg", "Light mode"
        return THEME_LIGHT, {"theme": "light"}, "/assets/pymiesim-logo.svg", "Dark mode"

    for tab_id, dropdown_id in (
        ("single-tab-source", "single-source-type"),
        ("single-tab-scatterer", "single-scatterer-type"),
        ("experiment-tab-source", "source-type"),
        ("experiment-tab-scatterer", "scatterer-type"),
        ("experiment-tab-detector", "detector-type"),
        ("population-tab-distribution", "population-distribution"),
        ("population-tab-concentration", "population-concentration-basis"),
    ):
        app.callback(
            Output(f"{tab_id}-summary", "children"),
            inputs={"value": Input(dropdown_id, "value"), "options": State(dropdown_id, "options")},
        )(_setup_summary)

    for route, section_prefix in (("experiment", ""), ("single", "single-")):
        source_fields = {"kind": "field", "section": f"{section_prefix}source", "name": ALL}
        scatterer_fields = {"kind": "field", "section": f"{section_prefix}scatterer", "name": ALL}
        app.callback(
            Output(f"{route}-source-detail", "children"),
            Output(f"{route}-scatterer-detail", "children"),
            Input(source_fields, "value"), Input(scatterer_fields, "value"),
            State(source_fields, "id"), State(scatterer_fields, "id"),
        )(_bench_details)

    def _handle_sidebar_tabs(*, tab_ids: list[str], current_class: str | None, current_active: str | None):
        """Switch panels or collapse the active panel when dismissed."""
        clicked = next((tab_id for tab_id in tab_ids if f"{tab_id}.n_clicks" in ctx.triggered_prop_ids), ctx.triggered_id)
        is_open = "open" in (current_class or "").split()
        new_open = clicked in tab_ids and (clicked != current_active or not is_open)
        new_active = clicked if new_open else current_active
        group_class = "simulation-setup-panels" + (" open" if new_open else "")
        expanded = [new_open and new_active == tab_id for tab_id in tab_ids]
        panel_styles = [{} if visible else {"display": "none"} for visible in expanded]
        return group_class, new_active, *("true" if visible else "false" for visible in expanded), *panel_styles

    calculator_tabs = [f"calculator-tab-{index}" for index in range(3)]

    @app.callback(
        Output("calculator-panels", "className"),
        Output("calculator-active", "data"),
        *[Output(tab, "aria-expanded") for tab in calculator_tabs],
        *[Output(f"calculator-panel-{index}", "style") for index in range(3)],
        *[Input(tab, "n_clicks") for tab in calculator_tabs],
        Input("sidebar-background-click", "data"),
        State("calculator-panels", "className"),
        State("calculator-active", "data"),
        prevent_initial_call=True,
    )
    def _handle_calculator_tabs(_first, _second, _third, _background, current_class, current_active):
        """Toggle calculator panels with the same dismissal rules as custom simulations."""
        return _handle_sidebar_tabs(tab_ids=calculator_tabs, current_class=current_class, current_active=current_active)

    @app.callback(
        Output("single-right-sidebar", "className"),
        Output("single-right-sidebar-active", "data"),
        Output("single-tab-source", "aria-expanded"),
        Output("single-tab-scatterer", "aria-expanded"),
        Output("single-tab-plot-options", "aria-expanded"),
        Output("single-panel-source", "style"),
        Output("single-panel-scatterer", "style"),
        Output("single-panel-plot-options", "style"),
        Input("single-tab-source", "n_clicks"),
        Input("single-tab-scatterer", "n_clicks"),
        Input("single-tab-plot-options", "n_clicks"),
        Input("sidebar-background-click", "data"),
        State("single-right-sidebar", "className"),
        State("single-right-sidebar-active", "data"),
        prevent_initial_call=True,
    )
    def _handle_single_sidebar_tabs(_source_clicks, _scatterer_clicks, _plot_clicks, _background_click, current_class, current_active):
        tab_ids = ["single-tab-source", "single-tab-scatterer", "single-tab-plot-options"]
        return _handle_sidebar_tabs(tab_ids=tab_ids, current_class=current_class, current_active=current_active)

    @app.callback(
        Output("experiment-right-sidebar", "className"),
        Output("experiment-right-sidebar-active", "data"),
        Output("experiment-tab-source", "aria-expanded"),
        Output("experiment-tab-scatterer", "aria-expanded"),
        Output("experiment-tab-detector", "aria-expanded"),
        Output("experiment-panel-source", "style"),
        Output("experiment-panel-scatterer", "style"),
        Output("experiment-panel-detector", "style"),
        Input("experiment-tab-source", "n_clicks"),
        Input("experiment-tab-scatterer", "n_clicks"),
        Input("experiment-tab-detector", "n_clicks"),
        Input("sidebar-background-click", "data"),
        State("experiment-right-sidebar", "className"),
        State("experiment-right-sidebar-active", "data"),
        prevent_initial_call=True,
    )
    def _handle_experiment_sidebar_tabs(_source_clicks, _scatterer_clicks, _detector_clicks, _background_click, current_class, current_active):
        tab_ids = ["experiment-tab-source", "experiment-tab-scatterer", "experiment-tab-detector"]
        return _handle_sidebar_tabs(tab_ids=tab_ids, current_class=current_class, current_active=current_active)


    @app.callback(
        Output("population-right-sidebar", "className"),
        Output("population-right-sidebar-active", "data"),
        *[Output(f"population-tab-{name}", "aria-expanded") for name in ("particle", "distribution", "concentration", "model")],
        *[Output(f"population-panel-{name}", "style") for name in ("particle", "distribution", "concentration", "model")],
        *[Input(f"population-tab-{name}", "n_clicks") for name in ("particle", "distribution", "concentration", "model")],
        Input("sidebar-background-click", "data"),
        State("population-right-sidebar", "className"),
        State("population-right-sidebar-active", "data"),
        prevent_initial_call=True,
    )
    def _handle_population_sidebar_tabs(_particle_clicks, _distribution_clicks, _concentration_clicks, _model_clicks,
                                        _background_click, current_class, current_active):
        tab_ids = [f"population-tab-{name}" for name in ("particle", "distribution", "concentration", "model")]
        return _handle_sidebar_tabs(tab_ids=tab_ids, current_class=current_class, current_active=current_active)


    @app.callback(
        Output("page-content", "children"),
        Output("sidebar-link-home", "className"),
        Output("sidebar-link-experiment", "className"),
        Output("sidebar-link-single", "className"),
        Output("sidebar-link-documentation", "className"),
        Output("sidebar-link-settings", "className"),
        Output("sidebar-link-examples", "className"),
        Output("sidebar-link-population", "className"),
        Output("home-visit-count", "data"),
        Input("url", "pathname"),
        Input("url", "search"),
        State("home-visit-count", "data"),
        State("experiment-run-count", "data"),
        State("single-run-count", "data"),
        State("theme-store", "data"),
        State("plot-settings-store", "data"),
    )
    def _route_pages(pathname: str | None, search: str | None, home_visits: int, experiment_runs: int, single_runs: int, theme_store: dict | None, plot_settings: dict | None):
        """Render only the selected route page inside the persistent shell."""
        route = pathname or "/"
        record_page_visit(route=route)
        try:
            setup = read_simulation(search, route)
            share_message = None
        except ValueError as error:
            setup = None
            share_message = str(error)
        plot_settings = shared_plot_settings(plot_settings, setup)

        def simulation_page(page):
            restore_controls(page, setup, opening=route if not setup and not share_message else None)
            if share_message:
                page.children.insert(0, html.Div(share_message, role="status", className="simulation-link-notice"))
            return build_page_with_footer(page)

        active = {
            "home": "sidebar-link",
            "experiment": "sidebar-link",
            "single": "sidebar-link",
            "documentation": "sidebar-link",
            "settings": "sidebar-link",
            "examples": "sidebar-link",
            "population": "sidebar-link",
        }
        home_visits = _counter(home_visits)
        if route == "/":
            try:
                server_metrics = usage_metrics.record_home_page_visit()
                home_visits = server_metrics.home_page_visit_count
            except Exception:
                LOGGER.exception("Failed to record PyMieSimX home-page visit metric.")
                home_visits = float("nan")
        if route in CALCULATORS:
            page = build_calculator(path=route, search=search)
            return build_page_with_footer(page), *active.values(), home_visits
        if route == "/admin":
            if not has_admin_session():
                return dcc.Location(id="admin-sign-in-redirect", href="/admin/login", refresh=True), *active.values(), home_visits
            admin_page = build_admin_page(theme=(theme_store or {}).get("theme", "light"))
            return build_page_with_footer(admin_page), *(active[key] for key in ("home", "experiment", "single", "documentation", "settings", "examples", "population")), home_visits
        if route == "/examples":
            active["examples"] += " active"
            return build_page_with_footer(build_examples_page()), *(active[key] for key in ("home", "experiment", "single", "documentation", "settings", "examples", "population")), home_visits
        if route == "/documentation":
            active["documentation"] += " active"
            return build_page_with_footer(build_documentation_page()), *(active[key] for key in ("home", "experiment", "single", "documentation", "settings", "examples", "population")), home_visits
        if route == "/citation":
            return build_page_with_footer(build_citation_page()), *(active[key] for key in ("home", "experiment", "single", "documentation", "settings", "examples", "population")), home_visits
        if route == "/documentation/install-local":
            active["documentation"] += " active"
            return build_page_with_footer(build_install_local_page()), *(active[key] for key in ("home", "experiment", "single", "documentation", "settings", "examples", "population")), home_visits
        if route == "/documentation/sellmeier":
            active["documentation"] += " active"
            return build_page_with_footer(build_sellmeier_page()), *(active[key] for key in ("home", "experiment", "single", "documentation", "settings", "examples", "population")), home_visits
        if route == "/documentation/field-syntax":
            active["documentation"] += " active"
            return build_page_with_footer(build_field_syntax_page()), *(active[key] for key in ("home", "experiment", "single", "documentation", "settings", "examples", "population")), home_visits
        if route == "/settings":
            active["settings"] += " active"
            return build_page_with_footer(build_settings_page((theme_store or {}).get("theme", "light"), plot_settings or {})), *(active[key] for key in ("home", "experiment", "single", "documentation", "settings", "examples", "population")), home_visits
        if route.rstrip("/") == "/studio":
            return html.Iframe(src="/studio/static/index.html", title="Sphere Explorer", id="sphere-explorer"), *active.values(), home_visits
        if route == "/single":
            active["single"] += " active"
            particle_settings = (plot_settings or {}).get("particle_explorer", {})
            empty_figure = build_single_empty_figure(particle_settings, (theme_store or {}).get("theme", "light"))
            page = build_single_page(particle_settings, setup, empty_figure=empty_figure)
            return simulation_page(page), *(active[key] for key in ("home", "experiment", "single", "documentation", "settings", "examples", "population")), home_visits
        if route == "/population":
            active["population"] += " active"
            return simulation_page(build_population_page()), *(active[key] for key in ("home", "experiment", "single", "documentation", "settings", "examples", "population")), home_visits
        if route == "/experiment":
            active["experiment"] += " active"
            return simulation_page(build_experiment_page(default_measure_options, plot_settings or {}, setup)), *(active[key] for key in ("home", "experiment", "single", "documentation", "settings", "examples", "population")), home_visits
        active["home"] += " active"
        return build_page_with_footer(build_home_page(home_visits=home_visits)), *(active[key] for key in ("home", "experiment", "single", "documentation", "settings", "examples", "population")), home_visits

    @app.callback(
        Output("admin-session-location", "href"),
        Input("admin-session-check", "n_intervals"),
        Input("admin-refresh-button", "n_clicks"),
        prevent_initial_call=True,
    )
    def _check_admin_session(_intervals, _clicks):
        """Leave the dashboard when access expires, even while updates are paused."""
        return no_update if has_admin_session() else "/admin/login"

    @app.callback(
        Output("admin-home-page-visits", "children"),
        Output("admin-experiment-runs", "children"),
        Output("admin-single-runs", "children"),
        Output("admin-last-updated", "children"),
        Input("admin-refresh-interval", "n_intervals"),
        Input("admin-refresh-button", "n_clicks"),
        prevent_initial_call=False,
    )
    def _refresh_admin_dashboard(_n_intervals: int, _n_clicks: int):
        if not has_admin_session():
            return no_update, no_update, no_update, no_update
        return dashboard_values(collect_admin_dashboard_data())

    @app.callback(
        Output("admin-total-visits", "children"),
        Output("admin-unique-visitors", "children"),
        Output("admin-visits-today", "children"),
        Output("admin-unique-visitors-today", "children"),
        Output("admin-visits-over-time-graph", "figure"),
        Output("admin-page-breakdown-graph", "figure"),
        Output("admin-visit-snapshot", "data"),
        Input("admin-refresh-interval", "n_intervals"),
        Input("admin-refresh-button", "n_clicks"),
        Input("theme-store", "data"),
        Input("admin-period", "value"),
        prevent_initial_call=True,
    )
    def _refresh_admin_activity(_n_intervals: int, _n_clicks: int, theme_store: dict | None, period: str = "all"):
        """Refresh retained visit analytics for authenticated administrators."""
        if not has_admin_session():
            return (no_update,) * 7
        return activity_values(theme=(theme_store or {}).get("theme", "light"), period=period)

    @app.callback(
        Output("admin-visit-details-content", "children"),
        Output("admin-visit-details", "open"),
        Output("admin-recent-visits-table", "active_cell"),
        Input("admin-recent-visits-table", "active_cell"),
        Input("admin-close-visit", "n_clicks"),
        State("admin-recent-visits-table", "data"),
        prevent_initial_call=True,
    )
    def _show_admin_visit_details(active_cell: dict | None, _n_clicks: int | None, rows: list[dict[str, str]]):
        """Resolve the selected visit by ID so sorting preserves its details."""
        if not has_admin_session():
            return no_update, no_update, no_update
        if ctx.triggered_id == "admin-close-visit":
            return no_update, False, None
        if active_cell and active_cell.get("column_id") == "details":
            row_id = active_cell.get("row_id")
            selected = next((row for row in rows if row["id"] == row_id), None)
            if selected is not None:
                return build_visit_details(row=selected), True, None
        return no_update, no_update, no_update

    @app.callback(
        Output("plot-settings-store", "data"),
        Input("settings-particle-font-size", "value", allow_optional=True),
        Input("settings-particle-line-width", "value", allow_optional=True),
        Input("settings-particle-graph-height", "value", allow_optional=True),
        Input("settings-particle-template", "value", allow_optional=True),
        Input("settings-particle-coordinates", "value", allow_optional=True),
        Input("settings-particle-x-scale", "value", allow_optional=True),
        Input("settings-particle-legend", "value", allow_optional=True),
        Input("settings-particle-grid", "value", allow_optional=True),
        Input("settings-particle-log-y", "value", allow_optional=True),
        Input("settings-sweep-font-size", "value", allow_optional=True),
        Input("settings-sweep-line-width", "value", allow_optional=True),
        Input("settings-sweep-graph-height", "value", allow_optional=True),
        Input("settings-sweep-template", "value", allow_optional=True),
        Input("settings-sweep-coordinates", "value", allow_optional=True),
        Input("settings-sweep-x-scale", "value", allow_optional=True),
        Input("settings-sweep-legend", "value", allow_optional=True),
        Input("settings-sweep-grid", "value", allow_optional=True),
        Input("settings-sweep-log-y", "value", allow_optional=True),
        Input("plot-single-x-scale", "value", allow_optional=True),
        Input("plot-single-y-scale", "value", allow_optional=True),
        Input("plot-single-font-size", "value", allow_optional=True),
        Input("plot-single-line-width", "value", allow_optional=True),
        Input("plot-single-legend", "value", allow_optional=True),
        Input("plot-single-grid", "value", allow_optional=True),
        Input("plot-experiment-x-scale", "value", allow_optional=True),
        Input("plot-experiment-y-scale", "value", allow_optional=True),
        Input("plot-experiment-font-size", "value", allow_optional=True),
        Input("plot-experiment-line-width", "value", allow_optional=True),
        Input("plot-experiment-legend", "value", allow_optional=True),
        Input("plot-experiment-grid", "value", allow_optional=True),
        State("plot-settings-store", "data"),
        State("url", "search"),
        State("url", "pathname"),
    )
    def _sync_plot_settings(*values):
        search, path = values[-2:]
        stored_settings = shared_plot_settings(values[-3], shared_setup(search, path))
        particle_values = values[:9]
        sweep_values = values[9:18]
        single_local_values = values[18:24]
        experiment_local_values = values[24:30]

        def merge(defaults, key, settings_values):
            current = {**defaults, **(stored_settings.get(key, {}) if isinstance(stored_settings, dict) else {})}
            names = ("font_size", "line_width", "graph_height", "template", "coordinate_system", "x_scale", "show_legend", "show_grid", "log_y")
            for name, value in zip(names, settings_values):
                if value is not None:
                    current[name] = value
            return current

        def merge_local(current, local_values):
            names = ("x_scale", "log_y", "font_size", "line_width", "show_legend", "show_grid")
            for name, value in zip(names, local_values):
                if value is not None:
                    current[name] = value
            return current

        particle = merge(DEFAULT_PARTICLE_PLOT_SETTINGS, "particle_explorer", particle_values)
        sweep = merge(DEFAULT_SWEEP_PLOT_SETTINGS, "parameter_sweep", sweep_values)
        return {
            "particle_explorer": merge_local(particle, single_local_values),
            "parameter_sweep": merge_local(sweep, experiment_local_values),
        }

    @app.callback(
        Output({"kind": "field", "section": MATCH, "name": ALL}, "className"),
        Output({"kind": "field-error", "section": MATCH, "name": ALL}, "children"),
        Input({"kind": "field", "section": MATCH, "name": ALL}, "value"),
        State({"kind": "field", "section": MATCH, "name": ALL}, "id"),
        State("source-type", "value", allow_optional=True),
        State("scatterer-type", "value", allow_optional=True),
        State("detector-type", "value", allow_optional=True),
        State("single-source-type", "value", allow_optional=True),
        State("single-scatterer-type", "value", allow_optional=True),
    )
    def _validate_fields(values, field_ids, source_type, scatterer_type, detector_type, single_source_type, single_scatterer_type):
        """Mark schema-invalid dynamic inputs and surface an inline error message, without interrupting the form."""
        if not field_ids:
            return [], []

        selected_types = {
            "source": source_type,
            "scatterer": scatterer_type,
            "detector": detector_type,
            "single-source": single_source_type,
            "single-scatterer": single_scatterer_type,
            "population": "Sphere",
        }
        schema_groups = {
            "source": SOURCE_FIELDS,
            "scatterer": SCATTERER_FIELDS,
            "detector": DETECTOR_FIELDS,
            "single-source": SINGLE_SOURCE_FIELDS,
            "single-scatterer": SINGLE_SCATTERER_FIELDS,
            "population": {"Sphere": POPULATION_OPTICAL_FIELDS},
        }

        classes = []
        errors = []
        for field_id, raw_value in zip(field_ids, values):
            section = field_id["section"]
            selected_type = selected_types.get(section)
            field_specs = schema_groups.get(section, {}).get(selected_type, ())
            field = next((spec for spec in field_specs if spec.name == field_id["name"]), None)
            valid = field is not None
            error_message = ""

            if field is not None:
                empty = raw_value is None or str(raw_value).strip() == ""
                valid = field.optional and empty
                if not empty:
                    try:
                        parsed_value = (parse_population_material(raw_value, medium=field.name == "medium")
                                        if section == "population" else _parse_field_value(field.kind, raw_value, field.unit))
                        if field.name in {"wavelength", "optical_power", "numerical_aperture", "amplitude", "diameter", "core_diameter", "shell_thickness", "sampling"}:
                            _validate_positive_field(field.name, parsed_value)
                        valid = True
                    except (TypeError, ValueError, KeyError) as error:
                        valid = False
                        error_message = str(error)
                elif not field.optional:
                    error_message = "A value is required."

            is_detector_default = section == "detector" and field is not None and field.name in {"polarization_filter", "medium"} and (raw_value is None or str(raw_value).strip() in {"", field.default})
            classes.append("field-input field-input-default" if valid and is_detector_default else "field-input" if valid else "field-input field-input-invalid")
            errors.append(error_message)

        return classes, errors

    @app.callback(Output("source-fields", "children"), Input("source-type", "value"), State("url", "search"))
    def _render_source_fields(source_type: str, search: str = ""):
        LOGGER.debug("Rendering source fields for %s", source_type)
        setup = shared_setup(search, "/experiment")
        if setup and setup["controls"].get("source-type") != source_type:
            setup = None
        return restore_controls(render_fields("source", source_type), setup)

    @app.callback(Output("scatterer-fields", "children"), Input("scatterer-type", "value"), State("url", "search"))
    def _render_scatterer_fields(scatterer_type: str, search: str = ""):
        LOGGER.debug("Rendering scatterer fields for %s", scatterer_type)
        setup = shared_setup(search, "/experiment")
        if setup and setup["controls"].get("scatterer-type") != scatterer_type:
            setup = None
        return restore_controls(render_fields("scatterer", scatterer_type), setup)

    @app.callback(Output("detector-fields", "children"), Input("detector-type", "value"), State("url", "search"))
    def _render_detector_fields(detector_type: str, search: str = ""):
        LOGGER.debug("Rendering detector fields for %s", detector_type)
        setup = shared_setup(search, "/experiment")
        if setup and setup["controls"].get("detector-type") != detector_type:
            setup = None
        return restore_controls(render_fields("detector", detector_type), setup)

    @app.callback(Output("single-source-fields", "children"), Input("single-source-type", "value"), State("url", "search"))
    def _render_single_source_fields(source_type: str, search: str = ""):
        setup = shared_setup(search, "/single")
        if setup and setup["controls"].get("single-source-type") != source_type:
            setup = None
        return restore_controls(render_fields("single-source", source_type), setup)

    @app.callback(Output("single-scatterer-fields", "children"), Input("single-scatterer-type", "value"), State("url", "search"))
    def _render_single_scatterer_fields(scatterer_type: str, search: str = ""):
        setup = shared_setup(search, "/single")
        if setup and setup["controls"].get("single-scatterer-type") != scatterer_type:
            setup = None
        return restore_controls(render_fields("single-scatterer", scatterer_type), setup)

    @app.callback(
        Output({"kind": "material-toggle", "section": MATCH, "name": MATCH}, "className"),
        Output({"kind": "material-ri-input-wrapper", "section": MATCH, "name": MATCH}, "style"),
        Output({"kind": "material-dropdown-wrapper", "section": MATCH, "name": MATCH}, "style"),
        Output({"kind": "field", "section": MATCH, "name": MATCH}, "value"),
        Output({"kind": "material-ri-value", "section": MATCH, "name": MATCH}, "data"),
        Input({"kind": "material-toggle", "section": MATCH, "name": MATCH}, "n_clicks"),
        Input({"kind": "material-select", "section": MATCH, "name": MATCH}, "value"),
        State({"kind": "field", "section": MATCH, "name": MATCH}, "value"),
        State({"kind": "material-ri-value", "section": MATCH, "name": MATCH}, "data"),
    )
    def _sync_material_field_mode(
        toggle_clicks: int | None,
        selected_material: str | None,
        current_value: str | None,
        stored_ri_value: str | None,
    ):
        """Toggle between RI text input and named-material dropdown."""
        use_named_material = bool((toggle_clicks or 0) % 2)
        toggle_class = "material-mode-toggle is-material" if use_named_material else "material-mode-toggle is-index"
        ri_style = {"display": "none"} if use_named_material else {}
        dropdown_style = {} if use_named_material else {"display": "none"}
        ri_value = stored_ri_value or "1.4"

        if current_value and is_numeric_material_value(current_value):
            ri_value = current_value

        if use_named_material and selected_material:
            return toggle_class, ri_style, dropdown_style, selected_material, ri_value

        return toggle_class, ri_style, dropdown_style, ri_value, ri_value

    @app.callback(
        Output("measure-select", "options"),
        Output("measure-select", "value"),
        Output("detector-coupling-alert", "style"),
        Input("scatterer-type", "value"),
        Input("detector-type", "value"),
        State("measure-select", "value"),
    )
    def _update_measure_options(scatterer_type: str, detector_type: str, current_measure: str | list[str] | None):
        LOGGER.debug(
            "Updating measure options for scatterer=%s detector=%s current=%s",
            scatterer_type,
            detector_type,
            current_measure,
        )
        measures = available_measures(scatterer_type, detector_type)
        names = {"Qsca": "Scattering efficiency", "Qabs": "Absorption efficiency", "Qext": "Extinction efficiency"}
        options = [
            {"label": f"{names[measure]} ({measure})" if measure in names else measure, "value": measure}
            for measure in measures
        ]
        value = [name for name in normalize_measures(current_measure) if name in measures]
        if not value and current_measure != []:
            value = measures[:1]
        alert_style = {} if detector_type == "None" else {"display": "none"}
        return options, value, alert_style

    @app.callback(
        Output("x-axis-select", "options"),
        Output("x-axis-select", "value"),
        Input("source-type", "value"),
        Input({"kind": "field", "section": "source", "name": ALL}, "value"),
        Input({"kind": "field", "section": "source", "name": ALL}, "id"),
        Input("scatterer-type", "value"),
        Input({"kind": "field", "section": "scatterer", "name": ALL}, "value"),
        Input({"kind": "field", "section": "scatterer", "name": ALL}, "id"),
        Input("detector-type", "value"),
        Input({"kind": "field", "section": "detector", "name": ALL}, "value"),
        Input({"kind": "field", "section": "detector", "name": ALL}, "id"),
        State("x-axis-select", "value"),
        State("url", "search"),
    )
    def _update_x_axis_options(
        source_type: str,
        source_values: list[str],
        source_ids: list[dict[str, str]],
        scatterer_type: str,
        scatterer_values: list[str],
        scatterer_ids: list[dict[str, str]],
        detector_type: str,
        detector_values: list[str],
        detector_ids: list[dict[str, str]],
        current_x_axis: str | None,
        search: str = "",
    ):
        LOGGER.debug(
            "Updating x-axis options from form state source=%s scatterer=%s detector=%s current=%s",
            source_type,
            scatterer_type,
            detector_type,
            current_x_axis,
        )

        variable_fields = infer_variable_fields(
            source_type=source_type,
            source_values=_pair_ids_with_values(source_ids, source_values),
            scatterer_type=scatterer_type,
            scatterer_values=_pair_ids_with_values(scatterer_ids, scatterer_values),
            detector_type=detector_type,
            detector_values=_pair_ids_with_values(detector_ids, detector_values),
        )

        options = [{"label": field_name, "value": field_name} for field_name in variable_fields]
        setup = shared_setup(search, "/experiment")
        if setup:
            desired_axis = setup["controls"].get("x-axis-select")
            complete = (len(source_ids) == len(SOURCE_FIELDS[source_type])
                        and len(scatterer_ids) == len(SCATTERER_FIELDS[scatterer_type])
                        and len(detector_ids) == len(DETECTOR_FIELDS[detector_type]))
            if current_x_axis is None or current_x_axis == desired_axis:
                current_x_axis = desired_axis
                if not complete:
                    return options, current_x_axis
        value = current_x_axis if current_x_axis in variable_fields else (variable_fields[0] if variable_fields else None)
        return options, value

    register_scan_callbacks(app=app)

    @app.callback(
        Output("csv-download", "data"),
        Input("export-csv", "n_clicks"),
        State("experiment-result", "data"),
        State("measure-select", "value"),
        prevent_initial_call=True,
    )
    def _export_csv(n_clicks: int, result: dict | None, measure: str | list[str] | None):
        LOGGER.debug("CSV export requested for measure=%s", measure)

        if not n_clicks:
            LOGGER.debug("Ignoring CSV callback without an explicit button click")
            return no_update

        csv_content = export_result_to_csv(result)

        if not csv_content:
            LOGGER.debug("No CSV exported because result content is empty")
            return no_update

        exported_measures = (result or {}).get("measures") or [(result or {}).get("measure", "result")]
        filename = f"pymiesim_{'_'.join(exported_measures)}.csv"
        LOGGER.debug("CSV export generated filename=%s", filename)
        return dcc.send_string(csv_content, filename)

    @app.callback(
        Output("single-csv-download", "data"),
        Input("export-single-csv", "n_clicks"),
        State("single-result", "data"),
        prevent_initial_call=True,
    )
    def _export_single_csv(n_clicks: int, result: dict | None):
        if not n_clicks:
            return no_update

        csv_content = export_single_result_to_csv(result)
        if not csv_content:
            return no_update

        return dcc.send_string(csv_content, "pymiesim_particle_explorer.csv")

    @app.callback(
        Output("result-graph", "figure"),
        Input("experiment-result", "data"),
        Input("x-axis-select", "value"),
        Input("plot-settings-store", "data"),
        Input("theme-store", "data"),
        Input("plot-experiment-x-scale", "value", allow_optional=True),
        Input("plot-experiment-y-scale", "value", allow_optional=True),
        Input("plot-experiment-font-size", "value", allow_optional=True),
        Input("plot-experiment-line-width", "value", allow_optional=True),
        Input("plot-experiment-legend", "value", allow_optional=True),
        Input("plot-experiment-grid", "value", allow_optional=True),
        Input("plot-experiment-projection", "value", allow_optional=True),
    )
    def _update_outputs(result: dict | None, x_axis: str | None, plot_settings: dict | None, theme_store: dict | None, *local_values):
        LOGGER.debug("Updating outputs for x_axis=%s result_present=%s", x_axis, bool(result))
        projection = local_values[-1] or "cartesian"
        sweep_settings = (plot_settings or {}).get("parameter_sweep", plot_settings or {})
        sweep_settings = _merge_local_plot_values(sweep_settings, local_values[:-1])
        return build_figure(result, x_axis, plot_settings=sweep_settings, theme=(theme_store or {}).get("theme", "light"), projection=projection)

    @app.callback(
        Output("export-csv", "disabled"),
        Input("experiment-result", "data"),
    )
    def _toggle_experiment_export(result: dict | None):
        """Keep Export CSV greyed out until a sweep has actually run."""
        return not result

    @app.callback(
        Output("single-result", "data"),
        Output("single-run-count", "data"),
        Output("single-run-status", "children"),
        Input("run-single-button", "n_clicks"),
        State("single-projection", "value"),
        State("single-source-type", "value"),
        State({"kind": "field", "section": "single-source", "name": ALL}, "value"),
        State({"kind": "field", "section": "single-source", "name": ALL}, "id"),
        State("single-scatterer-type", "value"),
        State({"kind": "field", "section": "single-scatterer", "name": ALL}, "value"),
        State({"kind": "field", "section": "single-scatterer", "name": ALL}, "id"),
        State("single-representation", "value"),
        State("single-sampling", "value"),
        State("single-nearfield-mode", "value"),
        State("single-include-incident-field", "value"),
        State("single-run-count", "data"),
        State("plot-settings-store", "data"),
        State("theme-store", "data"),
        State("plot-single-x-scale", "value", allow_optional=True),
        State("plot-single-y-scale", "value", allow_optional=True),
        State("plot-single-font-size", "value", allow_optional=True),
        State("plot-single-line-width", "value", allow_optional=True),
        State("plot-single-legend", "value", allow_optional=True),
        State("plot-single-grid", "value", allow_optional=True),
        State("plot-single-axes", "value", allow_optional=True),
        State("plot-single-source", "value", allow_optional=True),
        prevent_initial_call=True,
        running=[
            (Output("single-graph-loading", "display"), "show", "auto"),
            (Output("run-single-button", "disabled"), True, False),
        ],
    )
    def _run_single(
        _run_clicks: int,
        projection: str,
        source_type: str,
        source_values: list[str],
        source_ids: list[dict[str, str]],
        scatterer_type: str,
        scatterer_values: list[str],
        scatterer_ids: list[dict[str, str]],
        representation: str,
        sampling: int,
        nearfield_mode: list[str] | str | None,
        include_incident_field: list[str] | None,
        single_runs: int,
        plot_settings: dict | None = None,
        theme_store: dict | None = None,
        *local_values,
    ):
        if not _run_clicks:
            return no_update, no_update, no_update

        # Snapshot presentation with the inputs so edits cannot redraw an old result.
        particle_settings = (plot_settings or {}).get("particle_explorer", plot_settings or {})
        execution = execute_single_callback(
            plot_settings=_merge_local_plot_values(particle_settings, local_values),
            theme=(theme_store or {}).get("theme", "light"),
            source_type=source_type,
            source_values=source_values,
            source_ids=source_ids,
            scatterer_type=scatterer_type,
            scatterer_values=scatterer_values,
            scatterer_ids=scatterer_ids,
            representation=representation,
            projection=projection,
            sampling=sampling or 120,
            nearfield_mode=nearfield_mode,
            include_incident_field=include_incident_field,
            run_count=single_runs,
        )
        if execution.level == "error":
            LOGGER.info("Single representation render failed: %s", execution.message)
            return None, execution.run_count, execution.message
        try:
            usage_metrics.record_single_run()
        except Exception:
            LOGGER.exception("Failed to record PyMieSimX particle-explorer metric.")
        return execution.result, execution.run_count, "Completed."

    @app.callback(
        Output("result-graph-loading", "display"),
        Input("run-experiment-button", "disabled"),
    )
    def _show_experiment_computing(run_disabled: bool):
        return "show" if run_disabled else "auto"

    app.clientside_callback(
        """
        function(clicks) {
            const paused = Boolean(clicks % 2);
            return [paused, paused ? "Resume updates" : "Pause updates"];
        }
        """,
        Output("admin-refresh-interval", "disabled"),
        Output("admin-pause", "children"),
        Input("admin-pause", "n_clicks"),
    )

    app.clientside_callback(
        """
        function(rows, search, visibility, figure, currentPage) {
            const query = (search || "").trim().toLowerCase();
            const showIPs = visibility.includes("visible");
            const matches = rows.filter(row =>
                [row.location, row.path, row.organization, row.visited_at, showIPs ? row.ip_address : ""]
                    .some(value => value.toLowerCase().includes(query)));
            const reset = dash_clientside.callback_context.triggered.some(item =>
                ["admin-search.value", "admin-addresses.value"].includes(item.prop_id));
            const page = reset ? 0 : Math.min(currentPage || 0, Math.max(0, Math.ceil(matches.length / 10) - 1));
            return [matches, showIPs ? [] : ["ip_address"], page,
                    matches.length + " of " + rows.length + " visits", figure.layout.meta.scope];
        }
        """,
        Output("admin-recent-visits-table", "data"),
        Output("admin-recent-visits-table", "hidden_columns"),
        Output("admin-recent-visits-table", "page_current"),
        Output("admin-log-count", "children"),
        Output("admin-scope", "children"),
        Input("admin-visit-snapshot", "data"),
        Input("admin-search", "value"),
        Input("admin-addresses", "value"),
        Input("admin-visits-over-time-graph", "figure"),
        State("admin-recent-visits-table", "page_current"),
    )

    app.clientside_callback(
        "function() { return ''; }",
        Output("admin-search", "value"),
        Input("admin-clear", "n_clicks"),
        prevent_initial_call=True,
    )

    app.clientside_callback(
        """
        function(setupClicks, resultClicks, current) {
            const target = dash_clientside.callback_context.triggered_id;
            const expanded = "analysis-grid " + target;
            return current === expanded ? "analysis-grid" : expanded;
        }
        """,
        Output("analysis-grid", "className"),
        Input("expand-setup", "n_clicks"),
        Input("expand-result", "n_clicks"),
        State("analysis-grid", "className"),
        prevent_initial_call=True,
    )

    @app.callback(
        Output("system-preview", "children"),
        Input("single-source-type", "value"),
        Input({"kind": "field", "section": "single-source", "name": ALL}, "value"),
        Input("single-scatterer-type", "value"),
        Input({"kind": "field", "section": "single-scatterer", "name": ALL}, "value"),
        State({"kind": "field", "section": "single-source", "name": ALL}, "id"),
        State({"kind": "field", "section": "single-scatterer", "name": ALL}, "id"),
    )
    def _preview_system(source_type, source_values, scatterer_type, scatterer_values, source_ids, scatterer_ids):
        """Draw the current optical setup independently of the last analysis run."""
        source = _pair_ids_with_values(source_ids, source_values)
        scatterer = _pair_ids_with_values(scatterer_ids, scatterer_values)
        if not source or not scatterer:
            return no_update
        try:
            setup = build_single_setup(
                source_type=source_type, source_values=source,
                scatterer_type=scatterer_type, scatterer_values=scatterer,
            )
            figure = setup.plot_system(show=False)
        except (ValueError, TypeError, KeyError, RuntimeError) as error:
            return html.Div(f"Check setup inputs. {error}", className="preview-error", role="status")
        figure.update_layout(
            width=None, height=None, autosize=True, uirevision="system", font_color="#193551",
            scene_camera={"eye": {"x": 0.38, "y": -1.16, "z": 0.3}, "up": {"x": 0.2, "y": 0, "z": 1}},
        )
        return dcc.Graph(id="system-graph", figure=figure, responsive=True, config={"displaylogo": False, "displayModeBar": True})

    @app.callback(
        Output("single-representation", "options"),
        Output("single-representation", "value"),
        Output("single-nearfield-availability-alert", "style"),
        Output("single-nearfield-availability-alert", "children"),
        Input("single-scatterer-type", "value"),
        State("single-representation", "value"),
    )
    def _update_single_representation_options(scatterer_type: str, current_representation: str | None):
        nearfield_supported = scatterer_type in NEARFIELD_SCATTERER_TYPES
        nearfield_values = {"nearfields", "nearfields_ex", "nearfields_ey", "nearfields_ez"}
        options = [
            {"label": "S1 / S2 amplitudes", "value": "s1s2"},
            {"label": "Stokes I intensity", "value": "stokes"},
            {"label": "Stokes Q", "value": "stokes_q"},
            {"label": "Stokes U", "value": "stokes_u"},
            {"label": "Stokes V", "value": "stokes_v"},
            {"label": "Scattering phase function", "value": "spf"},
            {"label": "Far-field intensity", "value": "farfields"},
            {"label": "Near-field |E|", "value": "nearfields", "disabled": not nearfield_supported},
            {"label": "Near-field Ex", "value": "nearfields_ex", "disabled": not nearfield_supported},
            {"label": "Near-field Ey", "value": "nearfields_ey", "disabled": not nearfield_supported},
            {"label": "Near-field Ez", "value": "nearfields_ez", "disabled": not nearfield_supported},
        ]
        value = current_representation if current_representation and (nearfield_supported or current_representation not in nearfield_values) else "s1s2"
        alert_style = {"display": "none"} if nearfield_supported else {"display": "block"}
        alert = "Near-field calculations are unavailable for the selected particle type."
        return options, value, alert_style, alert

    @app.callback(
        Output("single-projection", "options"),
        Output("single-projection", "value"),
        Output("single-nearfield-mode-field", "style"),
        Output("single-nearfield-incident-field", "style"),
        Output("single-nearfield-controls-row", "style"),
        Input("single-representation", "value"),
        State("single-projection", "value"),
    )
    def _update_single_projection_options(representation: str, current_projection: str | None):
        options = projection_options(representation=representation)
        projection = current_projection if any(option["value"] == current_projection for option in options) else "2d"
        nearfield_style = {} if str(representation or "").startswith("nearfields") else {"display": "none"}
        return options, projection, nearfield_style, nearfield_style, nearfield_style

    app.clientside_callback(
        "function(axes) { return axes === false; }",
        Output("plot-single-grid", "disabled"),
        Input("plot-single-axes", "value", allow_optional=True),
    )

    @app.callback(
        Output("single-plot-options-container", "children"),
        Input("single-representation", "value"),
        Input("single-projection", "value"),
        State("plot-settings-store", "data"),
        State("url", "search"),
        State("plot-single-x-scale", "value", allow_optional=True),
        State("plot-single-y-scale", "value", allow_optional=True),
        State("plot-single-font-size", "value", allow_optional=True),
        State("plot-single-line-width", "value", allow_optional=True),
        State("plot-single-legend", "value", allow_optional=True),
        State("plot-single-grid", "value", allow_optional=True),
        State("plot-single-axes", "value", allow_optional=True),
        State("plot-single-source", "value", allow_optional=True),
    )
    def _update_single_plot_options(representation: str, projection: str, plot_settings: dict | None, search: str = "", *local_values):
        setup = shared_setup(search, "/single")
        plot_settings = shared_plot_settings(plot_settings, setup)
        particle_settings = (plot_settings or {}).get("particle_explorer", plot_settings or {})
        particle_settings = _merge_local_plot_values(particle_settings, local_values)
        from PyMieSimX.gui.layout import _plot_options_card

        card = _plot_options_card("single", particle_settings, representation, projection)
        if setup:
            restore_controls(card, {**setup, "controls": {}})
        return card

    @app.callback(
        Output("experiment-plot-options-container", "children"),
        Input("x-axis-select", "value"),
        Input("experiment-result", "data"),
        State("plot-settings-store", "data"),
        State("plot-experiment-projection", "value", allow_optional=True),
        State("url", "search"),
        State("plot-experiment-x-scale", "value", allow_optional=True),
        State("plot-experiment-y-scale", "value", allow_optional=True),
        State("plot-experiment-font-size", "value", allow_optional=True),
        State("plot-experiment-line-width", "value", allow_optional=True),
        State("plot-experiment-legend", "value", allow_optional=True),
        State("plot-experiment-grid", "value", allow_optional=True),
    )
    def _update_experiment_plot_options(x_axis: str | None, result: dict | None, plot_settings: dict | None, current_projection: str | None, search: str = "", *local_values):
        setup = shared_setup(search, "/experiment")
        plot_settings = shared_plot_settings(plot_settings, setup)
        sweep_settings = (plot_settings or {}).get("parameter_sweep", plot_settings or {})
        units = (result or {}).get("units", {})
        xaxis_unit = units.get(x_axis)
        if xaxis_unit is None and x_axis:
            matching_units = [value for key, value in units.items() if key.rsplit(":", 1)[-1] == x_axis]
            xaxis_unit = matching_units[0] if matching_units else None
        if xaxis_unit is None and x_axis:
            xaxis_unit = next((str(spec.unit) for group in (SOURCE_FIELDS, SCATTERER_FIELDS, DETECTOR_FIELDS)
                              for specs in group.values() for spec in specs if spec.name == x_axis and spec.unit is not None), None)
        is_angle = _is_angular_unit(xaxis_unit)
        options = [{"label": "Cartesian", "value": "cartesian"}]
        if is_angle:
            options.append({"label": "Polar", "value": "polar"})
        projection = current_projection if is_angle and current_projection == "polar" else "cartesian"
        sweep_settings = _merge_local_plot_values(sweep_settings, local_values)
        from PyMieSimX.gui.layout import _plot_options_card

        card = _plot_options_card("experiment", sweep_settings, projection=projection, projection_options=options)
        if setup:
            restore_controls(card, {**setup, "controls": {}})
        return card

    # Render the stored result locally so large field arrays need no second server round trip.
    app.clientside_callback(
        """
        function(result, emptyFigure) {
            if (!result) return emptyFigure;
            const figure = result.figure;
            const width = document.getElementById("single-graph")?.clientWidth || window.innerWidth;
            if (width >= 820 || figure.data[0]?.type !== "surface") return figure;

            // Limit changes to display properties. Keep the saved arrays intact for CSV export.
            const [surface, ...overlays] = figure.data;
            const colorbar = {
                ...surface.colorbar, orientation: "h", y: -0.02, yanchor: "top",
                thickness: 12, len: 0.9, nticks: 3, tickfont: {size: 11},
                title: {...surface.colorbar.title, side: "top", font: {size: 13}}
            };
            const scene = {...figure.layout.scene};
            if (overlays.length) {
                scene.camera = {eye: {x: 1.8, y: 1.8, z: 0.8}, up: {x: 0, y: 0, z: 1}};
            }
            const layout = {...figure.layout, scene, margin: {t: 34, l: 8, r: 8, b: 88}};
            return {data: [{...surface, colorbar}, ...overlays], layout};
        }
        """,
        Output("single-graph", "figure"),
        Input("single-result", "data"),
        State("single-empty-figure", "data"),
    )

    @app.callback(
        Output("export-single-csv", "disabled"),
        Input("single-result", "data"),
    )
    def _toggle_single_actions(result: dict | None):
        """Keep Export CSV greyed out until Run has produced a result."""
        return not result

    register_sharing_callbacks(app)


def build_single_empty_figure(plot_settings: dict | None = None, theme: str = "light"):
    """Return the initial representation canvas."""
    from plotly.graph_objects import Figure

    figure = Figure()
    figure.update_layout(template="plotly_white", xaxis_visible=False, yaxis_visible=False, annotations=[{"text": "Configure a setup to inspect a representation.", "xref": "paper", "yref": "paper", "x": 0.5, "y": 0.5, "showarrow": False}])
    return apply_plot_settings(figure, plot_settings, theme)


__all__ = ["build_single_empty_figure", "register_callbacks"]
