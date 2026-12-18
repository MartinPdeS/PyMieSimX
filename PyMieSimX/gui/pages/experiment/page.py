"""Parameter Scan page composition."""


from dash import dcc, html

from PyMieSimX.gui.components.cards import workspace_header
from PyMieSimX.gui.components.run_toolbar import run_actions

from PyMieSimX.gui.layout import PLOT_CONFIG, _plot_options_card, _x_axis_card, build_plot_options_sidebar, build_setup_toolbar

from .sections import build_detector_section, build_scatterer_section, build_source_section


def build_experiment_page(default_measure_options: list[str], plot_settings: dict | None = None, simulation: dict | None = None):
    """Build the isolated Parameter Scan workspace."""
    settings = (plot_settings or {}).get("parameter_sweep", {})
    projection = (simulation or {}).get("controls", {}).get("plot-experiment-projection", "cartesian")
    projection_options = [{"label": "Cartesian", "value": "cartesian"}, {"label": "Polar", "value": "polar"}] if projection == "polar" else None
    initial_plot_options = _plot_options_card("experiment", settings, projection=projection, projection_options=projection_options)
    return html.Div(
        className="tab-content-stack experiment-tab-content",
        children=[
            workspace_header("Parameter sweep", materials=True),
            html.Section(id="material-browser"),
            dcc.Store(id="experiment-right-sidebar-active", data=None),
            build_setup_toolbar(
                panel_group_id="experiment-right-sidebar",
                tabs=[
                    {"sketch": "source", "detail": "experiment-source-detail", "tab_id": "experiment-tab-source", "panel_id": "experiment-panel-source", "label": "Source", "color": "yellow", "content": build_source_section()},
                    {"sketch": "scatterer", "detail": "experiment-scatterer-detail", "tab_id": "experiment-tab-scatterer", "panel_id": "experiment-panel-scatterer", "label": "Scatterer", "color": "blue", "content": build_scatterer_section()},
                    {"sketch": "detector", "tab_id": "experiment-tab-detector", "panel_id": "experiment-panel-detector", "label": "Detector", "color": "cyan", "content": build_detector_section()},
                ],
            ),
            html.Div(build_plot_options_sidebar("experiment-plot-options-container", initial_plot_options), hidden=True),
            html.Section(
                id="configure",
                className="workspace",
                children=[
                    dcc.Store(id="experiment-job"),
                    dcc.Interval(id="experiment-job-poll", interval=500, n_intervals=0, disabled=True),
                    html.Section(
                        className="result-column",
                        children=[
                            html.Div(className="bench-controls", children=[
                                _x_axis_card(default_measure_options),
                                html.Div(id="experiment-run-status", role="status", className="run-feedback"),
                                run_actions(path="/experiment", export_id="export-csv"),
                            ]),
                            html.Section(className="panel graph-panel", children=[dcc.Loading(id="result-graph-loading", type="circle", color="#4f8df7", custom_spinner=html.Div("Computing…", className="plot-computing-indicator"), delay_show=150, delay_hide=150, children=dcc.Graph(id="result-graph", config=PLOT_CONFIG))]),
                        ],
                    ),
                ],
            ),
        ],
    )
