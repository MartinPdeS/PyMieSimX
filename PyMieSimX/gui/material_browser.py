"""Inspect PyOptik data before applying a material to the current simulation."""

import numpy as np
import plotly.graph_objects as go
from PyMieSim.units import ureg
from PyOptik import load_material
from PyMieSimX.gui.material_catalog import _catalog, ensure_material_catalog, material_dropdown_options


def material_spectrum(*, identifier: str, wavelength_nm: float, lower_nm: float, upper_nm: float) -> dict:
    """Evaluate one supported dataset inside its published wavelength bounds.

    Parameters
    ----------
    identifier : str
        PyOptik page identifier from the selection list.
    wavelength_nm, lower_nm, upper_nm : float
        Vacuum wavelength for the readout and requested plot limits in nm.

    Returns
    -------
    dict
        Validity bounds in nm, sampled wavelengths and complex refractive
        indices, and a scalar probe value or None outside the dataset.
    """
    if identifier not in {option["value"] for option in material_dropdown_options()}:
        raise ValueError("Select an available material.")
    if not np.all(np.isfinite([wavelength_nm, lower_nm, upper_nm])) or not (0 < lower_nm < upper_nm and wavelength_nm > 0):
        raise ValueError("Use positive wavelengths with the lower limit below the upper limit.")
    model = load_material(name=identifier, catalog=_catalog(path=ensure_material_catalog()))
    minimum, maximum = model.wavelength_bound.to("nm").magnitude
    start, stop = max(lower_nm, minimum), min(upper_nm, maximum)
    if start >= stop:
        raise ValueError(f"{identifier} has data from {minimum:g} to {maximum:g} nm. Adjust the plot limits.")
    # Keep unit round trips at published endpoints inside the tabulated range.
    wavelengths = np.linspace(np.nextafter(start, stop), np.nextafter(stop, start), 301)
    probe = None
    if minimum <= wavelength_nm <= maximum:
        wavelengths = np.append(wavelengths, np.clip(wavelength_nm, np.nextafter(minimum, maximum), np.nextafter(maximum, minimum)))
    indices = np.asarray(model.compute_refractive_index(wavelengths * ureg.nm), dtype=complex)
    if not np.isfinite(indices).all():
        raise ValueError(f"No finite refractive index for {identifier} in this interval.")
    if len(wavelengths) > 301:
        probe = indices[-1]
        wavelengths, indices = wavelengths[:-1], indices[:-1]
    return {"minimum": minimum, "maximum": maximum, "wavelengths": wavelengths, "indices": indices, "probe": probe}


def register_material_browser(app) -> None:
    """Connect the comparison panel to currently mounted optical fields."""
    from dash import ALL, Input, Output, State, dcc, html, set_props
    from dash.exceptions import PreventUpdate
    from plotly.subplots import make_subplots

    @app.callback(Output("material-browser", "children"), Input("browse-materials", "n_clicks"))
    def _open_materials(clicks):
        if not clicks or clicks % 2 == 0:
            return None
        options = material_dropdown_options()
        if not options:
            return html.P("No optical datasets available. Install the PyOptik catalog to browse materials.")
        return [
            html.Div(className="material-controls", children=[
                html.Div([html.Label("Material"), dcc.Dropdown(id="browser-primary", options=options, value=options[0]["value"], clearable=False)]),
                html.Div([html.Label("Compare with"), dcc.Dropdown(id="browser-compare", options=options, placeholder="Optional material")]),
                *[html.Label([label, dcc.Input(id="browser-" + key, type="number", min=0, value=value, debounce=True)])
                  for key, label, value in (("lower", "From (nm)", 400), ("upper", "To (nm)", 1000), ("probe", "Probe (nm)", 632.8))],
            ]),
            html.Div(id="browser-readout", role="status"),
            dcc.Graph(id="browser-graph", config={"displaylogo": False, "displayModeBar": "hover"}),
            html.Div(className="material-apply", children=[
                html.Label("Apply first material to"),
                dcc.Dropdown(id="browser-target", clearable=False),
                html.Button("Apply material", id="browser-apply", n_clicks=0),
                html.Span(id="browser-status", role="status"),
            ]),
        ]

    @app.callback(
        Output("browser-graph", "figure"), Output("browser-readout", "children"),
        Input("browser-primary", "value"), Input("browser-compare", "value"),
        Input("browser-lower", "value"), Input("browser-upper", "value"),
        Input("browser-probe", "value"), Input("theme-store", "data"),
    )
    def _plot_materials(primary, comparison, lower, upper, probe, theme):
        figure = make_subplots(rows=1, cols=2, subplot_titles=("Refractive index n", "Extinction coefficient k"))
        dark = (theme or {}).get("theme") == "dark"
        figure.update_layout(
            template="plotly_dark" if dark else "plotly_white", height=265,
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            margin={"l": 45, "r": 18, "t": 35, "b": 45}, hovermode="x unified", showlegend=False,
        )
        figure.update_xaxes(title_text="λ (nm)")
        labels = {item["value"]: item["label"] for item in material_dropdown_options()}
        readout = []
        for identifier, color in zip(dict.fromkeys([primary, comparison]), ["#5b91ee", "#14a88f"]):
            if not identifier:
                continue
            try:
                if None in (lower, upper, probe):
                    raise ValueError("Enter both wavelength limits and a probe wavelength.")
                data = material_spectrum(identifier=identifier, wavelength_nm=probe, lower_nm=lower, upper_nm=upper)
            except (TypeError, ValueError, OSError, RuntimeError) as error:
                readout.append(html.Span(str(error), role="alert"))
                continue
            value = data["probe"]
            text = f"n = {value.real:.6g} · k = {value.imag:.6g}" if value is not None else "Probe outside data range"
            readout.append(html.Div([
                html.Strong(labels[identifier]), f" · {data['minimum']:g}–{data['maximum']:g} nm · {probe:g} nm → {text}",
            ], style={"borderLeft": f"4px solid {color}"}))
            for column, component in enumerate((data["indices"].real, data["indices"].imag), start=1):
                figure.add_scatter(x=data["wavelengths"], y=component, mode="lines", name=labels[identifier].split(" · ")[0],
                                   line={"color": color}, row=1, col=column)
        if figure.data and lower <= probe <= upper:
            figure.add_vline(x=probe, line_dash="dot", line_width=1, line_color="#899cb6")
        return figure, readout

    @app.callback(
        Output("browser-target", "options"), Output("browser-target", "value"),
        Input({"kind": "material-toggle", "section": ALL, "name": ALL}, "id"),
        Input("browser-primary", "value"),
    )
    def _material_targets(identifiers, primary):
        media = {item["value"] for item in material_dropdown_options(medium=True)}
        options = []
        for identifier in identifiers:
            name = identifier["name"]
            if name == "medium" and primary not in media:
                continue
            label = name.replace("_", " ").capitalize()
            if identifier["section"].endswith("detector"):
                label = "Detector medium"
            elif name == "material":
                label = "Particle material"
            options.append({"label": label, "value": identifier["section"] + ":" + name})
        return options, options[0]["value"] if options else None

    @app.callback(
        Output("browser-status", "children"),
        Input("browser-apply", "n_clicks"),
        State("browser-primary", "value"), State("browser-target", "value"),
        State({"kind": "material-toggle", "section": ALL, "name": ALL}, "id"),
        State({"kind": "material-toggle", "section": ALL, "name": ALL}, "n_clicks"),
        prevent_initial_call=True,
    )
    def _apply_material(clicks, primary, target, identifiers, counts):
        if not clicks:
            raise PreventUpdate
        for identifier, count in zip(identifiers, counts):
            if target != identifier["section"] + ":" + identifier["name"]:
                continue
            choices = material_dropdown_options(medium=identifier["name"] == "medium")
            if primary not in {option["value"] for option in choices}:
                break
            set_props({**identifier, "kind": "material-select"}, {"value": primary})
            if not (count or 0) % 2:
                set_props(identifier, {"n_clicks": (count or 0) + 1})
            return "Material applied. Select Run to recalculate."
        return "Select a compatible target."
