"""Shared run controls for the three simulation workspaces."""

from dash import html
from PyMieSimX.gui.sharing import RUN_BUTTONS, sharing_controls


def run_toolbar(*, path: str, export_id: str, status_id: str) -> html.Div:
    """Build the run, export, and sharing controls with inline status feedback.

    Parameters
    ----------
    path : str
        Workspace route used for running and sharing the simulation.
    export_id, status_id : str
        Dash component IDs for the export button and status callback.

    Returns
    -------
    html.Div
        Toolbar with a stable action group and a wrapping status region.
    """
    return html.Div(className="run-toolbar", children=[
        html.Div(className="graph-toolbar", children=[
            html.Button([html.Span("▶", className="toolbar-button-icon", **{"aria-hidden": "true"}), "Run"],
                        id=RUN_BUTTONS[path], n_clicks=0, disabled=False, className="toolbar-button toolbar-button-primary"),
            html.Button([html.Span("⤓", className="toolbar-button-icon", **{"aria-hidden": "true"}), "Export CSV"],
                        id=export_id, n_clicks=0, disabled=True, className="toolbar-button toolbar-button-secondary"),
            sharing_controls(path),
        ]),
        html.Div(className="run-feedback", role="status", children=[
            html.Div(None if path == "/experiment" else "Ready to run", id=status_id),
            html.Span("Running…", className="run-busy-message", hidden=True),
        ]),
    ])
