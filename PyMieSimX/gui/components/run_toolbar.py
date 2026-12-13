"""Shared run controls for simulation workspaces and calculators."""

from dash import html
from PyMieSimX.gui.sharing import RUN_BUTTONS, sharing_controls


def run_actions(*, path: str, export_id: str) -> html.Div:
    """Build the split Run button and its sharing and export menu."""
    return split_run_button(
        button_id=RUN_BUTTONS[path],
        menu_id=f"{path.strip('/')}-run-actions",
        actions=[
            sharing_controls(path),
            html.Button([html.Span("⤓", className="toolbar-button-icon", **{"aria-hidden": "true"}), "Export CSV"],
                        id=export_id, n_clicks=0, disabled=True, className="toolbar-button toolbar-button-secondary"),
        ],
    )


def split_run_button(*, button_id, menu_id: str, actions: list) -> html.Div:
    """Build the workspace Run button with the supplied menu actions."""
    return html.Div(className="graph-toolbar bench-run-controls", children=[
        html.Button([html.Span("▶", className="toolbar-button-icon", **{"aria-hidden": "true"}), "Run"],
                    id=button_id, n_clicks=0, disabled=False, className="toolbar-button toolbar-button-primary"),
        html.Details(className="bench-run-menu", children=[
            html.Summary(id=menu_id, title="More simulation actions",
                         **{"aria-label": "More simulation actions"}),
            html.Div(className="bench-run-actions", children=actions),
        ]),
    ])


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
        html.Div(className="run-feedback", role="status", children=[
            html.Div(id=status_id),
            html.Span("Running…", className="run-busy-message", hidden=True),
        ]),
        run_actions(path=path, export_id=export_id),
    ])
