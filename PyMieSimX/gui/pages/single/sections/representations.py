"""Representation controls section."""

from dash import dcc, html
from PyMieSimX.gui.components import Card
from PyMieSimX.gui.defaults import DEFAULT_WORKSPACE_SETTINGS


def projection_options(*, representation: str) -> list[dict[str, str]]:
    """Return the projections available for the selected representation."""
    if representation == "s1s2":
        return [{"label": "2D plot", "value": "2d"}, {"label": "Polar 1D", "value": "polar_1d"}]
    options = [{"label": "2D heatmap", "value": "2d"}]
    if representation in {"stokes", "stokes_q", "stokes_u", "stokes_v", "spf", "farfields"}:
        options.extend([{"label": "3D sphere", "value": "3d"}, {"label": "3D radial surface", "value": "3d_radial"}])
    return options


def build_representation_section(*, representation: str | None = None, projection: str | None = None):
    """Build the representation, projection and sampling controls for one run."""
    defaults = DEFAULT_WORKSPACE_SETTINGS["particle_explorer"]
    representation = representation or defaults["representation"]
    return html.Section(
        id="single-representation-card",
        className=Card.classes(color="blue", extra="workflow-card representation-card"),
        children=[
            html.Div(
                id="single-representation-body",
                className="workflow-card-body representation-card-body",
                children=[
                    html.Div(id="single-nearfield-availability-alert", className="nearfield-availability-alert", style={"display": "none"}),
                    html.Div(
                        className="representation-controls-row",
                        children=[
                            html.Div(className="field-block representation-field", children=[html.Label("Representation", htmlFor="single-representation"), dcc.Dropdown(id="single-representation", className="dashboard-dropdown", options=[{"label": "S1 / S2 amplitudes", "value": "s1s2"}, {"label": "Stokes I intensity", "value": "stokes"}, {"label": "Stokes Q", "value": "stokes_q"}, {"label": "Stokes U", "value": "stokes_u"}, {"label": "Stokes V", "value": "stokes_v"}, {"label": "Scattering phase function", "value": "spf"}, {"label": "Far-field intensity", "value": "farfields"}, {"label": "Near-field |E|", "value": "nearfields"}, {"label": "Near-field Ex", "value": "nearfields_ex"}, {"label": "Near-field Ey", "value": "nearfields_ey"}, {"label": "Near-field Ez", "value": "nearfields_ez"}], value=representation, clearable=False, searchable=False, optionHeight=38, maxHeight=400, persistence=True, persistence_type="session")]),
                            html.Div(
                                className="field-block projection-field",
                                children=[
                                    html.Label("Projection", htmlFor="single-projection"),
                                    dcc.Dropdown(
                                        id="single-projection", className="dashboard-dropdown",
                                        options=projection_options(representation=representation),
                                        value=projection or defaults["projection"], clearable=False, searchable=False,
                                        optionHeight=38, maxHeight=170, persistence=True, persistence_type="session",
                                    ),
                                ],
                            ),
                            html.Div(className="field-block sampling-field", children=[html.Label("Angular sampling", htmlFor="single-sampling"), dcc.Input(id="single-sampling", type="text", inputMode="numeric", value=str(DEFAULT_WORKSPACE_SETTINGS["particle_explorer"]["sampling"]), placeholder=str(DEFAULT_WORKSPACE_SETTINGS["particle_explorer"]["sampling"]), debounce=True, className="field-input", persistence=True, persistence_type="session")]),
                            html.Div(
                                id="single-nearfield-controls-row",
                                className="nearfield-controls-row",
                                children=[
                                    html.Div(id="single-nearfield-mode-field", className="field-block nearfield-control", children=[html.Label("Abs", htmlFor="single-nearfield-mode"), dcc.Checklist(id="single-nearfield-mode", options=[{"label": "", "value": "absolute"}], value=["absolute"], className="nearfield-switch", persistence=True, persistence_type="session")]),
                                    html.Div(id="single-nearfield-incident-field", className="field-block nearfield-control", children=[html.Label("Incident field", htmlFor="single-include-incident-field"), dcc.Checklist(id="single-include-incident-field", options=[{"label": "", "value": "include"}], value=["include"], className="nearfield-switch", persistence=True, persistence_type="session")]),
                                ],
                            ),
                        ],
                    ),
                ],
            ),
        ],
    )
