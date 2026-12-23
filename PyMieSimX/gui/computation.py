"""Shared numerical implementation used by focused service modules."""


import logging
import json
from base64 import b64decode
from dataclasses import dataclass
from math import prod
from typing import Any, Dict

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from PyMieSim import HalfWavePlate, LinearPolarizer, QuarterWavePlate, ThreeLayerSphere, ThreeLayerSphereSet
from PyMieSim.experiment import Experiment
from PyMieSim.experiment.detector_set import CoherentModeSet, PhotodiodeSet
from PyMieSim.experiment.scatterer_set import CoreShellSet, InfiniteCylinderSet, SphereSet
from PyMieSim.experiment.source_set import GaussianPlaneWaveSet, PlaneWaveSet
from PyMieSim.single import scatterer as single_scatterer
from PyMieSim.single import source as single_source
from PyMieSim.single import Simulation
from PyMieSim.units import ureg

from PyMieSimX.gui.parsing import (
    parse_material_values,
    parse_mode_numbers,
    parse_numeric_expression,
    parse_polarization,
    parse_quantity_expression,
    serialize_value,
)
from PyMieSimX.gui.defaults import DEFAULT_PLOT_SETTINGS
from PyMieSimX.gui.models import ExperimentResult
from PyMieSimX.gui.source_overlay import SOURCE_META, add_source_overlay
from PyMieSimX.gui.schemas import (
    DETECTOR_FIELDS,
    SCATTERER_FIELDS,
    SINGLE_SCATTERER_FIELDS,
    SINGLE_SOURCE_FIELDS,
    SOURCE_FIELDS,
)


LOGGER = logging.getLogger(__name__)

MUELLER_ELEMENTS = ("M11", "M12", "M33", "M34")
STOKES_OUTPUTS = ("I", "Q", "U", "V")
ANGULAR_MEASURES = MUELLER_ELEMENTS + STOKES_OUTPUTS
NORMALIZATIONS = ("mie", "relative", "phase_function", "differential_cross_section")

MAX_SWEEP_COMBINATIONS = 50_000
MAX_RESULT_PAYLOAD_BYTES = 16 * 1024 * 1024
RESULT_PAYLOAD_WARNING_BYTES = 8 * 1024 * 1024
MAX_RESULT_FRAME_BYTES = 64 * 1024 * 1024

PYMIESIM_BLUE_BLACK_RED = [
    [0.000, "#7A90FF"],
    [0.339, "#0025B3"],
    [0.500, "#000000"],
    [0.758, "#C7030D"],
    [1.000, "#FF6E75"],
]


@dataclass(frozen=True)
class ValidationIssue:
    """A user-facing validation problem associated with an input field."""

    field: str
    message: str

    def as_dict(self) -> dict[str, str]:
        """Return a JSON-serializable representation for Studio state."""
        return {"field": self.field, "message": self.message}


class ExperimentValidationError(ValueError):
    """Raised when an experiment cannot safely be started from form values."""

    def __init__(self, issues: list[ValidationIssue]):
        self.issues = tuple(issues)
        super().__init__("; ".join(f"{issue.field}: {issue.message}" for issue in self.issues))


class ResultSizeLimitError(ValueError):
    """Raised when a result is too large to safely store in Studio state."""


@dataclass(frozen=True)
class ResultSizeEstimate:
    """Estimate of the serialized result payload size."""

    rows: int
    columns: int
    estimated_bytes: int
    warning: bool

    @property
    def display_size(self) -> str:
        """Return a compact human-readable estimate."""
        return _format_bytes(self.estimated_bytes)


def _nearfield_scatterer_shapes(nearfields: Any) -> list[dict[str, Any]]:
    """Return Plotly outlines matching PyMieSim's near-field plot geometry."""
    setup = getattr(nearfields, "setup", None)
    scatterer = getattr(setup, "scatterer", None)
    if scatterer is None or getattr(nearfields, "u", None) is None:
        return []

    def value_in_nanometers(value: Any) -> float:
        if hasattr(value, "to"):
            return float(value.to(ureg.nanometer).magnitude)
        if hasattr(value, "magnitude"):
            return float(value.magnitude)
        return float(value)

    def vector(name: str, default: tuple[float, float, float]) -> np.ndarray:
        return np.asarray(getattr(nearfields, name, default), dtype=float)

    u_values = np.asarray(nearfields.u.to(ureg.nanometer).magnitude, dtype=float)
    v_values = np.asarray(nearfields.v.to(ureg.nanometer).magnitude, dtype=float)
    plane_origin = vector("plane_origin", (0.0, 0.0, 0.0))
    plane_normal = vector("plane_normal", (0.0, 0.0, 1.0))
    plane_u_hat = vector("plane_u_hat", (0.0, 1.0, 0.0))
    plane_v_hat = vector("plane_v_hat", (-1.0, 0.0, 0.0))
    normal = plane_normal / np.linalg.norm(plane_normal)

    def projected_center() -> tuple[float, float, float]:
        signed_distance = float(np.dot(-plane_origin, normal))
        closest_point = -signed_distance * normal
        relative = closest_point - plane_origin
        return float(np.dot(relative, plane_u_hat)), float(np.dot(relative, plane_v_hat)), abs(signed_distance)

    core_diameter = getattr(scatterer, "core_diameter", None)
    shell_thickness = getattr(scatterer, "shell_thickness", None)
    if hasattr(scatterer, "inner_shell_thickness"):
        core_radius = 0.5 * value_in_nanometers(core_diameter)
        inner_radius = core_radius + value_in_nanometers(scatterer.inner_shell_thickness)
        outer_radius = inner_radius + value_in_nanometers(scatterer.outer_shell_thickness)
        radii = [
            (core_radius, "#ffd166", "dash", 1.5),
            (inner_radius, "#82eaff", "dot", 1.5),
            (outer_radius, "white", "solid", 2.0),
        ]
    elif core_diameter is not None and shell_thickness is not None:
        radii = [
            (0.5 * value_in_nanometers(core_diameter), "#ffd166", "dash", 1.5),
            (0.5 * value_in_nanometers(core_diameter) + value_in_nanometers(shell_thickness), "white", "solid", 2.0),
        ]
    else:
        diameter = getattr(scatterer, "diameter", None) or getattr(scatterer, "total_diameter", None)
        if diameter is None:
            return []
        radii = [(0.5 * value_in_nanometers(diameter), "white", "solid", 2.0)]

    shapes: list[dict[str, Any]] = []
    is_cylinder = scatterer.__class__.__name__ == "InfiniteCylinder"
    if is_cylinder:
        cylinder_axis = np.array([0.0, 1.0, 0.0])
        axis_normal_component = float(np.dot(cylinder_axis, normal))
        transverse_direction = np.cross(cylinder_axis, normal)
        transverse_norm = float(np.linalg.norm(transverse_direction))
        plane_offset = float(np.dot(plane_origin, normal))

        for radius, color, dash, width in radii:
            if abs(axis_normal_component) > 1e-12 and transverse_norm > 1e-12:
                center = (plane_offset / axis_normal_component) * cylinder_axis
                relative = center - plane_origin
                u0 = float(np.dot(relative, plane_u_hat))
                v0 = float(np.dot(relative, plane_v_hat))
                transverse_direction /= transverse_norm
                axis_in_plane = cylinder_axis - axis_normal_component * normal
                axis_in_plane /= np.linalg.norm(axis_in_plane)
                angle = np.arctan2(np.dot(transverse_direction, plane_v_hat), np.dot(transverse_direction, plane_u_hat))
                theta = np.linspace(0, 2 * np.pi, 96)
                points = np.column_stack(
                    [
                        u0 + radius * np.cos(theta) * np.cos(angle) - radius / abs(axis_normal_component) * np.sin(theta) * np.sin(angle),
                        v0 + radius * np.cos(theta) * np.sin(angle) + radius / abs(axis_normal_component) * np.sin(theta) * np.cos(angle),
                    ]
                )
                path = "M " + " L ".join(f"{u},{v}" for u, v in points) + " Z"
                shapes.append({"type": "path", "path": path, "line": {"color": color, "width": width, "dash": dash}, "fillcolor": "rgba(0,0,0,0)"})
            elif transverse_norm > 1e-12:
                distance = abs(plane_offset)
                if distance > radius:
                    continue
                half_width = np.sqrt(max(radius * radius - distance * distance, 0.0))
                base_point = plane_offset * normal
                transverse_direction /= transverse_norm
                relative = base_point - plane_origin
                center_u = float(np.dot(relative, plane_u_hat))
                center_v = float(np.dot(relative, plane_v_hat))
                transverse_u = float(np.dot(transverse_direction, plane_u_hat))
                transverse_v = float(np.dot(transverse_direction, plane_v_hat))
                axis_u = float(np.dot(cylinder_axis, plane_u_hat))
                axis_v = float(np.dot(cylinder_axis, plane_v_hat))
                span = max(abs(u_values[0]), abs(u_values[-1]), abs(v_values[0]), abs(v_values[-1])) * 2.0
                for sign in (-1.0, 1.0):
                    offset_u = center_u + sign * half_width * transverse_u
                    offset_v = center_v + sign * half_width * transverse_v
                    shapes.append({"type": "line", "x0": offset_u - span * axis_u, "x1": offset_u + span * axis_u, "y0": offset_v - span * axis_v, "y1": offset_v + span * axis_v, "line": {"color": color, "width": width, "dash": dash}})
        return shapes

    center_u, center_v, distance = projected_center()
    for radius, color, dash, width in radii:
        if distance <= radius:
            radius_in_plane = np.sqrt(max(radius * radius - distance * distance, 0.0))
            shapes.append({"type": "circle", "x0": center_u - radius_in_plane, "x1": center_u + radius_in_plane, "y0": center_v - radius_in_plane, "y1": center_v + radius_in_plane, "line": {"color": color, "width": width, "dash": dash}, "fillcolor": "rgba(0,0,0,0)"})
    return shapes

_POSITIVE_FIELDS = frozenset({
    "wavelength",
    "optical_power",
    "numerical_aperture",
    "amplitude",
    "diameter",
    "core_diameter",
    "shell_thickness",
    "sampling",
})


SOURCE_TYPES = {
    "GaussianSet": GaussianPlaneWaveSet,
    "PlaneWaveSet": PlaneWaveSet,
}

SCATTERER_TYPES = {
    "SphereSet": SphereSet,
    "InfiniteCylinderSet": InfiniteCylinderSet,
    "CoreShellSet": CoreShellSet,
    "ThreeLayerSphereSet": ThreeLayerSphereSet,
}

DETECTOR_TYPES = {
    "None": None,
    "PhotodiodeSet": PhotodiodeSet,
    "CoherentModeSet": CoherentModeSet,
}

SINGLE_SOURCE_TYPES = {"Gaussian": single_source.GaussianPlaneWave, "PlaneWave": single_source.PlaneWave}
SINGLE_SCATTERER_TYPES = {
    "Sphere": single_scatterer.Sphere,
    "InfiniteCylinder": single_scatterer.InfiniteCylinder,
    "CoreShell": single_scatterer.CoreShell,
    "ThreeLayerSphere": ThreeLayerSphere,
}

# PyMieSim exposes the same near-field representation for all single-scatterer
# geometries supported by the particle explorer.
NEARFIELD_SCATTERER_TYPES = frozenset(SINGLE_SCATTERER_TYPES)


def available_measures(scatterer_type: str, detector_type: str) -> list[str]:
    """Return measures valid for the selected experiment configuration."""
    LOGGER.debug("Computing available measures for scatterer=%s detector=%s", scatterer_type, detector_type)
    measures = list(SCATTERER_TYPES[scatterer_type].available_measure_list)

    if detector_type == "None":
        measures = [measure for measure in measures if measure != "coupling"]

        if scatterer_type in {"SphereSet", "CoreShellSet", "ThreeLayerSphereSet"}:
            measures.extend(ANGULAR_MEASURES)

    return measures


def build_source_set(source_type: str, raw_values: Dict[str, Any]) -> Any:
    """Build the selected source from raw Studio values."""
    LOGGER.debug("Building source %s with raw values: %s", source_type, raw_values)
    return SOURCE_TYPES[source_type](**_parse_section_fields(SOURCE_FIELDS[source_type], raw_values))


def build_scatterer_set(scatterer_type: str, raw_values: Dict[str, Any]) -> Any:
    """Build the selected scatterer from raw Studio values."""
    LOGGER.debug("Building scatterer %s with raw values: %s", scatterer_type, raw_values)
    return SCATTERER_TYPES[scatterer_type](**_parse_section_fields(SCATTERER_FIELDS[scatterer_type], raw_values))


def build_detector_set(detector_type: str, raw_values: Dict[str, Any]) -> Any:
    """Build the selected detector from raw Studio values."""
    LOGGER.debug("Building detector %s with raw values: %s", detector_type, raw_values)
    detector_class = DETECTOR_TYPES[detector_type]

    if detector_class is None:
        LOGGER.debug("Detector type is None; running detector-free experiment")
        return None

    return detector_class(**_parse_section_fields(DETECTOR_FIELDS[detector_type], raw_values))


def build_single_setup(
    *, source_type: str, source_values: Dict[str, Any], scatterer_type: str, scatterer_values: Dict[str, Any]
) -> Any:
    """Build a single-scatterer setup from the representation tab fields."""
    source_inputs = _parse_section_fields(SINGLE_SOURCE_FIELDS[source_type], source_values)
    particle_inputs = _parse_section_fields(SINGLE_SCATTERER_FIELDS[scatterer_type], scatterer_values)
    source = SINGLE_SOURCE_TYPES[source_type](**source_inputs)
    scatterer = SINGLE_SCATTERER_TYPES[scatterer_type](**particle_inputs)
    try:
        return Simulation(scatterer=scatterer, source=source)
    except IndexError as error:
        # Pybind11 translates the native material's std::out_of_range to IndexError.
        wavelength = source_inputs["wavelength"]
        for material in particle_inputs.values():
            if getattr(material, "allow_extrapolation", True):
                continue
            bounds = getattr(material, "wavelength_bound", None)
            if bounds is None:
                bounds = material.wavelengths
            if len(bounds) and not bounds[0] <= wavelength <= bounds[-1]:
                limits = bounds.to("nm").magnitude
                raise ValueError(
                    f"{wavelength.to('nm').magnitude:g} nm is outside the range for {material.name}. "
                    f"Choose {limits[0]:g}–{limits[-1]:g} nm or change the material."
                ) from error
        raise


def _angular_values(*, response: Any, measures: list[str], stokes: Any) -> dict[str, np.ndarray]:
    """Extract independent matrix elements or transformed I, Q, U, V along the final angular axis."""
    values = {}
    transformed = None
    for name in measures:
        if name in MUELLER_ELEMENTS:
            values[name] = getattr(response, name).magnitude
        else:
            if transformed is None:
                transformed = response.apply(stokes=parse_numeric_expression(stokes)).magnitude
            values[name] = transformed[..., STOKES_OUTPUTS.index(name)]
        if not np.all(np.isfinite(values[name])):
            raise ValueError("Undefined Mueller normalization for this scattering response. Try Mie normalization.")
    return values


def single_samples(
    *,
    source_type: str,
    source_values: Dict[str, Any],
    scatterer_type: str,
    scatterer_values: Dict[str, Any],
    representation: str,
    sampling: int,
    normalization: str = "mie",
    stokes: Any = "1,0,0,0",
    projection: str = "3d_radial",
    nearfield_mode: str = "absolute",
    include_incident_field: bool = True,
) -> tuple[list[dict], dict, dict[str, str]]:
    """Compute full-resolution plot samples shared by Studio and the Python API.

    Parameters
    ----------
    source_type, scatterer_type, representation, projection : str
        Model and display selections from the single-scatterer workspace.
    source_values, scatterer_values : dict
        Model inputs in the units of the corresponding schema fields.
    sampling : int
        Number of points per axis, bounded to 24 through 300.
    normalization : str
        Mueller normalization, one of mie, relative, phase_function or differential_cross_section.
    stokes : array-like or str
        Dimensionless incident I, Q, U, V in the scattering plane for mueller_stokes.
    nearfield_mode : str
        Absolute magnitude or real part of the selected field.
    include_incident_field : bool
        Include the incident field in near-field calculations.

    Returns
    -------
    tuple
        Series with NumPy arrays, axis and overlay metadata, and run summary.
        Field grids are indexed by row then column.
    """
    setup = build_single_setup(
        source_type=source_type,
        source_values=source_values,
        scatterer_type=scatterer_type,
        scatterer_values=scatterer_values,
    )
    sampling = max(24, min(int(sampling), 300))
    data = []
    layout = {}

    if representation in {"mueller", "mueller_stokes"}:
        if scatterer_type == "InfiniteCylinder":
            raise ValueError("Mueller matrices require a spherical particle.")
        response = setup.mueller_matrix(sampling=sampling, normalization=normalization)
        outputs = MUELLER_ELEMENTS if representation == "mueller" else STOKES_OUTPUTS
        values = _angular_values(response=response, measures=list(outputs), stokes=stokes)
        for name, curve in values.items():
            data.append(dict(type="scatter", x=response.angles.m_as("degree"), y=curve, mode="lines", name=name))
        title = "Mueller matrix" if representation == "mueller" else "Scattered Stokes vector"
        layout["xaxis"] = {"title": {"text": "Scattering angle [degree]"}}
        layout["yaxis"] = {"title": {"text": f"{title} [{response.units:~}]" if response.units != ureg.dimensionless else title}}
    elif representation == "s1s2":
        angles = np.linspace(-np.pi, np.pi, sampling) * ureg.radian
        s1, s2 = setup.get_s1s2(angles=angles)
        x = angles.to(ureg.degree).magnitude
        if projection == "polar_1d":
            data.append(dict(type="scatterpolar", theta=x, r=np.abs(s1.magnitude), mode="lines", name="|S1|"))
            data.append(dict(type="scatterpolar", theta=x, r=np.abs(s2.magnitude), mode="lines", name="|S2|"))
            layout.update(polar={"angularaxis": {"direction": "counterclockwise", "rotation": 90}, "radialaxis": {"title": {"text": ""}}})
        else:
            data.append(dict(type="scatter", x=x, y=np.abs(s1.magnitude), mode="lines", name="|S1|"))
            data.append(dict(type="scatter", x=x, y=np.abs(s2.magnitude), mode="lines", name="|S2|"))
            layout.setdefault("xaxis", {})["title"] = {"text": "Scattering angle [degree]"}
            layout.setdefault("yaxis", {})["title"] = {"text": f"Amplitude [{_unit_label(s1, 'meter')}]"}
        layout.update(meta={"polar_axis_unit": "degree"})
        title = "S1 / S2 scattering amplitudes"
    elif representation.startswith("nearfields"):
        nearfield_components = {
            "nearfields": "|E|",
            "nearfields_ex": "Ex",
            "nearfields_ey": "Ey",
            "nearfields_ez": "Ez",
        }
        component = nearfield_components.get(representation, "|E|")
        nearfields = setup.nearfields()
        field_type = "total" if include_incident_field else "scattered"
        field = nearfields.compute(component, type=field_type, sampling=sampling)[component]
        complex_values = np.asarray(field, dtype=complex)
        is_absolute = nearfield_mode != "real"
        values = np.abs(complex_values) if is_absolute else complex_values.real
        signed = not is_absolute and component != "|E|"
        colorscale = PYMIESIM_BLUE_BLACK_RED if signed else "Inferno"
        x = np.asarray(nearfields.u.to(ureg.nanometer).magnitude, dtype=float)
        y = np.asarray(nearfields.v.to(ureg.nanometer).magnitude, dtype=float)
        # PyMieSim indexes fields as (u, v); the chart indexes z as (y, x).
        heatmap_kwargs = {"x": x, "y": y, "z": values.T, "colorscale": colorscale, "colorbar": {"title": "V/m"}}
        if signed:
            maximum = float(np.max(np.abs(values)))
            maximum = maximum if maximum > 0 else 1.0
            heatmap_kwargs.update(zmin=-maximum, zmax=maximum, zmid=0)
        data.append(dict(type="heatmap", **heatmap_kwargs))
        layout.update(shapes=_nearfield_scatterer_shapes(nearfields))
        layout.update(yaxis={"scaleanchor": "x", "scaleratio": 1})
        layout.setdefault("xaxis", {})["title"] = {"text": "Plane u [nanometer]"}
        layout.setdefault("yaxis", {})["title"] = {"text": "Plane v [nanometer]"}
        value_label = "|" if nearfield_mode != "real" else "Re("
        value_suffix = "|" if nearfield_mode != "real" else ")"
        field_label = "total" if include_incident_field else "scattered"
        title = f"{field_label.title()} near-field {value_label}{component.strip('|')}{value_suffix}"
    else:
        if representation == "stokes" or representation.startswith("stokes_"):
            representation_object = setup.stokes(sampling=sampling)
            field = representation.rsplit("_", 1)[-1].upper() if "_" in representation else "I"
            quantity = getattr(representation_object, field)
            values = quantity.magnitude
            value_label = f"Stokes {field}"
        elif representation == "spf":
            representation_object = setup.spf(sampling=sampling)
            field = "SPF"
            quantity = representation_object.SPF
            values = getattr(quantity, "magnitude", quantity)
            value_label = "Scattering intensity"
        elif representation == "farfields":
            representation_object = setup.farfields(sampling=sampling)
            field = "total_intensity"
            quantity = np.abs(representation_object.E_phi) ** 2 + np.abs(representation_object.E_theta) ** 2
            values = quantity.magnitude
            value_label = "Intensity"
        else:
            raise ValueError(f"Representation '{representation}' is not supported by Studio.")

        values = np.asarray(values)
        value_unit = _unit_label(quantity, "dimensionless")
        if values.ndim == 2:
            azimuth = np.linspace(-180.0, 180.0, values.shape[1])
            polar = np.linspace(-90.0, 90.0, values.shape[0])
            if projection in {"3d", "3d_radial"}:
                azimuth_grid, polar_grid = np.meshgrid(np.deg2rad(azimuth), np.deg2rad(polar))
                sphere_x = np.cos(polar_grid) * np.cos(azimuth_grid)
                sphere_y = np.cos(polar_grid) * np.sin(azimuth_grid)
                sphere_z = np.sin(polar_grid)
                surface_values = np.abs(values)
                if projection == "3d_radial":
                    maximum = float(np.nanmax(surface_values)) if surface_values.size else 0.0
                    radius = surface_values / maximum if maximum > 0.0 else np.ones_like(surface_values)
                    surface_x = sphere_x * radius
                    surface_y = sphere_y * radius
                    surface_z = sphere_z * radius
                else:
                    surface_x, surface_y, surface_z = sphere_x, sphere_y, sphere_z
                data.append(dict(type="surface", x=surface_x, y=surface_y, z=surface_z, surfacecolor=surface_values, colorscale="Viridis", colorbar={"title": value_unit}))
                layout.update(
                    scene={
                        "xaxis": {"title": "x", "range": [-1, 1]},
                        "yaxis": {"title": "y", "range": [-1, 1]},
                        "zaxis": {"title": "z", "range": [-1, 1]},
                        "aspectmode": "cube",
                    }
                )
            else:
                data.append(dict(type="heatmap", x=azimuth, y=polar, z=values, colorscale="Viridis", colorbar={"title": value_unit}))
                layout.setdefault("xaxis", {})["title"] = {"text": "Azimuth angle [degree]"}
                layout.setdefault("yaxis", {})["title"] = {"text": "Polar angle [degree]"}
        else:
            data.append(dict(type="scatter", y=values.ravel(), mode="lines", name=field))
            layout.setdefault("xaxis", {})["title"] = {"text": "Scattering angle [degree]"}
            layout.setdefault("yaxis", {})["title"] = {"text": f"{value_label} [{value_unit}]"}
        title = f"{value_label} representation" if representation.startswith("stokes") else f"{representation.title()} representation"

    layout["title"] = title
    label = title if representation in {"mueller", "mueller_stokes"} else representation.upper()
    return data, layout, {"Representation": label, "Sampling": str(sampling), "Scatterer": scatterer_type}


def build_single_figure(
    *,
    source_type: str,
    source_values: Dict[str, Any],
    scatterer_type: str,
    scatterer_values: Dict[str, Any],
    representation: str,
    sampling: int,
    normalization: str = "mie",
    stokes: Any = "1,0,0,0",
    projection: str = "3d_radial",
    nearfield_mode: str = "absolute",
    include_incident_field: bool = True,
    plot_settings: dict[str, Any] | None = None,
    theme: str = "light",
) -> tuple[go.Figure, dict[str, str]]:
    """Compute one single-scatterer representation and turn it into Plotly."""
    data, layout, summary = single_samples(
        source_type=source_type, source_values=source_values, scatterer_type=scatterer_type,
        scatterer_values=scatterer_values, representation=representation, sampling=sampling,
        normalization=normalization, stokes=stokes, projection=projection, nearfield_mode=nearfield_mode, include_incident_field=include_incident_field,
    )
    figure = go.Figure(data=data, layout=layout)
    if data[0]["type"] == "surface" and (plot_settings or {}).get("show_source", True):
        polarization = parse_quantity_expression(source_values.get("polarization", "0"), ureg.degree)
        add_source_overlay(figure=figure, source_type=source_type, polarization=float(polarization.to(ureg.radian).magnitude))

    figure.update_layout(
        template="plotly_white",
        paper_bgcolor="rgba(0, 0, 0, 0)",
        plot_bgcolor="white",
        margin={"l": 45, "r": 20, "t": 55, "b": 45},
        legend_title_text="",
    )
    apply_plot_settings(figure, plot_settings, theme)
    return figure, summary


def _unit_label(value: Any, fallback: str) -> str:
    """Return a compact display label for a Pint quantity's units."""
    units = getattr(value, "units", None)
    return str(units) if units is not None else fallback


def _format_bytes(value: int) -> str:
    """Format bytes for logs and user-facing validation messages."""
    size = float(value)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if size < 1024 or unit == "GiB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{int(value)} B"


def infer_variable_fields(
    *,
    source_type: str,
    source_values: Dict[str, Any],
    scatterer_type: str,
    scatterer_values: Dict[str, Any],
    detector_type: str,
    detector_values: Dict[str, Any],
) -> list[str]:
    """Return field names whose current input expands to more than one value."""
    variable_fields: list[str] = []

    variable_fields.extend(_infer_variable_fields_for_section(SOURCE_FIELDS[source_type], source_values))
    variable_fields.extend(_infer_variable_fields_for_section(SCATTERER_FIELDS[scatterer_type], scatterer_values))

    if detector_type != "None":
        variable_fields.extend(_infer_variable_fields_for_section(DETECTOR_FIELDS[detector_type], detector_values))

    LOGGER.debug("Detected variable fields from current inputs: %s", variable_fields)
    return variable_fields


def normalize_measures(measure: str | list[str] | None) -> list[str]:
    """Accept legacy single-measure input and preserve unique selection order."""
    values = [measure] if isinstance(measure, str) else (measure or [])
    return list(dict.fromkeys(values))


def run_experiment(
    *,
    source_type: str,
    source_values: Dict[str, Any],
    scatterer_type: str,
    scatterer_values: Dict[str, Any],
    detector_type: str,
    detector_values: Dict[str, Any],
    measure: str | list[str],
    scattering_angle: Any = None,
    normalization: str = "mie",
    stokes: Any = "1,0,0,0",
) -> ExperimentResult:
    """Run a Cartesian scan and serialize the result for Studio.

    Parameters
    ----------
    source_type, scatterer_type, detector_type : str
        Studio model names. Use "None" for detector-free angular scans.
    source_values, scatterer_values, detector_values : dict
        Schema inputs in nm, degrees, W and V/m. Photodiode optics use
        ordered expressions such as "QWP 45 | P 0:180:37".
    measure : str or list of str
        Scalar measures or a selection from M11, M12, M33, M34, I, Q, U, V.
    scattering_angle : scalar, array-like or str, optional
        Scattering directions in degrees from 0 to 180. Defaults to 90.
    normalization : str
        Mueller normalization, one of mie, relative, phase_function or differential_cross_section.
    stokes : array-like or str
        Dimensionless incident vector of shape (4,) ordered I, Q, U, V
        in the scattering plane. Defaults to unpolarized unit intensity.

    Returns
    -------
    ExperimentResult
        One row per Cartesian combination with units keyed by column.
    """
    request = prepare_experiment(
        source_type=source_type, source_values=source_values,
        scatterer_type=scatterer_type, scatterer_values=scatterer_values,
        detector_type=detector_type, detector_values=detector_values, measure=measure,
        scattering_angle=scattering_angle, normalization=normalization, stokes=stokes,
    )
    return execute_experiment(request=request)


@dataclass(frozen=True)
class PreparedExperiment:
    """Validated PyMieSim inputs and selected outputs for one scan."""

    source_set: Any
    scatterer_set: Any
    detector_set: Any
    measures: tuple[str, ...]
    angular: dict[str, Any] | None = None


def execute_experiment(*, request: PreparedExperiment) -> ExperimentResult:
    """Run a prepared scan and return the existing result payload."""
    setup = Experiment(
        scatterer_set=request.scatterer_set,
        source_set=request.source_set,
        detector_set=request.detector_set,
    )

    LOGGER.debug("Experiment setup instantiated: %r", setup)

    measures = list(request.measures)
    if request.angular is not None:
        response = setup.mueller_matrix(angles=request.angular["angles"], normalization=request.angular["normalization"])
        values = _angular_values(response=response, measures=measures, stokes=request.angular["stokes"])
        units = {name: str(response.units) for name in measures}
        axes = {}
        for dimension, coordinate in response.coords.items():
            name = dimension.split(":", 1)[-1]
            axes[name] = np.atleast_1d(getattr(coordinate, "magnitude", coordinate))
            if hasattr(coordinate, "units"):
                units[name] = str(coordinate.units)
            elif name == "polarization":
                units[name] = "radian"
        frame = pd.MultiIndex.from_product(axes.values(), names=list(axes)).to_frame(index=False)
        for name, samples in values.items():
            frame[name] = samples.ravel()
    else:
        data = setup.run(*measures, drop_unique_level=True).as_labeled_array()
        # Strip section prefixes so the exported columns match Studio field names.
        frame = data.as_dataframe().rename(columns=lambda name: name.split(":", 1)[-1])
        raw_units = {**data.attrs.get("units", {}), **data.attrs.get("coordinate_units", {})}
        units = {str(key).split(":", 1)[-1]: str(value) for key, value in raw_units.items()}

    frame_memory_bytes = int(frame.memory_usage(deep=True).sum())
    LOGGER.debug("Experiment dataframe shape=%s memory_bytes=%d", frame.shape, frame_memory_bytes)
    if frame_memory_bytes > MAX_RESULT_FRAME_BYTES:
        LOGGER.warning("Rejecting oversized experiment dataframe memory_bytes=%d limit=%d", frame_memory_bytes, MAX_RESULT_FRAME_BYTES)
        raise ResultSizeLimitError(
            f"The in-memory result is {_format_bytes(frame_memory_bytes)}; the limit is {_format_bytes(MAX_RESULT_FRAME_BYTES)}. Reduce the sweep size."
        )
    if frame_memory_bytes >= MAX_RESULT_FRAME_BYTES // 2:
        LOGGER.warning("Large experiment dataframe memory_bytes=%d warning_threshold=%d", frame_memory_bytes, MAX_RESULT_FRAME_BYTES // 2)
    for column in frame.columns:
        frame[column] = frame[column].map(serialize_value)

    parameter_columns = [column for column in frame.columns if column not in measures]

    result: ExperimentResult = {
        "measure": measures[0],
        "measures": measures,
        "units": units,
        "columns": [str(column) for column in frame.columns],
        "parameter_columns": parameter_columns,
        "rows": frame.to_dict("records"),
        "row_count": len(frame),
    }
    payload_bytes = len(json.dumps(result, default=str, separators=(",", ":")).encode("utf-8"))
    if payload_bytes > MAX_RESULT_PAYLOAD_BYTES:
        LOGGER.warning("Rejecting oversized experiment result payload bytes=%d limit=%d", payload_bytes, MAX_RESULT_PAYLOAD_BYTES)
        raise ResultSizeLimitError(
            f"The serialized result is {_format_bytes(payload_bytes)}; the limit is {_format_bytes(MAX_RESULT_PAYLOAD_BYTES)}. Reduce the sweep size."
        )
    if payload_bytes >= RESULT_PAYLOAD_WARNING_BYTES:
        LOGGER.warning("Large experiment result payload bytes=%d warning_threshold=%d", payload_bytes, RESULT_PAYLOAD_WARNING_BYTES)
    LOGGER.info("Experiment completed rows=%d payload_bytes=%d", result["row_count"], payload_bytes)
    return result


def estimate_sweep_size(
    *,
    source_type: str,
    source_values: Dict[str, Any],
    scatterer_type: str,
    scatterer_values: Dict[str, Any],
    detector_type: str,
    detector_values: Dict[str, Any],
    scattering_angle: Any = None,
) -> int:
    """Estimate the Cartesian-product size represented by the form values."""
    sections = (
        (SOURCE_FIELDS, source_type, source_values),
        (SCATTERER_FIELDS, scatterer_type, scatterer_values),
    )
    if detector_type != "None":
        sections += ((DETECTOR_FIELDS, detector_type, detector_values),)

    cardinalities: list[int] = []
    for field_groups, selected_type, raw_values in sections:
        for field in field_groups.get(selected_type, ()):
            raw_value = raw_values.get(field.name, field.default)
            if field.optional and (raw_value is None or str(raw_value).strip() == ""):
                continue
            try:
                parsed_value = _parse_field_value(field.kind, raw_value, field.unit)
            except (TypeError, ValueError, KeyError):
                continue
            cardinalities.append(max(1, _value_cardinality(parsed_value)))

    if scattering_angle is not None:
        cardinalities.append(_value_cardinality(parse_numeric_expression(scattering_angle)))
    return prod(cardinalities)


def estimate_result_size(
    *,
    source_type: str,
    source_values: Dict[str, Any],
    scatterer_type: str,
    scatterer_values: Dict[str, Any],
    detector_type: str,
    detector_values: Dict[str, Any],
    measure: str | list[str] | None = None,
    scattering_angle: Any = None,
) -> ResultSizeEstimate:
    """Estimate serialized result size before starting a computation."""
    row_count = estimate_sweep_size(
        source_type=source_type,
        source_values=source_values,
        scatterer_type=scatterer_type,
        scatterer_values=scatterer_values,
        detector_type=detector_type,
        detector_values=detector_values,
        scattering_angle=scattering_angle,
    )
    parameter_count = sum(
        len(field_groups.get(selected_type, ()))
        for field_groups, selected_type in (
            ((SOURCE_FIELDS, source_type), (SCATTERER_FIELDS, scatterer_type), (DETECTOR_FIELDS, detector_type))
        )
        if selected_type != "None"
    )
    if detector_type == "PhotodiodeSet":
        parameter_count += str(detector_values.get("optics", "")).count("|")
    if scattering_angle is not None or set(normalize_measures(measure)).intersection(ANGULAR_MEASURES):
        parameter_count += 1
    return _estimate_result_from_shape(
        row_count=row_count, measure_count=len(normalize_measures(measure)), parameter_count=parameter_count,
    )


def _estimate_result_from_shape(*, row_count: int, measure_count: int, parameter_count: int) -> ResultSizeEstimate:
    """Estimate payload cost from scan dimensions."""
    column_count = max(1, measure_count) + parameter_count
    # A conservative JSON estimate: numeric values, units, column names, and
    # separators. The actual serialized size is checked after computation too.
    estimated_bytes = int(row_count * max(64, column_count * 32))
    return ResultSizeEstimate(
        rows=row_count,
        columns=column_count,
        estimated_bytes=estimated_bytes,
        warning=estimated_bytes >= RESULT_PAYLOAD_WARNING_BYTES,
    )


def validate_experiment_inputs(
    *,
    source_type: str,
    source_values: Dict[str, Any],
    scatterer_type: str,
    scatterer_values: Dict[str, Any],
    detector_type: str,
    detector_values: Dict[str, Any],
    measure: str | list[str] | None,
    scattering_angle: Any = None,
    normalization: str = "mie",
    stokes: Any = "1,0,0,0",
) -> list[ValidationIssue]:
    """Validate all experiment fields and return actionable user-facing issues."""
    issues, _ = _normalize_experiment(
        source_type=source_type, source_values=source_values,
        scatterer_type=scatterer_type, scatterer_values=scatterer_values,
        detector_type=detector_type, detector_values=detector_values, measure=measure,
        scattering_angle=scattering_angle, normalization=normalization, stokes=stokes,
    )
    return issues


def prepare_experiment(
    *,
    source_type: str,
    source_values: Dict[str, Any],
    scatterer_type: str,
    scatterer_values: Dict[str, Any],
    detector_type: str,
    detector_values: Dict[str, Any],
    measure: str | list[str] | None,
    scattering_angle: Any = None,
    normalization: str = "mie",
    stokes: Any = "1,0,0,0",
) -> PreparedExperiment:
    """Validate and construct the inputs before a scan enters the queue."""
    issues, sections = _normalize_experiment(
        source_type=source_type, source_values=source_values,
        scatterer_type=scatterer_type, scatterer_values=scatterer_values,
        detector_type=detector_type, detector_values=detector_values, measure=measure,
        scattering_angle=scattering_angle, normalization=normalization, stokes=stokes,
    )
    if issues:
        raise ExperimentValidationError(issues)
    return PreparedExperiment(
        source_set=SOURCE_TYPES[source_type](**sections["source"]),
        scatterer_set=SCATTERER_TYPES[scatterer_type](**sections["scatterer"]),
        detector_set=None if detector_type == "None" else DETECTOR_TYPES[detector_type](**sections["detector"]),
        measures=tuple(normalize_measures(measure)),
        angular=sections.get("angular"),
    )


def _normalize_experiment(
    *,
    source_type: str,
    source_values: Dict[str, Any],
    scatterer_type: str,
    scatterer_values: Dict[str, Any],
    detector_type: str,
    detector_values: Dict[str, Any],
    measure: str | list[str] | None,
    scattering_angle: Any = None,
    normalization: str = "mie",
    stokes: Any = "1,0,0,0",
) -> tuple[list[ValidationIssue], dict[str, dict[str, Any]]]:
    """Parse each field once and validate the resulting scan size."""
    normalized: dict[str, dict[str, Any]] = {}
    cardinalities: list[int] = []
    issues: list[ValidationIssue] = []
    sections = (
        ("source", SOURCE_FIELDS, source_type, source_values),
        ("scatterer", SCATTERER_FIELDS, scatterer_type, scatterer_values),
    )
    if detector_type != "None":
        sections += (("detector", DETECTOR_FIELDS, detector_type, detector_values),)

    for section_name, field_groups, selected_type, raw_values in sections:
        field_specs = field_groups.get(selected_type)
        if field_specs is None:
            issues.append(ValidationIssue(section_name, f"Unknown configuration '{selected_type}'."))
            continue

        parsed_fields = normalized[section_name] = {}
        for field in field_specs:
            raw_value = raw_values.get(field.name, field.default)
            empty = raw_value is None or str(raw_value).strip() == ""
            if field.optional and empty:
                continue
            if empty:
                issues.append(ValidationIssue(field.name, "A value is required."))
                continue
            try:
                parsed_value = _parse_field_value(field.kind, raw_value, field.unit)
                if field.name in _POSITIVE_FIELDS:
                    _validate_positive_field(field.name, parsed_value)
                parsed_fields[field.name] = parsed_value
                cardinalities.append(max(1, _value_cardinality(parsed_value)))
            except (TypeError, ValueError, KeyError) as error:
                issues.append(ValidationIssue(field.name, str(error)))

    detector = normalized.get("detector", {})
    if "optics" in detector and "polarization_filter" in detector:
        issues.append(ValidationIssue("optics", "Clear Polarization Filter when using ordered optics."))

    measures = normalize_measures(measure)
    if set(measures).intersection(ANGULAR_MEASURES):
        if not set(measures).issubset(ANGULAR_MEASURES):
            issues.append(ValidationIssue("measure", "Run Mueller and Stokes measures separately from scalar measures."))
        if set(measures).intersection(STOKES_OUTPUTS):
            try:
                vector = np.asarray(parse_numeric_expression(stokes))
                if vector.shape != (4,) or not np.isfinite(vector).all() or np.hypot.reduce(vector[1:]) > vector[0] * (1 + 1e-14):
                    raise ValueError("Enter four finite Stokes components with I at least the polarization magnitude.")
            except (TypeError, ValueError, OverflowError) as error:
                issues.append(ValidationIssue("stokes", str(error)))
        if normalization not in NORMALIZATIONS:
            issues.append(ValidationIssue("normalization", "Choose a supported Mueller normalization."))
        try:
            angles = parse_quantity_expression(90 if scattering_angle is None else scattering_angle, ureg.degree)
            if angles is None or not np.size(angles.magnitude) or not np.all((angles.magnitude >= 0) & (angles.magnitude <= 180)):
                raise ValueError("Scattering angles must be between 0 and 180 degrees.")
            cardinalities.append(_value_cardinality(angles))
            normalized["angular"] = dict(angles=angles, normalization=normalization, stokes=stokes)
        except (ValueError, TypeError, OverflowError) as error:
            issues.append(ValidationIssue("scattering_angle", str(error)))
    elif scattering_angle is not None:
        issues.append(ValidationIssue("measure", "Select Mueller or Stokes measures for an angular scan."))
    if not measures:
        issues.append(ValidationIssue("measure", "Select at least one measure."))
    if scatterer_type in SCATTERER_TYPES and detector_type in DETECTOR_TYPES:
        valid_measures = available_measures(scatterer_type, detector_type)
        for selected_measure in measures:
            if selected_measure not in valid_measures:
                issues.append(ValidationIssue("measure", f"'{selected_measure}' is not available for this configuration."))

    if not issues:
        sweep_size = prod(cardinalities)
        if sweep_size > MAX_SWEEP_COMBINATIONS:
            issues.append(
                ValidationIssue(
                    "sweep",
                    f"This sweep contains {sweep_size:,} combinations; reduce it to {MAX_SWEEP_COMBINATIONS:,} or fewer.",
                )
            )
        else:
            parameter_count = sum(len(groups[selected]) for _, groups, selected, _ in sections)
            parameter_count += max(0, len(detector.get("optics", [])) - 1) + int("angular" in normalized)
            result_estimate = _estimate_result_from_shape(
                row_count=sweep_size, measure_count=len(measures), parameter_count=parameter_count,
            )
            if result_estimate.estimated_bytes > MAX_RESULT_PAYLOAD_BYTES:
                issues.append(
                    ValidationIssue(
                        "result",
                        f"The estimated result size is {result_estimate.display_size}; the limit is {_format_bytes(MAX_RESULT_PAYLOAD_BYTES)}.",
                    )
                )
            elif result_estimate.warning:
                LOGGER.warning(
                    "Experiment result estimate is large rows=%d columns=%d estimated_bytes=%d",
                    result_estimate.rows,
                    result_estimate.columns,
                    result_estimate.estimated_bytes,
                )

    return issues, normalized


def export_result_to_csv(result: dict[str, Any] | None) -> str:
    """Serialize a stored result payload to CSV text."""
    if not result or not result.get("rows"):
        LOGGER.debug("CSV export requested without result rows")
        return ""

    frame = pd.DataFrame(result["rows"])
    LOGGER.debug("Exporting %d rows to CSV", len(frame))
    return frame.to_csv(index=False)


def _plotly_array(value: Any) -> np.ndarray:
    """Read plain arrays and Plotly 6's base64 typed-array payloads."""
    if isinstance(value, dict) and "bdata" in value:
        array = np.frombuffer(b64decode(value["bdata"]), dtype=value["dtype"])
        if "shape" in value:
            array = array.reshape(tuple(int(size) for size in value["shape"].split(",")))
        return array
    return np.asarray(value)


def export_single_result_to_csv(result: dict[str, Any] | None) -> str:
    """Serialize a Single Scatterer figure payload to CSV text."""
    if not result or not result.get("figure"):
        LOGGER.debug("Single Scatterer CSV export requested without a result")
        return ""

    traces = result["figure"].get("data", [])
    rows: list[dict[str, Any]] = []
    for trace in traces:
        if trace.get("meta") == SOURCE_META:
            continue
        name = trace.get("name", "value")
        if trace.get("type") == "scatterpolar":
            theta_values = _plotly_array(trace.get("theta", []))
            r_values = _plotly_array(trace.get("r", []))
            rows.extend({"series": name, "theta": theta, "r": radius} for theta, radius in zip(theta_values, r_values))
            continue

        if "z" in trace:
            z_values = _plotly_array(trace["z"])
            x_values = _plotly_array(trace["x"]) if "x" in trace else np.arange(z_values.shape[1])
            y_values = _plotly_array(trace["y"]) if "y" in trace else np.arange(z_values.shape[0])
            if trace.get("type") == "surface":
                # Surface coordinates may be full grids; z is geometry, while
                # surfacecolor carries the computed optical field/intensity.
                values = _plotly_array(trace.get("surfacecolor", trace["z"]))
                for y_index, x_index in np.ndindex(z_values.shape):
                    rows.append({
                        "series": name,
                        "x": x_values[y_index, x_index] if x_values.ndim == 2 else x_values[x_index],
                        "y": y_values[y_index, x_index] if y_values.ndim == 2 else y_values[y_index],
                        "z": z_values[y_index, x_index],
                        "value": values[y_index, x_index],
                    })
                continue
            for y_index, y_value in enumerate(y_values):
                for x_index, x_value in enumerate(x_values):
                    rows.append({"series": name, "x": x_value, "y": y_value, "value": z_values[y_index, x_index]})
            continue

        y_values = _plotly_array(trace.get("y", []))
        x_values = _plotly_array(trace["x"]) if "x" in trace else np.arange(len(y_values))
        rows.extend({"series": name, "x": x_value, "value": y_value} for x_value, y_value in zip(x_values, y_values))

    return pd.DataFrame(rows).to_csv(index=False) if rows else ""


def build_figure(result: dict[str, Any] | None, x_axis: str | None, plot_settings: dict[str, Any] | None = None, theme: str = "light", projection: str = "cartesian") -> go.Figure:
    """Build a Plotly figure from serialized experiment results."""
    LOGGER.debug("Building figure for x_axis=%s", x_axis)
    if not result or not result.get("rows"):
        LOGGER.debug("No result rows available; returning empty figure")
        figure = go.Figure()
        figure.update_layout(
            template="plotly_white",
            xaxis_visible=False,
            yaxis_visible=False,
            annotations=[
                {
                    "text": "Run an experiment to visualize the result.",
                    "xref": "paper",
                    "yref": "paper",
                    "x": 0.5,
                    "y": 0.5,
                    "showarrow": False,
                    "font": {"size": 16},
                }
            ],
        )
        apply_plot_settings(figure, plot_settings, theme)
        return figure

    measures = result.get("measures") or [result["measure"]]
    if len(measures) > 1:
        return _build_multi_measure_figure(result, x_axis, plot_settings, theme, projection)

    frame = pd.DataFrame(result["rows"])
    measure = result["measure"]
    parameter_columns = result["parameter_columns"]
    units = result.get("units", {})
    LOGGER.debug("Figure frame columns=%s row_count=%d", list(frame.columns), len(frame))
    extra_axes = []
    use_polar = False

    if not parameter_columns:
        resolved_x_axis = "index"
        figure = px.bar(frame.assign(index=[0] * len(frame)), x="index", y=measure)
    else:
        resolved_x_axis = _resolve_x_axis(x_axis, parameter_columns)
        xaxis_unit = units.get(resolved_x_axis)
        if xaxis_unit is None:
            matching_units = [value for key, value in units.items() if key.rsplit(":", 1)[-1] == resolved_x_axis]
            xaxis_unit = matching_units[0] if matching_units else None
        extra_axes = [column for column in parameter_columns if column != resolved_x_axis]
        plot_kwargs: dict[str, Any] = {"x": resolved_x_axis, "y": measure}

        if extra_axes:
            series_column = extra_axes[0]
            frame = frame.copy()

            if len(extra_axes) > 1:
                series_column = "__series__"
                frame[series_column] = frame[extra_axes].apply(
                    lambda row: " | ".join(_format_plot_value(value) for value in row),
                    axis=1,
                )
            else:
                frame[series_column] = frame[series_column].map(
                    _format_plot_value
                )

            plot_kwargs["color"] = series_column
            plot_kwargs["line_group"] = series_column

        use_polar = (projection == "polar" or (plot_settings or {}).get("coordinate_system") == "polar") and _is_angular_unit(xaxis_unit)
        if use_polar:
            figure = go.Figure()
            groups = frame.groupby(series_column, sort=False) if extra_axes else [(measure, frame)]
            for series_name, group in groups:
                # Plotly's polar theta values are degrees by default.  The
                # experiment data can legitimately be returned in radians,
                # so convert at this boundary instead of letting a 0..2*pi
                # sweep collapse into a tiny line around 0 degrees.
                theta = _polar_theta_degrees(group[resolved_x_axis], xaxis_unit)
                radius = pd.to_numeric(group[measure], errors="coerce").to_numpy(dtype=float)
                valid = np.isfinite(theta) & np.isfinite(radius)
                theta = theta[valid]
                radius = radius[valid]
                order = np.argsort(theta)
                figure.add_trace(go.Scatterpolar(theta=theta[order], r=radius[order], mode="lines", name=str(series_name)))
            figure.update_layout(polar={"angularaxis": {"direction": "counterclockwise", "rotation": 90}})
        else:
            figure = px.line(frame, **plot_kwargs)
            if not extra_axes:
                figure.update_traces(name=measure, showlegend=True)

    measure_unit = units.get(measure)
    xaxis_unit = locals().get("xaxis_unit", units.get(resolved_x_axis))
    yaxis_title = f"{measure} [{measure_unit}]" if measure_unit else measure
    xaxis_title = f"{resolved_x_axis} [{xaxis_unit}]" if xaxis_unit else resolved_x_axis

    figure.update_layout(
        template="plotly_white",
        paper_bgcolor="rgba(0, 0, 0, 0)",
        plot_bgcolor="white",
        margin={"l": 40, "r": 20, "t": 50, "b": 40},
        title=f"{measure} response",
        xaxis_title=None if use_polar else xaxis_title,
        yaxis_title=None if use_polar else yaxis_title,
        legend_title_text="",
        meta={
            "polar_axis_unit": xaxis_unit,
            "legend_description": " | ".join(extra_axes),
        },
    )
    apply_plot_settings(figure, plot_settings, theme)

    return figure


def _build_multi_measure_figure(result, x_axis, plot_settings, theme, projection) -> go.Figure:
    """Overlay comparable measures and give different units their own axes."""
    from plotly.subplots import make_subplots

    measures = result["measures"]
    units = result.get("units", {})
    groups: dict[str, list[str]] = {}
    figures = {}
    for measure in measures:
        groups.setdefault(units.get(measure, ""), []).append(measure)
        figures[measure] = build_figure(
            {**result, "measure": measure, "measures": [measure]},
            x_axis, plot_settings, theme, projection,
        )
    first = figures[measures[0]]
    is_polar = bool(first.data and first.data[0].type == "scatterpolar")
    row_count = len(groups)
    figure = make_subplots(
        rows=row_count, cols=1, shared_xaxes=not is_polar,
        specs=[[{"type": "polar" if is_polar else "xy"}] for _ in groups],
        subplot_titles=[", ".join(names) for names in groups.values()],
        vertical_spacing=min(0.08, 0.5 / row_count),
    )
    for row, (unit, names) in enumerate(groups.items(), start=1):
        for measure in names:
            color = px.colors.qualitative.Plotly[measures.index(measure) % len(px.colors.qualitative.Plotly)]
            for series_index, trace in enumerate(figures[measure].data):
                trace.name = measure if not trace.name or trace.name == measure else f"{measure} | {trace.name}"
                trace.legendgroup = measure
                trace.showlegend = True
                if getattr(trace, "line", None) is not None:
                    trace.line.color = color
                    if "dash" in trace.line._valid_props:
                        trace.line.dash = ("solid", "dash", "dot", "dashdot", "longdash", "longdashdot")[series_index % 6]
                if getattr(trace, "marker", None) is not None:
                    trace.marker.color = color
                figure.add_trace(trace, row=row, col=1)
        if is_polar:
            key = "polar" if row == 1 else f"polar{row}"
            figure.update_layout({key: figures[names[0]].layout.polar.to_plotly_json()})
        else:
            display_unit = {"dimensionless": "", "meter ** 2": "m²", "watt": "W"}.get(unit, unit)
            title = f"Value [{display_unit}]" if display_unit else "Value"
            figure.update_yaxes(title_text=title, row=row, col=1)
    figure.update_layout(meta={**(first.layout.meta or {}), "measures": measures}, barmode="group")
    apply_plot_settings(figure, plot_settings, theme, polar_allowed=False)
    settings = {**DEFAULT_PLOT_SETTINGS, **(plot_settings or {})}
    if not is_polar:
        figure.update_xaxes(showgrid=bool(settings["show_grid"]), type=settings["x_scale"])
        figure.update_yaxes(showgrid=bool(settings["show_grid"]), type="log" if settings["log_y"] else "linear")
        figure.update_xaxes(title_text=first.layout.xaxis.title.text, row=row_count, col=1)
    figure.update_layout(height=max(int(settings["graph_height"]), 300 * row_count + 125))
    return figure


def _resolve_x_axis(x_axis: str | None, parameter_columns: list[str]) -> str:
    """Resolve a selector field name against namespaced result columns."""
    if x_axis in parameter_columns:
        return x_axis

    if x_axis:
        matching_columns = [column for column in parameter_columns if column.rsplit(":", 1)[-1] == x_axis]
        if matching_columns:
            return matching_columns[0]

    return parameter_columns[0]


def apply_plot_settings(
    figure: go.Figure,
    plot_settings: dict[str, Any] | None = None,
    theme: str = "light",
    polar_allowed: bool | None = None,
) -> go.Figure:
    """Apply persisted visual preferences to an existing Plotly figure."""
    settings = {**DEFAULT_PLOT_SETTINGS, **(plot_settings or {})}
    template = settings["template"]
    if template == "match-theme":
        template = "plotly_dark" if theme == "dark" else "plotly_white"
    is_dark = template == "plotly_dark"
    figure.update_layout(
        template=template,
        font={"size": settings["font_size"]},
        height=max(300, int(settings["graph_height"])),
        showlegend=bool(settings["show_legend"]),
        legend={
            "orientation": "h",
            "x": 0,
            "xanchor": "left",
            "y": -0.38,
            "yanchor": "top",
            "bgcolor": "rgba(32, 37, 43, 0.82)" if is_dark else "rgba(255, 255, 255, 0.92)",
            "bordercolor": "rgba(255, 255, 255, 0.24)" if is_dark else "rgba(96, 110, 123, 0.28)",
            "borderwidth": 1,
            "entrywidthmode": "pixels",
            "entrywidth": 170,
            "font": {"size": max(10, int(settings["font_size"] * 0.85)), "color": "#f3f5f7" if is_dark else "#26323b"},
        },
        margin={"b": 125},
        title_text="",
        paper_bgcolor="rgba(0, 0, 0, 0)",
        plot_bgcolor="#20252b" if is_dark else "white",
        xaxis={"showgrid": bool(settings["show_grid"]), "type": settings["x_scale"]},
        yaxis={"showgrid": bool(settings["show_grid"]), "type": "log" if settings["log_y"] else "linear"},
    )
    metadata = figure.layout.meta if isinstance(figure.layout.meta, dict) else {}
    legend_description = metadata.get("legend_description")
    if legend_description and settings["show_legend"]:
        figure.add_annotation(
            text=legend_description,
            x=0,
            xref="paper",
            y=-0.29,
            yref="paper",
            xanchor="left",
            yanchor="top",
            showarrow=False,
            font={"size": max(10, int(settings["font_size"] * 0.78)), "color": "#f3f5f7" if is_dark else "#52616d"},
        )
    if any(trace.type == "surface" for trace in figure.data):
        axis = dict(
            visible=settings.get("show_axes", False), showgrid=bool(settings["show_grid"]),
            showbackground=False, showline=True, ticks="outside", zeroline=False,
            tickfont={"size": max(9, round(settings["font_size"] * 0.75))},
            title_font_size=settings["font_size"],
        )
        figure.update_scenes(xaxis=axis, yaxis=axis, zaxis=axis)
        figure.update_layout(margin=dict(l=20, r=20, t=38, b=24))
    for trace in figure.data:
        if trace.meta == SOURCE_META:
            continue
        if trace.type in {"surface", "heatmap"}:
            trace.showscale = bool(settings["show_legend"])
        elif getattr(trace, "line", None) is not None:
            trace.line.width = settings["line_width"]

    if figure.layout.polar is not None:
        figure.update_layout(
            polar={
                "angularaxis": {"showgrid": bool(settings["show_grid"])},
                "radialaxis": {"showgrid": bool(settings["show_grid"]), "type": "log" if settings["log_y"] else "linear"},
            }
        )
    if polar_allowed is None:
        metadata = figure.layout.meta if isinstance(figure.layout.meta, dict) else {}
        polar_allowed = _is_angular_unit(metadata.get("polar_axis_unit"))

    if settings["coordinate_system"] == "polar" and polar_allowed:
        _convert_traces_to_polar(figure, bool(settings["show_grid"]), bool(settings["log_y"]))
    return figure


def _is_angular_unit(unit: Any) -> bool:
    """Return whether a serialized unit represents radians or degrees."""
    normalized = str(unit or "").strip().lower().replace("°", "degree")
    return normalized in {"rad", "radian", "radians", "deg", "degree", "degrees"}


def _polar_theta_degrees(values: Any, unit: Any) -> np.ndarray:
    """Convert serialized angular values to the degree convention used by Plotly."""
    theta = np.asarray(pd.to_numeric(values, errors="coerce"), dtype=float)
    normalized = str(unit or "").strip().lower().replace("°", "degree")
    if normalized in {"rad", "radian", "radians"}:
        theta = np.rad2deg(theta)
    return np.mod(theta, 360.0)


def _format_plot_value(value: Any) -> str:
    """Keep legend values readable without exposing floating-point noise."""
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return str(value)

    if not np.isfinite(numeric):
        return str(value)
    return f"{numeric:.4g}"


def _convert_traces_to_polar(figure: go.Figure, show_grid: bool, log_y: bool) -> None:
    """Convert compatible line traces to a polar subplot in place."""
    converted_traces = []
    converted = False
    for trace in figure.data:
        if trace.type not in {"scatter", "scattergl"} or trace.y is None:
            converted_traces.append(trace)
            continue

        # A Cartesian Scatter cannot be updated with ``r`` and ``theta``;
        # Plotly requires a Scatterpolar trace for those properties. Copy the
        # existing trace attributes so styling, hover text, and names survive.
        properties = trace.to_plotly_json()
        properties.pop("type", None)
        x_values = properties.pop("x", None)
        y_values = properties.pop("y")
        properties["r"] = list(y_values)
        properties["theta"] = list(x_values) if x_values is not None else list(
            np.linspace(0, 360, len(y_values), endpoint=False)
        )
        polar_properties = go.Scatterpolar._valid_props
        converted_traces.append(
            go.Scatterpolar(**{key: value for key, value in properties.items() if key in polar_properties})
        )
        converted = True

    if not converted:
        return

    # Plotly only permits assigning existing trace objects to ``figure.data``.
    # Clear the original traces, then add the newly constructed polar traces.
    figure.data = ()
    figure.add_traces(converted_traces)
    figure.update_layout(
        polar={
            "angularaxis": {"showgrid": show_grid},
            "radialaxis": {"showgrid": show_grid, "type": "log" if log_y else "linear"},
        },
        xaxis_visible=False,
        yaxis_visible=False,
    )


def build_summary(result: dict[str, Any] | None) -> list[dict[str, str]]:
    """Build compact summary metadata for Studio result cards."""
    if not result:
        return []

    LOGGER.debug("Building summary cards for measure=%s", result["measure"])

    return [
        {"label": "Measures", "value": ", ".join(result.get("measures") or [result["measure"]])},
        {"label": "Rows", "value": str(result["row_count"])},
        {"label": "Axes", "value": ", ".join(result["parameter_columns"]) or "none"},
    ]


def _parse_section_fields(field_specs: tuple[Any, ...], raw_values: Dict[str, Any]) -> Dict[str, Any]:
    """Parse raw text inputs according to the schema for one section."""
    parsed_values: Dict[str, Any] = {}

    for field in field_specs:
        raw_value = raw_values.get(field.name, field.default)

        LOGGER.debug("Parsing field %s raw_value=%r optional=%s", field.name, raw_value, field.optional)

        if field.optional and (raw_value is None or str(raw_value).strip() == ""):
            LOGGER.debug("Skipping optional empty field %s", field.name)
            continue

        parsed_value = _parse_field_value(field.kind, raw_value, field.unit)
        if field.name in _POSITIVE_FIELDS:
            _validate_positive_field(field.name, parsed_value)
        parsed_values[field.name] = parsed_value

    return parsed_values


def _validate_positive_field(name: str, value: Any) -> None:
    """Reject empty or non-positive values before they reach the C++ layer."""
    if value is None:
        raise ValueError(f"{name} must be positive.")

    magnitudes = getattr(value, "magnitude", value)
    values = np.asarray(magnitudes, dtype=float)
    if values.size == 0 or not np.all(np.isfinite(values)) or np.any(values <= 0):
        raise ValueError(f"{name} must be positive.")


def _infer_variable_fields_for_section(field_specs: tuple[Any, ...], raw_values: Dict[str, Any]) -> list[str]:
    """Return field names that currently expand to multiple values in one section."""
    variable_fields: list[str] = []

    for field in field_specs:
        raw_value = raw_values.get(field.name, field.default)

        if field.optional and (raw_value is None or str(raw_value).strip() == ""):
            continue

        try:
            parsed_value = _parse_field_value(field.kind, raw_value, field.unit)
        except Exception:
            LOGGER.debug("Skipping variable-field inference for invalid field %s=%r", field.name, raw_value, exc_info=True)
            continue

        if field.kind == "optics":
            variable_fields.extend(f"{element.name}:angle" for element in parsed_value if np.size(element.angle.magnitude) > 1)
        elif _value_cardinality(parsed_value) > 1:
            variable_fields.append(field.name)

    return variable_fields


def _value_cardinality(value: Any) -> int:
    """Return how many effective values an already parsed field contains."""
    if value is None:
        return 0

    if isinstance(value, list) and value and isinstance(value[0], (LinearPolarizer, HalfWavePlate, QuarterWavePlate)):
        return prod(int(np.size(element.angle.magnitude)) for element in value)

    if isinstance(value, (str, bytes)):
        return 1

    try:
        return len(value)
    except TypeError:
        return 1


def _parse_field_value(kind: str, raw_value: Any, unit: Any) -> Any:
    """Dispatch parsing based on field type."""
    LOGGER.debug("Dispatching parser for kind=%s raw_value=%r unit=%r", kind, raw_value, unit)
    if kind == "thickness":
        thickness = parse_quantity_expression(raw_value, unit)
        if thickness is None or not np.all(np.isfinite(thickness.magnitude) & (thickness.magnitude >= 0)):
            raise ValueError("Shell thickness must be finite and nonnegative.")
        return thickness
    if kind == "optics":
        elements = {"P": LinearPolarizer, "HWP": HalfWavePlate, "QWP": QuarterWavePlate}
        optics = []
        entries = str(raw_value).split("|")
        if len(entries) > 64:
            raise ValueError("Use at most 64 optical elements per photodiode.")
        for index, entry in enumerate(entries, start=1):
            parts = entry.upper().split(maxsplit=1)
            if len(parts) != 2 or parts[0] not in elements:
                raise ValueError("Use P, HWP or QWP followed by degrees, e.g. QWP 45 | P 0:180:37.")
            angle = parse_quantity_expression(parts[1].lower(), ureg.degree)
            if angle is None or not np.size(angle.magnitude) or not np.isfinite(angle.magnitude).all():
                raise ValueError("Each optical element needs finite angles in degrees.")
            optics.append(elements[parts[0]](angle=angle, name=f"optic_{index}"))
        return optics
    if kind == "quantity":
        return parse_quantity_expression(raw_value, unit)
    if kind == "numeric":
        return parse_numeric_expression(raw_value)
    if kind == "integer":
        return parse_numeric_expression(raw_value, integer=True)
    if kind == "polarization":
        return parse_polarization(raw_value, unit)
    if kind == "material":
        return parse_material_values(raw_value, medium=False)
    if kind == "medium":
        return parse_material_values(raw_value, medium=True)
    if kind == "mode":
        return parse_mode_numbers(raw_value)

    raise ValueError(f"Unsupported field kind '{kind}'.")
