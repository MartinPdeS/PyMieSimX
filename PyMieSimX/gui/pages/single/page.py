"""Single-particle page composition."""

from dash import dcc, html

from PyMieSimX.gui.components.run_toolbar import run_toolbar
from PyMieSimX.gui.components.cards import workspace_header

from PyMieSimX.gui.defaults import DEFAULT_WORKSPACE_SETTINGS
from PyMieSimX.gui.layout import PLOT_CONFIG, _plot_options_card, build_plot_options_sidebar, build_setup_toolbar

from .sections import build_representation_section, build_scatterer_section, build_source_section


def build_single_page(plot_settings: dict | None = None, simulation: dict | None = None, *, empty_figure=None):
    """Build the single page from independent setup and plot sections."""
    controls = (simulation or {}).get("controls", {})
    representation = controls.get("single-representation", DEFAULT_WORKSPACE_SETTINGS["particle_explorer"]["representation"])
    projection = controls.get("single-projection", DEFAULT_WORKSPACE_SETTINGS["particle_explorer"]["projection"])
    initial_plot_options = _plot_options_card("single", plot_settings or {}, representation=representation, projection=projection)
    return html.Div(
        className="tab-content-stack single-tab-content",
        children=[
            workspace_header("Single scatterer", materials=True),
            html.Section(id="material-browser"),
            dcc.Store(id="single-empty-figure", data=empty_figure),
            dcc.Store(id="single-right-sidebar-active", data=None),
            build_setup_toolbar(
                panel_group_id="single-right-sidebar",
                tabs=[
                    {"sketch": "source", "detail": "single-source-detail", "tab_id": "single-tab-source", "panel_id": "single-panel-source", "label": "Source", "color": "yellow", "content": build_source_section()},
                    {"sketch": "scatterer", "detail": "single-scatterer-detail", "tab_id": "single-tab-scatterer", "panel_id": "single-panel-scatterer", "label": "Scatterer", "color": "blue", "content": build_scatterer_section()},
                    {"sketch": "plot", "tab_id": "single-tab-plot-options", "panel_id": "single-panel-plot-options", "label": "Plot options", "color": "purple", "content": build_plot_options_sidebar("single-plot-options-container", initial_plot_options)},
                ],
            ),
            html.Section(
                className="single-workspace",
                children=[
                    html.Section(
                        className="result-column",
                        children=[
                            run_toolbar(path="/single", export_id="export-single-csv", status_id="single-run-status"),
                            build_representation_section(representation=representation, projection=projection),
                            html.Div(id="analysis-grid", className="analysis-grid", children=[
                                html.Section(className="analysis-pane setup-preview", children=[
                                    html.H2([
                                        "Optical setup",
                                        html.Button("⤢", id="expand-setup", title="Expand or restore optical setup", **{"aria-label": "Expand or restore optical setup"}),
                                    ]),
                                    dcc.Loading(html.Div(id="system-preview"), delay_show=300),
                                ]),
                                html.Div(id="analysis-divider", role="separator", tabIndex=0, title="Drag to resize · Double-click to reset",
                                         **{"aria-label": "Optical setup width", "aria-orientation": "vertical", "aria-valuemin": 30, "aria-valuemax": 65, "aria-valuenow": 38}),
                                html.Section(className="panel graph-panel single-graph-panel analysis-pane", children=[
                                    html.H2([
                                        "Analysis",
                                        html.Button("⤢", id="expand-result", title="Expand or restore analysis", **{"aria-label": "Expand or restore analysis"}),
                                    ]),
                                    dcc.Loading(
                                        id="single-graph-loading", type="circle", color="#4f8df7",
                                        custom_spinner=html.Div("Computing…", className="plot-computing-indicator"),
                                        delay_show=150, delay_hide=150,
                                        children=dcc.Graph(id="single-graph", config=PLOT_CONFIG),
                                    ),
                                ]),
                            ]),
                        ],
                    ),
                ],
            ),
        ],
    )
