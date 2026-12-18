"""Layout helpers for the experiment dashboard."""


from dash import dcc, html
from PyMieSimX.gui.calculators import CALCULATORS, DETECTOR, EFFICIENCY, MIE, PHASE, POPULATION, RAYLEIGH, SHELL, TUTORIALS
from PyMieSimX.gui.defaults import DEFAULT_APPLICATION_SETTINGS, DEFAULT_PLOT_SETTINGS
from PyMieSimX.gui.material_catalog import material_dropdown_options
from PyMieSimX.gui.parsing import is_numeric_material_value
from PyMieSimX.gui.schemas import FieldSpec, SECTION_FIELDS, SINGLE_SCATTERER_FIELDS, SINGLE_SOURCE_FIELDS
from urllib.parse import quote


THEME_LIGHT = "https://cdn.jsdelivr.net/npm/bootswatch@5.3.6/dist/flatly/bootstrap.min.css"
THEME_DARK = "https://cdn.jsdelivr.net/npm/bootswatch@5.3.6/dist/slate/bootstrap.min.css"

PLOT_CONFIG = {
    "displayModeBar": True,
    "displaylogo": False,
    "scrollZoom": False,
    "doubleClick": "reset+autosize",
    "modeBarButtonsToAdd": ["zoomIn2d", "zoomOut2d", "autoScale2d", "resetScale2d"],
    "toImageButtonOptions": {"format": "png", "filename": "pymiesim_plot", "scale": 2},
}

CUSTOM_SIMULATIONS = {
    "/single": "Single Scatterer",
    "/experiment": "Parameter Scan",
    "/population": "Ensemble Optics",
}

SIDEBAR_ICONS = {
    "/studio/single": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16M13 14l2-5 2 5"/>',
    "/studio": '<circle cx="12" cy="12" r="8"/><path d="M3 16c-6-5 15-14 19-9 4 5-18 14-20 8"/>',
    "/": '<path d="M3 11 12 4l9 7v9h-6v-6H9v6H3z"/>',
    "/single": '<circle cx="12" cy="12" r="3"/><ellipse cx="12" cy="12" rx="10" ry="4"/><ellipse cx="12" cy="12" rx="4" ry="10"/>',
    "/experiment": '<path d="M4 20V4m0 16h16M7 16l4-5 3 2 5-7"/><circle cx="19" cy="6" r="1"/>',
    "/population": '<circle cx="8" cy="8" r="3"/><circle cx="16" cy="8" r="3"/><circle cx="12" cy="16" r="4"/>',
    MIE: '<circle cx="11" cy="12" r="4"/><path d="M2 12h5m8 0h7M15 8l5-4m-5 12 5 4"/>',
    RAYLEIGH: '<circle cx="12" cy="12" r="1.6"/><path d="M2 12h6m8 0h6M12 2v5m0 10v5M5 5l3 3m8 8 3 3M5 19l3-3m8-8 3-3"/>',
    SHELL: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/>',
    PHASE: '<path d="M2 12h20M9 12c12-15 18 15 0 0-9 10-9-10 0 0ZM9 3v18"/>',
    EFFICIENCY: '<path d="M3 3v18h18M5 17c3 0 3-12 6-12s2 10 5 10 2-6 5-6"/>',
    POPULATION: '<path d="M2 20h20M2 16c6 0 5-12 10-12s4 12 10 12M9 14v6m3-10v10m3-6v6"/>',
    DETECTOR: '<path d="m3 5 12 7-12 7m0-7h12M16 4h4v16h-4zM20 12h2"/>',
    TUTORIALS: '<path d="m2 9 10-5 10 5-10 5zM6 11v6q6 5 12 0v-6m4-2v7"/>',
    "/citation": '<path d="M10 6C5 6 3 10 3 14v4h7v-7H6m15-5c-5 0-7 4-7 8v4h7v-7h-4"/>',
    "/examples": '<path d="M9 3h6M10 3v6l-5 8a3 3 0 0 0 3 4h8a3 3 0 0 0 3-4l-5-8V3M7 15h10"/>',
    "/documentation": '<path d="M5 3h10l4 4v14H5zM14 3v5h5M8 12h8M8 16h8"/>',
    "/settings": '<path d="M10 2h4l.6 2.2 2 .8 2-1 2.8 2.8-1 2 .8 2L23 11v3l-2.2.6-.8 2 1 2-2.8 2.8-2-1-2 .8L14 23h-4l-.6-2.2-2-.8-2 1-2.8-2.8 1-2-.8-2L1 14v-3l2.2-.6.8-2-1-2L5.8 3.6l2 1 2-.8z"/><circle cx="12" cy="12" r="3"/>',
}


def _plot_options_card(prefix: str, settings: dict, representation: str | None = None, projection: str | None = None, projection_options: list[dict] | None = None):
    """Build the neutral, per-plot controls shown beneath each graph."""
    values = {
        "x_scale": "linear",
        "log_y": False,
        "font_size": 14,
        "line_width": 2,
        "show_legend": True,
        "show_grid": True,
        "show_title": True,
        **(settings or {}),
    }

    def dropdown(name: str, options: list[dict], value):
        return dcc.Dropdown(
            id=f"plot-{prefix}-{name}",
            options=options,
            value=value,
            clearable=False,
            searchable=False,
            optionHeight=34,
            maxHeight=170,
            persistence=True,
            persistence_type="session",
            className="dashboard-dropdown plot-option-control",
        )

    def number(name: str, value, minimum, maximum, step):
        return dcc.Input(
            id=f"plot-{prefix}-{name}",
            type="number",
            value=value,
            min=minimum,
            max=maximum,
            step=step,
            placeholder=str(value),
            persistence=True,
            persistence_type="session",
            className="field-input plot-option-control plot-number-control",
        )

    fields = []
    is_structured_map = representation in {"stokes", "stokes_q", "stokes_u", "stokes_v", "spf", "farfields"} or str(representation or "").startswith("nearfields")
    is_polar = prefix == "single" and projection == "polar_1d"
    is_3d = prefix == "single" and projection in {"3d", "3d_radial"}

    if is_polar:
        fields.append(("Radial scale", dropdown("y-scale", [{"label": "Linear", "value": False}, {"label": "Logarithmic", "value": True}], bool(values["log_y"]))))
    elif not is_structured_map and not is_3d:
        fields.extend([
            ("X scale", dropdown("x-scale", [{"label": "Linear", "value": "linear"}, {"label": "Logarithmic", "value": "log"}], values["x_scale"])),
            ("Y scale", dropdown("y-scale", [{"label": "Linear", "value": False}, {"label": "Logarithmic", "value": True}], bool(values["log_y"]))),
        ])
    fields.append(("Font size", number("font-size", values["font_size"], 8, 32, 1)))
    if not is_structured_map and not is_3d:
        fields.append(("Line width", number("line-width", values["line_width"], 0.5, 8, 0.5)))
    has_legend = not (prefix == "single" and (is_structured_map or is_3d))
    if has_legend:
        fields.append(("Legend", dropdown("legend", [{"label": "Show", "value": True}, {"label": "Hide", "value": False}], bool(values["show_legend"]))))
    if is_3d:
        visibility = [{"label": "Show", "value": True}, {"label": "Hide", "value": False}]
        fields.append(("Source schematic", dropdown("source", visibility, values.get("show_source", True))))
        fields.append(("Axes", dropdown("axes", visibility, values.get("show_axes", False))))
    fields.append(("Grid", dropdown("grid", [{"label": "Show", "value": True}, {"label": "Hide", "value": False}], bool(values["show_grid"]))))
    if prefix == "experiment":
        fields.insert(2, ("Projection", dropdown("projection", projection_options or [{"label": "Cartesian", "value": "cartesian"}], projection or "cartesian")))
    return html.Section(
        className="plot-options-card",
        children=[
            html.Div(className="plot-options-grid", children=[html.Div(className="plot-option-field", children=[html.Label(label), control]) for label, control in fields]),
        ],
    )


def build_plot_options_sidebar(container_id: str, initial_card):
    """Wrap the plot-options card in its callback target."""
    return html.Div(id=container_id, children=[initial_card])


def build_setup_toolbar(*, panel_group_id: str, tabs: list[dict]):
    """Build horizontal setup controls with inline, initially collapsed panels.

    Parameters
    ----------
    panel_group_id : str
        Callback target for the panel group.
    tabs : list of dict
        Each entry supplies tab_id, panel_id, label, color, and content.
        Optional keys provide a summary, a detail line, or a sketch name.

    Returns
    -------
    dash.html.Section
        The setup toolbar and its panels.
    """
    return html.Section(
        className="simulation-setup optical-bench-setup",
        **{"aria-label": "Simulation setup"},
        children=[
            html.Div(
                className="simulation-setup-tabs",
                children=[
                    html.Button(
                        [
                            html.Span(className=f"bench-sketch bench-sketch--{tab['sketch']}", **{"aria-hidden": "true"}) if tab.get("sketch") else None,
                            html.Span(tab["label"], id=f"{tab['tab_id']}-label", className="simulation-setup-label"),
                            html.Span(tab.get("summary"), id=f"{tab['tab_id']}-summary", className="simulation-setup-summary"),
                            html.Span(id=tab["detail"], className="bench-detail") if tab.get("detail") else None,
                        ],
                        id=tab["tab_id"],
                        n_clicks=0,
                        type="button",
                        className=f"simulation-setup-tab simulation-setup-color--{tab['color']}",
                        **{
                            "aria-controls": tab["panel_id"],
                            "aria-expanded": "false",
                            "aria-labelledby": f"{tab['tab_id']}-label",
                            "aria-describedby": f"{tab['tab_id']}-summary",
                        },
                    )
                    for tab in tabs
                ],
            ),
            html.Div(
                id=panel_group_id,
                className="simulation-setup-panels",
                children=[
                    html.Section(
                        id=tab["panel_id"],
                        className=f"simulation-setup-panel simulation-setup-color--{tab['color']}",
                        style={"display": "none"},
                        **{"aria-labelledby": f"{tab['tab_id']}-label"},
                        children=[tab["content"]],
                    )
                    for tab in tabs
                ],
            ),
        ],
    )


def _x_axis_card(default_measure_options: list[str]):
    """Build the pre-plot X/Y axis selectors, separate from run controls."""
    return html.Section(
        className="graph-axis-card",
        children=[
            html.Div(
                className="graph-axis-fields",
                children=[
                    html.Div(
                        className="graph-axis-field",
                        children=[
                            html.Label("Measure", htmlFor="measure-select"),
                            dcc.Dropdown(
                                id="measure-select",
                                className="dashboard-dropdown graph-axis-control",
                                options=[{"label": measure, "value": measure} for measure in default_measure_options],
                                value=[default_measure_options[0]] if default_measure_options else [],
                                multi=True,
                                clearable=True,
                                searchable=False,
                                optionHeight=38,
                                maxHeight=200,
                                persistence=True,
                                persistence_type="session",
                            ),
                        ],
                    ),
                    html.Span("vs", className="bench-versus"),
                    html.Div(
                        className="graph-axis-field",
                        children=[
                            html.Label("X axis", htmlFor="x-axis-select"),
                            dcc.Dropdown(
                                id="x-axis-select",
                                clearable=False,
                                className="dashboard-dropdown graph-axis-control",
                                options=[],
                                placeholder="Detected from fields with multiple values",
                                searchable=False,
                                optionHeight=38,
                                maxHeight=200,
                                persistence=True,
                                persistence_type="session",
                            ),
                        ],
                    ),
                ],
            ),
        ],
    )


def create_layout(default_measure_options: list[str]):
    """Create a route-driven application shell containing only Home initially."""
    return html.Div(
        className="app-shell",
        children=[
            dcc.Location(id="url", refresh=False),
            dcc.Store(id="page-metadata"),
            dcc.Store(id="sidebar-background-click"),
            dcc.Store(id="experiment-result"),
            dcc.Store(id="single-result"),
            dcc.Download(id="csv-download"),
            dcc.Download(id="single-csv-download"),
            dcc.Store(id="home-visit-count", data=0, storage_type="local"),
            dcc.Store(id="experiment-run-count", data=0, storage_type="local"),
            dcc.Store(id="single-run-count", data=0, storage_type="local"),
            dcc.Store(id="theme-store", data={"theme": DEFAULT_APPLICATION_SETTINGS["theme"]}, storage_type="session"),
            dcc.Store(id="plot-settings-store", data={
                "particle_explorer": dict(DEFAULT_PLOT_SETTINGS),
                "parameter_sweep": dict(DEFAULT_PLOT_SETTINGS),
            }, storage_type="session"),
            html.Link(id="theme-link", rel="stylesheet", href=THEME_LIGHT),
            html.Div(
                className="dashboard-frame",
                children=[
                    _build_sidebar(),
                    html.Main(
                        id="page-content",
                        className="dashboard-main",
                        n_clicks=0,
                        children=[],
                    ),
                ],
            ),
        ],
    )


def build_application_footer() -> html.Footer:
    """Build the global attribution footer shown below every page."""
    return html.Footer(
        [
            "PyMieSimX is developed and maintained by ",
            html.A(
                "Martin Poinsinet de Sivry-Houle",
                href="mailto:martin.poinsinet.de.sivry@gmail.com",
                style={
                    "textDecoration": "none",
                    "fontWeight": "600",
                },
            ),
            ", at the ",
            html.A(
                "Amsterdam Vesicle Center",
                href="https://www.vesiclecenter.com/",
                target="_blank",
                rel="noopener noreferrer",
                style={"color": "var(--bs-orange, #fd7e14)", "fontWeight": "bold"},
            ),
            ".",
        ],
        style={
            "fontSize": "0.88rem",
            "opacity": 0.72,
            "textAlign": "center",
            "paddingTop": "12px",
            "paddingBottom": "8px",
        },
    )


def build_page_with_footer(page):
    """Wrap a routed page with the shared RosettaX-style footer."""
    return html.Div(
        children=[page, build_application_footer()],
        style={
            "flex": "1 0 auto",
            "display": "flex",
            "flexDirection": "column",
            "gap": "24px",
        },
    )


def _build_sidebar():
    """Create the dashboard sidebar."""
    return html.Aside(
        id="dashboard-sidebar",
        className="dashboard-sidebar",
        n_clicks=0,
        children=[
            html.Div(
                className="sidebar-brand",
                children=[
                    dcc.Link(
                        html.Img(id="sidebar-logo", src="/assets/pymiesim-logo.svg", alt="PyMieSim home", className="sidebar-logo"),
                        href="/",
                        refresh=False,
                        className="sidebar-logo-link",
                        title="PyMieSimX home",
                    ),
                    html.Button(id="nav-toggle", title="Collapse navigation (Ctrl or ⌘ + B)",
                                **{"aria-label": "Toggle navigation labels", "aria-expanded": "true"}),
                ],
            ),
            html.Nav(
                className="sidebar-nav",
                children=[
                    _sidebar_link("Home", "/"),
                    _sidebar_link("Open Studio", "/studio/single"),
                    _sidebar_group(
                        label="Simulations",
                        links=[_sidebar_link(label, path) for path, label in CUSTOM_SIMULATIONS.items()],
                    ),
                    html.Details([
                        html.Summary("Guided simulations", className="sidebar-group-title"),
                        _sidebar_link("Sphere Explorer", "/studio"),
                        *[_sidebar_link(page.name, path) for path, page in CALCULATORS.items()],
                    ], id="calculator-menu", className="sidebar-group calc-menu", **{"aria-label": "Guided simulations"}),
                    _sidebar_group(
                        label="Resources",
                        links=[
                            _sidebar_link("Examples", "/examples"),
                            _sidebar_link("Documentation", "/documentation"),
                            _sidebar_link("Interactive tutorials", TUTORIALS),
                            _sidebar_link("Citation", "/citation"),
                        ],
                    ),
                    html.Div([
                        html.Button([html.Span(className="theme-icon", **{"aria-hidden": "true"}), html.Span("Dark mode", id="theme-label")],
                                    id="theme-toggle", className="nav-action", title="Switch light and dark themes", n_clicks=0),
                        _sidebar_link("Settings", "/settings"),
                    ], className="sidebar-footer"),
                ],
                **{"aria-label": "Main navigation"},
            ),
        ],
    )


def _sidebar_group(*, label: str, links: list[dcc.Link | html.A]) -> html.Section:
    """Group related sidebar links under a visible navigation heading."""
    return html.Section(
        [html.H2(label, className="sidebar-group-title"), *links],
        className="sidebar-group",
        **{"aria-label": label},
    )


def build_theme_selector():
    """Build the persisted Light/Dark selector used by the application shell."""
    return dcc.Dropdown(
        id="theme-mode",
        options=[
            {"label": "Dark", "value": "dark"},
            {"label": "Light", "value": "light"},
        ],
        value=DEFAULT_APPLICATION_SETTINGS["theme"],
        clearable=False,
        searchable=False,
        optionHeight=38,
        maxHeight=200,
        persistence=True,
        persistence_type="session",
        className="theme-mode-select",
    )


def _sidebar_link(label: str, href: str):
    """Build a single sidebar anchor."""
    # Keep route-based IDs stable while allowing user-facing labels to evolve.
    link_id = f"sidebar-link-{href.strip('/') or 'home'}"
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
        'fill="none" stroke="black" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round">'
        f"{SIDEBAR_ICONS[href]}</svg>"
    )
    mask = f'url("data:image/svg+xml,{quote(svg)}")'
    icon = html.Span(
        className="sidebar-link-icon",
        style={"maskImage": mask, "WebkitMaskImage": mask},
        **{"aria-hidden": "true"},
    )
    if href in (TUTORIALS, "/studio/single"):
        return html.A([icon, html.Span(label)], href=href, title=label, className="sidebar-link")
    return dcc.Link([icon, html.Span(label)], id=link_id, href=href, title=label, refresh=False, className="sidebar-link active" if label == "Home" else "sidebar-link")


def render_fields(section: str, section_type: str):
    """Render all fields for one selected section type."""
    schemas = {"single-source": SINGLE_SOURCE_FIELDS, "single-scatterer": SINGLE_SCATTERER_FIELDS}
    field_specs = schemas[section][section_type] if section in schemas else SECTION_FIELDS[section][section_type]

    if not field_specs:
        return html.Div()

    return html.Div(className="field-grid setup-field-grid", children=[render_field(section, field_spec) for field_spec in field_specs])


def render_field(section: str, field_spec: FieldSpec):
    """Render one schema field as a labeled text input."""
    persistence = "parameter-sweep-defaults-v2" if section in {"source", "scatterer", "detector"} else True
    default_class = " field-input-default" if section == "detector" and field_spec.name in {"polarization_filter", "medium"} else ""

    if field_spec.kind in {"material", "medium"}:
        is_medium = field_spec.kind == "medium"
        default_text = str(field_spec.default)
        default_is_named = bool(default_text.strip()) and not is_numeric_material_value(default_text)
        named_options = material_dropdown_options(medium=is_medium)
        default_from_catalog = named_options[0]["value"] if named_options else None
        named_values = {option["value"] for option in named_options}
        named_default = default_text if default_is_named and default_text in named_values else default_from_catalog
        return html.Div(
            className="field-block",
            children=[
                _field_label(field_spec),
                html.Div(
                    className="material-field-controls",
                    children=[
                        dcc.Store(
                            id={"kind": "material-ri-value", "section": section, "name": field_spec.name},
                            data=default_text if not default_is_named else ("1.0" if is_medium else "1.4"),
                        ),
                        html.Div(
                            id={"kind": "material-ri-input-wrapper", "section": section, "name": field_spec.name},
                            style={"display": "none"} if default_is_named else {},
                            children=[
                                dcc.Input(
                                    id={"kind": "field", "section": section, "name": field_spec.name},
                                    type="text",
                                    value=field_spec.default,
                                    debounce=True,
                                    placeholder=field_spec.placeholder or ("1.0" if is_medium else "1.45 or 1.45+0.01j"),
                                    className=f"field-input{default_class}",
                                    persistence=persistence,
                                    persistence_type="session",
                                ),
                            ],
                        ),
                        html.Div(
                            id={"kind": "material-dropdown-wrapper", "section": section, "name": field_spec.name},
                            style={} if default_is_named else {"display": "none"},
                            children=[
                                dcc.Dropdown(
                                    id={"kind": "material-select", "section": section, "name": field_spec.name},
                                    options=named_options,
                                    value=named_default,
                                    clearable=False,
                                    searchable=True,
                                    disabled=not named_options,
                                    placeholder="Run PyOptik setup to load materials" if not named_options else None,
                                    optionHeight=38,
                                    maxHeight=240,
                                    className="dashboard-dropdown material-name-select",
                                    persistence="pyoptik-catalog-v1",
                                    persistence_type="session",
                                ),
                            ],
                        ),
                    ],
                ),
                html.Button(
                    className="material-mode-toggle is-material" if default_is_named else "material-mode-toggle is-index",
                    id={"kind": "material-toggle", "section": section, "name": field_spec.name},
                    n_clicks=1 if default_is_named else 0,
                    type="button",
                    disabled=not named_options,
                    title=None if named_options else "Run 'python -m PyOptik setup' to install the material catalog.",
                    children=[
                        html.Span("RI", className="material-mode-label material-mode-label-ri"),
                        html.Span(className="material-mode-knob"),
                        html.Span("Material", className="material-mode-label material-mode-label-material"),
                    ],
                ),
                html.Div(id={"kind": "field-error", "section": section, "name": field_spec.name}, className="field-error"),
            ],
        )

    return html.Div(
        className="field-block",
        children=[
            _field_label(field_spec),
            dcc.Input(
                id={"kind": "field", "section": section, "name": field_spec.name},
                type="text",
                value=field_spec.default,
                debounce=True,
                placeholder=field_spec.placeholder or field_spec.default,
                className=f"field-input{default_class}",
                persistence=persistence,
                persistence_type="session",
            ),
            html.Div(id={"kind": "field-error", "section": section, "name": field_spec.name}, className="field-error"),
        ],
    )


def _field_label(field_spec: FieldSpec):
    """Build a field label with a hover/focus tooltip describing accepted syntax."""
    help_text = field_spec.help_text or _build_default_help_text(field_spec)
    return html.Label(
        children=[
            _format_field_label(field_spec),
            html.Span("?", className="workflow-info-button field-help-icon", title=help_text, tabIndex=0, **{"aria-label": help_text}),
        ],
    )


def render_summary_cards(summary: list[dict[str, str]]):
    """Render compact summary cards for one experiment run."""
    if not summary:
        return [html.Div(className="summary-card", children=[html.Span("No result yet"), html.Strong("Run a parameter sweep")])]

    return [
        html.Div(className="summary-card", children=[html.Span(item["label"]), html.Strong(item["value"])])
        for item in summary
    ]


def _build_default_help_text(field_spec: FieldSpec) -> str:
    """Return a fallback field description."""
    if field_spec.unit is None:
        return "Scalar values, comma-separated values, or start:end:count are supported when meaningful."

    return f"Values are interpreted in {field_spec.unit}."


def _format_field_label(field_spec: FieldSpec) -> str:
    """Put the unit beside the label so cards stay compact."""
    if field_spec.unit is None:
        return str(field_spec.label)
    symbol = format(field_spec.unit, "~P")
    return f"{field_spec.label} ({'°' if symbol == 'deg' else symbol})"
