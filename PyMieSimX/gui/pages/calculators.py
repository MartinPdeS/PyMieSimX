"""Focused calculator pages in the existing Dash shell."""

from base64 import b64encode
from urllib.parse import urlencode, urlsplit
from dash import ALL, MATCH, Input, Output, State, dcc, html
from PyMieSimX.gui.calculators import CALCULATORS, DETECTOR, FIELDS, PAPER, PHASE, POPULATION, SHELL, THEORY, TUTORIALS, shared_inputs
from PyMieSimX.gui.guided import LESSONS, guided_run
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
    lesson = LESSONS[path]
    trials = [dcc.Link(name, href=path + "?" + urlencode(parameters), className="guide-trial") for name, parameters in lesson.trials]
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
        key=path + (search or ""),
        children=[
            workspace_header(page.title),
            html.Section(
                [
                    html.H2(lesson.question),
                    html.Div([html.Span("Try a preset"), *trials], className="guide-trials"),
                ],
                className="guide-question",
            ),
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
                    html.H2("Behind the calculation", className="card-header panel-header"),
                    html.Div(
                        className="card-body",
                        children=[
                            html.P(page.interpretation),
                            dcc.Markdown("$$" + lesson.equation + "$$", mathjax=True, className="calc-equation"),
                            html.P(lesson.mechanism),
                            html.H3("Model assumptions", className="h6"),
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
        guide = guided_run(path=path, values=values)
        result = guide.run
    except (ValueError, ArithmeticError) as error:
        return html.P(str(error), role="alert", className="calc-error"), []
    lesson = LESSONS[path]
    charts = [(guide.primary_label, result.figure)]
    if path == PHASE:
        charts.append((guide.control_label, guide.control.figure))
    for figure in [guide.detail, *[figure for _, figure in charts]]:
        figure.update_layout(
            template="plotly_dark" if theme == "dark" else "plotly_white",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            margin_autoexpand=True,
            xaxis_automargin=True,
            yaxis_automargin=True,
        )
    plots = []
    for label, figure in charts:
        plots.append(
            html.Div(
                [
                    html.Strong(label, className="guide-map-label") if path == PHASE else None,
                    html.Div(dcc.Graph(figure=figure, responsive=True, style={"height": "100%", "width": "100%"}, config={**PLOT_CONFIG, "displayModeBar": "hover"}), className="calc-graph"),
                ],
                className="guide-plot",
            )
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
    scripts = [html.Pre(result.code)]
    if guide.control:
        control_csv = b64encode(guide.control.csv.encode()).decode()
        actions.append(html.A("Control CSV", download=path[1:] + "-control.csv", href="data:text/csv;base64," + control_csv, className=action_class))
        scripts.insert(0, html.Strong("Your run · " + guide.primary_label))
        scripts.append(html.Details([html.Summary("Control · " + guide.control_label), html.Pre(guide.control.code)]))
    return [
        html.Section(
            [
                html.Div(plots, className="guide-plots" + (" guide-maps" if path == PHASE else "")),
                html.Aside(
                    [
                        html.Div("What changed?" if guide.control else "Accuracy check", className="guide-eyebrow"),
                        html.Small(f"Your run · {guide.primary_label}   /   Control · {guide.control_label}") if guide.control else None,
                        html.H3(guide.finding),
                        html.P(guide.explanation),
                        html.Div([html.Strong("Read the plot"), html.P(guide.cue)], className="guide-cue"),
                    ],
                    className="guide-finding",
                    **{"aria-live": "polite"},
                ),
            ],
            className="panel graph-panel guide-result",
        ),
        html.Div(
            className="calc-metrics",
            children=[
                *[html.Div([html.Span(label), html.Strong(value)]) for label, value in result.metrics.items()],
                dcc.Link(f"Open in {destination} →", href=result.advanced, className="calc-advanced"),
            ],
        ),
        html.Details(
            [
                html.Summary([html.Span("Explore", className="guide-eyebrow"), guide.follow_up]),
                html.P(guide.note),
                dcc.Graph(figure=guide.detail, responsive=True, style={"height": "320px"}, config={**PLOT_CONFIG, "displayModeBar": "hover"}),
            ],
            className="guide-prediction guide-detail",
        ),
        html.Details(
            [
                html.Summary([html.Span("Predict", className="guide-eyebrow"), lesson.prediction]),
                html.P(lesson.answer),
            ],
            className="guide-prediction",
        ),
        html.Details([html.Summary("Equivalent Python code"), *scripts], className="calc-python"),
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
