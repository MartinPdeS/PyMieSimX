"""Translate bounded calculator inputs to standard PyMieSimX simulations."""

from dataclasses import dataclass
from math import pi
import numpy as np
import plotly.graph_objects as go
from PyMieSimX.api import (
    build_single_figure,
    compute_population_optics,
    export_population_to_csv,
    export_result_to_csv,
    export_single_result_to_csv,
    run_experiment,
)
from PyMieSimX.gui.calculator_examples import python_example
from PyMieSimX.gui.calculators import MIE, RAYLEIGH, SHELL, EFFICIENCY, DETECTOR, POPULATION, PHASE, parse_inputs
from PyMieSimX.gui.sharing import control_key, encode_simulation


@dataclass(kw_only=True)
class Calculation:
    """Plot, headline quantities, CSV text, advanced workspace URL and reproducible Python."""

    figure: go.Figure
    metrics: dict
    csv: str
    advanced: str
    code: str


def workspace_link(*, route, settings, axis=None):
    """Encode the same simulation in the dashboard's versioned sharing format."""
    controls = {}
    if route == "/population":
        controls = {
            "population-" + key.removesuffix("_nm").replace("_", "-"): str(value)
            for key, value in settings.items()
            if key not in ("material", "medium")
        }
        sections = {"population": {key: settings[key] for key in ("material", "medium")}}
    else:
        prefix = "single-" if route == "/single" else ""
        sections = {}
        for section in ("source", "scatterer", "detector"):
            if section + "_type" in settings:
                controls[prefix + section + "-type"] = settings[section + "_type"]
                sections[prefix + section] = settings[section + "_values"]
        if prefix:
            for field in ("sampling", "projection", "representation"):
                controls[prefix + field] = str(settings[field])
        else:
            controls["measure-select"] = settings["measure"]
            controls["plot-experiment-projection"] = "cartesian"
            if axis:
                controls["x-axis-select"] = axis
    for section, fields in sections.items():
        for key, value in fields.items():
            controls[control_key({"kind": "field", "section": section, "name": key})] = str(value)
    return route + "?simulation=" + encode_simulation({"v": 1, "page": route, "controls": controls})


def experiment_settings(*, path, values):
    """Build one fixed-size grid using nanometres, degrees and watts."""
    number = {key: str(value) for key, value in values.items()}
    material = number.get("index")
    if path == MIE:
        material += "+" + number["loss"] + "j"
    sphere = dict(diameter=number.get("diameter"), material=material, medium=number["medium"])
    source = dict(wavelength=number["wavelength"], polarization="0", amplitude="1")
    settings = dict(
        source_type="PlaneWaveSet",
        source_values=source,
        scatterer_type="SphereSet",
        scatterer_values=sphere,
        detector_type="None",
        detector_values={},
        measure=["Qsca"],
    )
    axis = None
    if path == MIE:
        settings["measure"] = ["Qsca", "Qabs", "Qext"]
    elif path == SHELL:
        axis = "shell_thickness"
        settings.update(
            scatterer_type="CoreShellSet",
            scatterer_values=dict(
                core_diameter=number["core"],
                shell_thickness=f"1:{number['thickness']}:101",
                core_material=number["core_index"],
                shell_material=number["shell_index"],
                medium=number["medium"],
            ),
            measure=["Csca"],
        )
    elif path == RAYLEIGH:
        axis = "diameter"
        sphere[axis] = f"{number['start']}:{number['stop']}:421"
    elif path == EFFICIENCY:
        axis = number["axis"]
        if axis == "diameter":
            sphere[axis] = f"10:{number[axis]}:201"
        else:
            source[axis] = f"300:{number[axis]}:201"
    elif path == DETECTOR:
        axis = "numerical_aperture"
        settings.update(
            source_type="GaussianSet",
            source_values=dict(
                wavelength=number["wavelength"],
                polarization="0",
                numerical_aperture="0.2",
                optical_power=str(values["power"] / 1000),
            ),
            detector_type="PhotodiodeSet",
            detector_values=dict(
                numerical_aperture=f"0.05:{number['aperture']}:86",
                gamma_offset="0",
                phi_offset=number["angle"],
                sampling="2000",
                medium=number["medium"],
            ),
            measure=["coupling"],
        )
    return settings, axis


def calculate(*, path, values):
    """Run a bounded public calculator and prepare presentation data.

    Parameters
    ----------
    path : str
        Canonical calculator route.
    values : dict
        Scalar inputs in nm, degrees and mW. Indices and apertures are dimensionless.

    Returns
    -------
    Calculation
        One result shared by the graph, export and advanced simulation.
    """
    values = parse_inputs(path=path, values=values)
    figure = go.Figure()
    axis = None
    if path == PHASE:
        route = "/single"
        settings = dict(
            source_type="PlaneWave",
            source_values=dict(
                wavelength=str(values["wavelength"]), amplitude="1", polarization=str(values["polarization"])
            ),
            scatterer_type="Sphere",
            scatterer_values=dict(
                diameter=str(values["diameter"]), material=str(values["index"]), medium=str(values["medium"])
            ),
            representation="spf",
            sampling=90,
            projection="3d_radial",
        )
        figure, _ = build_single_figure(**settings, plot_settings={"show_source": False})
        surface = figure.data[0]
        # Cartesian coordinates encode radius. Retain the angular grid for comparison and CSV.
        rows, columns = surface.surfacecolor.shape
        azimuth = np.linspace(-180, 180, columns)
        elevation = np.linspace(-90, 90, rows)
        surface.update(
            customdata=np.stack(np.meshgrid(azimuth, elevation), axis=-1),
            hovertemplate="Azimuth %{customdata[0]:.1f}°<br>Elevation %{customdata[1]:.1f}°<br>SPF %{surfacecolor:.4g}<extra></extra>",
            colorbar=dict(orientation="h", title="SPF", exponentformat="power", thickness=10, tickfont_size=10, len=0.85, y=0, yanchor="top"),
        )
        # Center the forward lobe without stretching the transverse dimensions.
        center = (surface.z.max() + surface.z.min()) / 2
        extent = 1.08 * np.sqrt(surface.x**2 + surface.y**2 + (surface.z - center)**2).max()
        figure.update_scenes(
            xaxis_range=[-extent, extent], yaxis_range=[-extent, extent],
            zaxis_range=[center - extent, center + extent],
            camera=dict(eye=dict(x=1.2, y=0.65, z=0.45), projection=dict(type="orthographic")),
            aspectmode="manual", aspectratio=dict(x=1.5, y=1.5, z=1.5), dragmode="orbit",
        )
        angular = go.Heatmap(x=azimuth, y=elevation, z=surface.surfacecolor)
        csv = export_single_result_to_csv({"figure": go.Figure(angular).to_plotly_json()})
        metrics = {
            "Size parameter": f"{pi * values['medium'] * values['diameter'] / values['wavelength']:.3g}",
            "Polarization": f"{values['polarization']:g}°",
            "Angular mesh": "90 × 90",
        }
    elif path == POPULATION:
        route = "/population"
        settings = dict(
            wavelength_nm=values["wavelength"],
            material=str(values["index"]),
            medium=str(values["medium"]),
            diameter_nm=values["median"],
            width=values["width"],
            concentration=values["density"],
            distribution="lognormal",
            sampling=64,
            concentration_basis="number",
        )
        result = compute_population_optics(**settings)
        csv = export_population_to_csv(result)
        properties = {row["parameter"]: row["value"] for row in result["results"]}
        metrics = {
            "Mean diameter": f"{properties['mean_diameter']:.4g} nm",
            "Mean Csca": f"{properties['mean_Csca']:.4g} nm²",
            "μs": f"{properties['mu_s']:.4g} mm⁻¹",
        }
        distribution = result["distribution"]
        figure.add_bar(x=distribution["diameters_nm"], y=distribution["number_fractions"], name="Number fraction")
        figure.update_xaxes(title="Diameter (nm)", type="log")
        figure.update_yaxes(title="Number fraction")
    else:
        route = "/experiment"
        settings, axis = experiment_settings(path=path, values=values)
        result = run_experiment(**settings)
        rows = result["rows"]
        # With no index contrast, residual powers are roundoff. Ranking them
        # would report a fictitious optimum for an invisible particle.
        matched = (
            values["core_index"] == values["shell_index"] == values["medium"]
            if path == SHELL
            else values["index"] == values["medium"] and values.get("loss", 0) == 0
        )
        if matched:
            for row in rows:
                for measure in settings["measure"]:
                    row[measure] = 0.0
        if path == MIE:
            metrics = {name: f"{rows[0][name]:.5g}" for name in settings["measure"]}
            figure.add_bar(
                x=["Scattering", "Absorption", "Extinction"],
                y=[rows[0][name] for name in metrics],
                marker_color=["#2379ba", "#dc802d", "#138575"],
            )
            figure.update_yaxes(title="Efficiency")
        else:
            column = result["parameter_columns"][0]
            x = np.array([row[column] for row in rows]) * (1 if path == DETECTOR else 1e9)
            measure = settings["measure"][0]
            scale, ylabel = {
                "Qsca": (1, "Scattering efficiency"),
                "Csca": (1e18, "Cross section (nm²)"),
                "coupling": (1e6, "Collected power (µW)"),
            }[measure]
            y = np.array([row[measure] for row in rows]) * scale
            xlabel = {
                "diameter": "Diameter (nm)",
                "wavelength": "Vacuum wavelength (nm)",
                "shell_thickness": "Radial thickness (nm)",
                "numerical_aperture": "Detector NA",
            }[axis]
            figure.add_scatter(x=x, y=y, name="Mie", mode="lines", line_width=3)
            figure.update_xaxes(title=xlabel)
            figure.update_yaxes(title=ylabel)
            unit = {SHELL: " nm²", DETECTOR: " µW"}.get(path, "")
            metrics = {
                "Start": f"{y[0]:.4g}{unit}",
                "End": f"{y[-1]:.4g}{unit}",
                "Peak at": f"{x[y.argmax()]:.4g}" + ("" if path == DETECTOR else " nm"),
            }
            if np.allclose(y, y[0], rtol=1e-10, atol=0):
                metrics["Peak at"] = "Flat scan"
            if path == RAYLEIGH:
                relative = values["index"] / values["medium"]
                size = pi * values["medium"] * x / values["wavelength"]
                rayleigh = 8 / 3 * size**4 * ((relative**2 - 1) / (relative**2 + 2)) ** 2
                error = np.divide(100 * abs(rayleigh - y), y, out=np.full_like(y, np.nan), where=y > 0)
                for row, approximation, difference in zip(rows, rayleigh, error, strict=True):
                    row.update(Qrayleigh=approximation, error_percent=difference)
                figure.add_scatter(x=x, y=rayleigh, mode="lines", name="Rayleigh", line_dash="dash")
                figure.update_yaxes(type="log", dtick=1, exponentformat="power")
                crossings = x[error > 5]
                metrics = {
                    "First error > 5%": f"{crossings[0]:.4g} nm" if crossings.size else "None sampled",
                    "Final x": f"{size[-1]:.3g}",
                    "Final error": f"{error[-1]:.3g}%",
                }
            for row, coordinate, value in zip(rows, x, y, strict=True):
                row.pop(column)
                row.pop(measure)
                row[xlabel] = coordinate
                row[ylabel] = value
        csv = export_result_to_csv(result)
    figure.update_layout(
        title=None,
        margin=dict(l=0, r=0, t=0, b=42) if path == PHASE else dict(l=52, r=22, t=18, b=55),
        autosize=True,
        colorway=["#2387bf", "#e38927"],
        hovermode="closest",
        legend=dict(orientation="h", y=1.02, yanchor="bottom"),
    )
    return Calculation(
        figure=figure,
        metrics=metrics,
        csv=csv,
        advanced=workspace_link(route=route, settings=settings, axis=axis),
        code=python_example(path=path, values=values, settings=settings, axis=axis),
    )
