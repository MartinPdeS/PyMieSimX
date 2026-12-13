"""Focused calculator pages in the existing Dash shell."""

from base64 import b64encode
from urllib.parse import urlencode, urlsplit
from dash import ALL, MATCH, Input, Output, State, dcc, html
from PyMieSimX.gui.calculators import CALCULATORS, DETECTOR, FIELDS, PAPER, POPULATION, SHELL, THEORY, TUTORIALS, shared_inputs
from PyMieSimX.gui.calculator_service import calculate
from PyMieSimX.gui.components.cards import Card, workspace_header
from PyMieSimX.gui.components.run_toolbar import split_run_button
from PyMieSimX.gui.layout import CUSTOM_SIMULATIONS, PLOT_CONFIG, build_setup_toolbar


def _setup_tabs(*, path, values):
    """Group each calculator's optical inputs into three workspace panels."""
    page = CALCULATORS[path]
    groups = [
        ("source", "Source", "Gaussian" if path == DETECTOR else "Plane wave", "yellow", ("wavelength", "polarization", "power")),
        ("scatterer", "Scatterer", "Core–shell" if path == SHELL else "Sphere", "blue", ("diameter", "start", "stop", "core", "thickness", "core_index", "shell_index", "index", "loss", "medium")),
        ("model", "Model", "Assumptions", "purple", ()),
    ]
    if path == DETECTOR:
        groups[2] = ("detector", "Detector", "Photodiode", "cyan", ("aperture", "angle"))
    elif path == POPULATION:
        groups = [
            ("scatterer", "Particle", "Optical inputs", "blue", ("wavelength", "index", "medium")),
            ("distribution", "Distribution", "Lognormal", "yellow", ("median", "width")),
            ("concentration", "Concentration", "Number density", "cyan", ("density",)),
        ]

    tabs = []
    for index, (sketch, label, summary, color, keys) in enumerate(groups):
        fields = [
            html.Div(
                html.Label(
                    [
                        html.Span(FIELDS[key][0]),
                        dcc.Input(id={"calculator": path, "field": key}, type="text", name=key, value=str(values[key]).removesuffix(".0"), className="field-input"),
                    ]
                ),
                className="field-block",
            )
            for key in keys
            if key in page.fields
        ]
        tabs.append(
            dict(
                sketch=sketch,
                detail=f"calculator-detail-{index}",
                label=label,
                summary=summary,
                color=color,
                tab_id=f"calculator-tab-{index}",
                panel_id=f"calculator-panel-{index}",
                content=html.Div(fields, className="population-setup-fields") if keys else html.Div([html.P(page.description), html.Div(page.limitation)], className="population-model-notes"),
            )
        )
    return build_setup_toolbar(panel_group_id="calculator-panels", tabs=tabs)


def build_calculator(*, path, search):
    """Render a calculator with validated URL parameters or a visible fallback notice."""
    page = CALCULATORS[path]
    warning = None
    try:
        values = shared_inputs(path=path, search=search or "")
    except ValueError as error:
        warning = html.P(f"Showing defaults. {error}", role="alert")
        values = shared_inputs(path=path, search="")
    controls = html.Div(
        [
            html.Div(
                [
                    html.Span("Scattering efficiency vs"),
                    dcc.Dropdown(id={"calculator": path, "field": "axis"}, options={"diameter": "Diameter", "wavelength": "Wavelength"}, value=values["axis"], className="dashboard-dropdown graph-axis-control", clearable=False, searchable=False),
                ],
                className="calc-axis",
            )
            if "axis" in values
            else html.Strong(page.plot),
            split_run_button(
                button_id={"calculator": path, "part": "run"},
                menu_id="calculator-run-actions",
                actions=[
                    html.Div(id={"calculator": path, "part": "actions"}, className="calc-actions"),
                    html.A("Reset", href=path, className="toolbar-button toolbar-button-secondary"),
                ],
            ),
        ],
        className="bench-controls",
    )
    return html.Div(
        className="calc-page tab-content-stack experiment-tab-content",
        key=path,
        children=[
            workspace_header(page.title),
            dcc.Store(id="calculator-active"),
            _setup_tabs(path=path, values=values),
            warning,
            html.Section(
                className="workspace",
                children=[
                    html.Section(
                        className="result-column",
                        children=[
                            controls,
                            dcc.Loading(
                                html.Div(id={"calculator": path, "part": "result"}),
                                delay_show=150,
                                custom_spinner=html.Div("Computing…", className="plot-computing-indicator"),
                            ),
                        ],
                    ),
                ],
            ),
            html.Section(
                className=Card.classes(extra="panel"),
                children=[
                    html.H2("Understanding the result", className="card-header panel-header"),
                    html.Div(
                        className="card-body",
                        children=[
                            html.P(page.description),
                            html.P(page.interpretation),
                            html.Div(page.equation, className="calc-equation"),
                            html.P(page.limitation),
                            html.H3("Explore further", className="h6"),
                            html.Div(
                                [dcc.Link(CALCULATORS[related].title, href=related) for related in page.related],
                                className="calc-links",
                            ),
                            html.Div(
                                [
                                    html.A("Scattering theory", href=THEORY),
                                    html.A("PyMieSim paper", href=PAPER),
                                    html.A("Interactive tutorials", href=TUTORIALS),
                                ],
                                className="calc-links",
                            ),
                        ],
                    ),
                ],
            ),
        ],
    )


def render_result(*, path, values, location, theme):
    """Display the completed run and exports for that exact set of inputs."""
    try:
        result = calculate(path=path, values=values)
    except (ValueError, ArithmeticError) as error:
        return html.P(str(error), role="alert", className="calc-error"), []
    result.figure.update_layout(
        template="plotly_dark" if theme == "dark" else "plotly_white",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    encoded = b64encode(result.csv.encode()).decode()
    share = path + "?" + urlencode(values)
    origin = urlsplit(location or "")
    destination = CUSTOM_SIMULATIONS[urlsplit(result.advanced).path]
    action_class = "toolbar-button toolbar-button-secondary"
    actions = [
        html.Div(
            [
                html.A("Share link", href=share, className=action_class),
                dcc.Clipboard(content=f"{origin.scheme}://{origin.netloc}{share}", title="Copy calculator link"),
            ],
            className="calc-share",
        ),
        html.A("Export CSV", download=path[1:] + ".csv", href="data:text/csv;base64," + encoded, className=action_class),
    ]
    return [
        html.Section(
            dcc.Graph(figure=result.figure, responsive=True, style={"height": "100%", "width": "100%"}, config={**PLOT_CONFIG, "displayModeBar": "hover"}),
            className="panel graph-panel calc-graph",
        ),
        html.Div(
            className="calc-metrics",
            children=[
                *[html.Div([html.Span(label), html.Strong(value)]) for label, value in result.metrics.items()],
                dcc.Link(f"Open in {destination} →", href=result.advanced, className="calc-advanced"),
            ],
        ),
        html.Details([html.Summary("Equivalent Python code"), html.Pre(result.code)], className="calc-python"),
    ], actions


def register_calculators(app):
    """Run on page entry and on explicit calculation, keeping edits local until submitted."""

    @app.callback(
        *[Output(f"calculator-detail-{index}", "children") for index in range(3)],
        Input({"calculator": ALL, "field": ALL}, "value"),
        State({"calculator": ALL, "field": ALL}, "id"),
    )
    def describe_setup(numbers, identifiers):
        """Preview edits on the setup cards without running a calculation."""
        fields = {item["field"]: value or "…" for item, value in zip(identifiers, numbers, strict=True)}
        if not fields:
            return "", "", ""
        source = f"{fields['wavelength']} nm"
        if "median" in fields:
            return source, f"{fields['median']} nm median", f"{fields['density']} / mL"
        if "start" in fields:
            particle = f"{fields['start']}–{fields['stop']} nm"
        elif "core" in fields:
            particle = f"{fields['core']} nm core"
        else:
            particle = f"{fields['diameter']} nm"
        detector = f"NA {fields['aperture']} · {fields['angle']}°" if "aperture" in fields else ""
        return source, particle, detector

    @app.callback(
        Output({"calculator": MATCH, "part": "result"}, "children"),
        Output({"calculator": MATCH, "part": "actions"}, "children"),
        Input({"calculator": MATCH, "part": "run"}, "n_clicks"),
        State({"calculator": MATCH, "part": "run"}, "id"),
        State({"calculator": MATCH, "field": ALL}, "id"),
        State({"calculator": MATCH, "field": ALL}, "value"),
        State("url", "href"),
        State("theme-store", "data"),
    )
    def run(_clicks, button, identifiers, numbers, location, theme):
        """Pass the currently mounted form to the calculator service."""
        path = button["calculator"]
        values = {item["field"]: value for item, value in zip(identifiers, numbers, strict=True) if item["calculator"] == path}
        return render_result(path=path, values=values, location=location, theme=(theme or {}).get("theme"))
