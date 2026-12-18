"""Numerical series for the browser, independent of Python figure construction."""

from base64 import b64encode
import numpy as np
from plotly.colors import get_colorscale
from PyMieSim.units import ureg
from PyMieSimX.gui.computation import (
    _format_plot_value,
    _is_angular_unit,
    _polar_theta_degrees,
    _resolve_x_axis,
    export_result_to_csv,
    export_single_result_to_csv,
    single_samples,
)
from PyMieSimX.gui.models import ExperimentResult
from PyMieSimX.gui.parsing import parse_quantity_expression
from PyMieSimX.gui.source_overlay import source_traces


def single_chart(*, arguments: dict) -> dict:
    """Encode the solver grids as contiguous little-endian float64 samples.

    Parameters
    ----------
    arguments : dict
        Validated single-scatterer inputs and presentation preferences.

    Returns
    -------
    dict
        Row-major arrays, annotations, units and summary. Grid CSV is generated
        in the browser from the same arrays. Angles are in degrees.
    """
    inputs = {key: value for key, value in arguments.items() if key not in {"theme", "plot_settings"}}
    traces, layout, summary = single_samples(**inputs)
    first = traces[0]
    if first["type"] == "surface":
        angle = parse_quantity_expression(inputs["source_values"].get("polarization", "0"), ureg.degree)
        traces.extend(source_traces(source_type=inputs["source_type"], polarization=float(angle.to(ureg.radian).magnitude)))
    if isinstance(first.get("colorscale"), str):
        first["colorscale"] = get_colorscale(first["colorscale"])
    if "colorbar" in first:
        first["colorbar"]["title"] = {"text": first["colorbar"]["title"]}
    figure = {"data": traces, "layout": layout}
    csv = None if first["type"] in {"heatmap", "surface"} else export_single_result_to_csv({"figure": figure})
    for trace in traces:
        for key, values in trace.items():
            if isinstance(values, np.ndarray):
                array = np.ascontiguousarray(values, dtype="<f8")
                trace[key] = {"shape": ", ".join(map(str, array.shape)), "dtype": "f8", "bdata": b64encode(array).decode("ascii")}
    return {"figure": figure, "summary": summary, "csv": csv}


def scan_chart(*, result: ExperimentResult, x_axis: str | None, projection: str) -> dict:
    """Group scan samples into series, separating panels by physical unit.

    Parameters
    ----------
    result : ExperimentResult
        Completed sweep with all measures and original row order.
    x_axis : str or None
        Selected varying parameter or the first varying parameter by default.
    projection : str
        Polar charts require a degree or radian axis.

    Returns
    -------
    dict
        Plot series and the original tabular export in solver units. Only
        polar display coordinates are converted to degrees and sorted.
    """
    columns = result["parameter_columns"]
    axis = _resolve_x_axis(x_axis, columns) if columns else None
    units = result["units"]
    axis_unit = units.get(axis, "") if axis else ""
    if axis and not axis_unit:
        axis_unit = next((unit for key, unit in units.items() if key.rsplit(":", 1)[-1] == axis), "")
    polar = projection == "polar" and _is_angular_unit(axis_unit)
    variants = [key for key in columns if key != axis]
    groups: dict[tuple, list] = {}
    for row in result["rows"]:
        groups.setdefault(tuple(row[key] for key in variants), []).append(row)
    panels: dict[str, list[str]] = {}
    for measure in result.get("measures") or [result["measure"]]:
        panels.setdefault(units.get(measure, ""), []).append(measure)
    data = []
    layout = {"barmode": "group"}
    for index, (unit, measures) in enumerate(panels.items(), 1):
        suffix = str(index) if index > 1 else ""
        label = ", ".join(measures)
        layout["xaxis" + suffix] = {"title": {"text": (axis or "") + (f" [{axis_unit}]" if axis_unit else "")}}
        layout["yaxis" + suffix] = {"title": {"text": label + (f" [{unit}]" if unit and unit != "dimensionless" else "")}}
        for measure in measures:
            for keys, rows in groups.items():
                labels = [measure]
                for key, value in zip(variants, keys, strict=True):
                    labels.append(f"{key} = {_format_plot_value(value)} {units.get(key, '')}".strip())
                x = [row[axis] for row in rows] if axis else [0]
                y = [row[measure] for row in rows]
                trace = {"name": " · ".join(labels)}
                if polar:
                    theta = _polar_theta_degrees(x, axis_unit)
                    radius = np.asarray(y, dtype=float)
                    valid = np.isfinite(theta) & np.isfinite(radius)
                    theta, radius = theta[valid], radius[valid]
                    order = np.argsort(theta)
                    trace.update(type="scatterpolar", subplot="polar" + suffix, theta=theta[order].tolist(), r=radius[order].tolist())
                else:
                    trace.update(type="scatter" if axis else "bar", x=x, y=y, yaxis="y" + suffix)
                data.append(trace)
    return {"status": "succeeded", "figure": {"data": data, "layout": layout}, "rows": result["row_count"], "csv": export_result_to_csv(result)}
