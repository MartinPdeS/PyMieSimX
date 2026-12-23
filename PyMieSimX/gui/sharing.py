"""Versioned, bounded simulation links independent of server job storage."""

import base64
import binascii
import json
import zlib
from math import isfinite
from urllib.parse import parse_qs


from PyMieSimX.gui.schemas import SECTION_FIELDS, SINGLE_SOURCE_FIELDS, SINGLE_SCATTERER_FIELDS, POPULATION_OPTICAL_FIELDS

MAX_TOKEN_LENGTH = 3000
MAX_PAYLOAD_BYTES = 32000
WORKSPACES = {"/single": "particle_explorer", "/experiment": "parameter_sweep", "/population": "population"}
SECTION_SELECTORS = {
    "source": "source-type", "scatterer": "scatterer-type", "detector": "detector-type",
    "single-source": "single-source-type", "single-scatterer": "single-scatterer-type",
}
SCHEMAS = {**SECTION_FIELDS, "single-source": SINGLE_SOURCE_FIELDS, "single-scatterer": SINGLE_SCATTERER_FIELDS,
           "population": {"Sphere": POPULATION_OPTICAL_FIELDS}}
STATIC_CONTROLS = {
    "/single": ["normalization", "stokes", "single-source-type", "single-scatterer-type", "single-representation", "single-projection",
                "single-sampling", "single-nearfield-mode", "single-include-incident-field"],
    "/experiment": ["normalization", "stokes", "scattering_angle", "source-type", "scatterer-type", "detector-type", "measure-select", "x-axis-select", "plot-experiment-projection"],
    "/population": [f"population-{name}" for name in ("wavelength", "distribution", "diameter", "width", "minimum", "maximum", "sampling", "concentration-basis", "concentration")],
}
PLOT_CONTROLS = [f"plot-{prefix}-{name}" for prefix in ("single", "experiment")
                 for name in ("x-scale", "y-scale", "font-size", "line-width", "legend", "grid")] + ["plot-single-axes", "plot-single-source"]
def control_key(component_id):
    """Use stable keys for both named controls and structured field IDs."""
    return json.dumps(component_id, sort_keys=True, separators=(",", ":")) if isinstance(component_id, dict) else component_id


def allowed_controls(path):
    sections = {"/single": ("single-source", "single-scatterer"), "/experiment": ("source", "scatterer", "detector"),
                "/population": ("population",)}[path]
    names = set(STATIC_CONTROLS[path])
    prefix = "single" if path == "/single" else "experiment"
    if path != "/population":
        names.update(name for name in PLOT_CONTROLS if name.startswith(f"plot-{prefix}-"))
    for section in sections:
        for specs in SCHEMAS[section].values():
            names.update(control_key({"kind": "field", "section": section, "name": spec.name}) for spec in specs)
    return names


def _finite_number(value):
    try:
        return isfinite(value)
    except (OverflowError, TypeError):
        return False


def _validate_payload(payload, path):
    if not isinstance(payload, dict) or type(payload.get("v")) is not int or payload.get("v") != 1:
        raise ValueError("This simulation link uses an unsupported format.")
    if path not in WORKSPACES or payload.get("page") != path:
        raise ValueError("This simulation link belongs to a different workspace.")
    if not set(payload).issubset({"v", "page", "controls", "plot_settings"}):
        raise ValueError("This simulation link contains unsupported settings.")
    controls = payload.get("controls")
    if not isinstance(controls, dict) or not set(controls).issubset(allowed_controls(path)):
        raise ValueError("This simulation link contains unsupported controls.")
    for value in controls.values():
        if isinstance(value, list):
            if len(value) > 100 or not all(isinstance(item, str) for item in value):
                raise ValueError("This simulation link contains invalid selections.")
        elif value is not None and not isinstance(value, (str, int, float, bool)):
            raise ValueError("This simulation link contains invalid input values.")
        if isinstance(value, (int, float)) and not _finite_number(value):
            raise ValueError("This simulation link contains invalid input values.")
    for section, selector in SECTION_SELECTORS.items():
        if selector in controls and (not isinstance(controls[selector], str) or controls[selector] not in SCHEMAS[section]):
            raise ValueError("This simulation link selects an unsupported model.")
    list_controls = {"measure-select", "single-nearfield-mode", "single-include-incident-field"}
    for name, value in controls.items():
        if name in list_controls:
            if not isinstance(value, list):
                raise ValueError("This simulation link contains invalid selections.")
        elif isinstance(value, list):
            raise ValueError("This simulation link contains invalid input values.")
    settings = payload.get("plot_settings", {})
    if not isinstance(settings, dict):
        raise ValueError("This simulation link contains invalid plot settings.")
    numeric_settings = {"font_size": (8, 32), "line_width": (0.5, 8), "graph_height": (300, 1400)}
    enum_settings = {"template": {"match-theme", "plotly_white", "plotly_dark"},
                     "coordinate_system": {"cartesian", "polar"}, "x_scale": {"linear", "log"}}
    bool_settings = {"show_legend", "show_grid", "show_title", "log_y"}
    for name, value in settings.items():
        if name in numeric_settings:
            minimum, maximum = numeric_settings[name]
            valid = type(value) in (int, float) and _finite_number(value) and minimum <= value <= maximum
        elif name in enum_settings:
            valid = isinstance(value, str) and value in enum_settings[name]
        else:
            valid = name in bool_settings and isinstance(value, bool)
        if not valid:
            raise ValueError("This simulation link contains invalid plot settings.")
    for name in PLOT_CONTROLS:
        if name in controls:
            value = controls[name]
            suffix = name.split("-", 2)[2]
            if suffix in {"font-size", "line-width"}:
                minimum, maximum = numeric_settings[suffix.replace("-", "_")]
                valid = type(value) in (int, float) and _finite_number(value) and minimum <= value <= maximum
            elif suffix == "x-scale":
                valid = value in ("linear", "log")
            else:
                valid = isinstance(value, bool)
            if not valid:
                raise ValueError("This simulation link contains invalid plot controls.")
    enum_controls = {
        "single-representation": {"s1s2", "mueller", "mueller_stokes", "stokes", "stokes_q", "stokes_u", "stokes_v", "spf", "farfields",
                                  "nearfields", "nearfields_ex", "nearfields_ey", "nearfields_ez"},
        "single-projection": {"2d", "polar_1d", "3d", "3d_radial"},
        "plot-experiment-projection": {"cartesian", "polar"},
        "population-distribution": {"monodisperse", "lognormal", "gaussian", "uniform"},
        "population-concentration-basis": {"number", "volume"},
    }
    for name, choices in enum_controls.items():
        if name in controls and (not isinstance(controls[name], str) or controls[name] not in choices):
            raise ValueError("This simulation link contains unsupported selections.")
    if controls.get("x-axis-select") is not None:
        field_names = {spec.name for section in ("source", "scatterer", "detector")
                       for specs in SCHEMAS[section].values() for spec in specs}
        field_names.add("scattering_angle")
        if controls.get("detector-type") == "PhotodiodeSet":
            optics = controls.get(control_key({"kind": "field", "section": "detector", "name": "optics"}), "")
            field_names.update(f"optic_{index + 1}:angle" for index in range(str(optics).count("|") + 1))
        if controls["x-axis-select"] not in field_names:
            raise ValueError("This simulation link contains an unsupported axis.")
    for name, choice in (("single-nearfield-mode", "absolute"), ("single-include-incident-field", "include")):
        if name in controls and not set(controls[name]).issubset({choice}):
            raise ValueError("This simulation link contains unsupported selections.")
    if "measure-select" in controls:
        from PyMieSimX.gui.computation import available_measures
        choices = available_measures(controls.get("scatterer-type", "SphereSet"), controls.get("detector-type", "None"))
        if not set(controls["measure-select"]).issubset(choices):
            raise ValueError("This simulation link contains unsupported measures.")
    return payload


def encode_simulation(payload):
    """Encode raw inputs without parsing away units or sweep notation."""
    _validate_payload(payload, payload.get("page"))
    raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()
    if len(raw) > MAX_PAYLOAD_BYTES:
        raise ValueError("This configuration is too large for a simulation link.")
    token = base64.urlsafe_b64encode(zlib.compress(raw)).decode().rstrip("=")
    if len(token) > MAX_TOKEN_LENGTH:
        raise ValueError("This configuration is too large for a simulation link.")
    return token


def read_simulation(search, path):
    """Return a validated shared setup, or None for an ordinary page visit."""
    parameters = parse_qs((search or "").lstrip("?"), keep_blank_values=True)
    if "simulation" not in parameters:
        return None
    tokens = parameters["simulation"]
    if len(tokens) != 1 or not tokens[0] or len(tokens[0]) > MAX_TOKEN_LENGTH:
        raise ValueError("This simulation link is invalid or too large.")
    token = tokens[0]
    try:
        raw = base64.b64decode(token + "=" * (-len(token) % 4), altchars=b"-_", validate=True)
        decoder = zlib.decompressobj()
        decoded = decoder.decompress(raw, MAX_PAYLOAD_BYTES + 1)
        if len(decoded) > MAX_PAYLOAD_BYTES or not decoder.eof or decoder.unused_data:
            raise ValueError("Invalid simulation payload size.")
        payload = json.loads(decoded)
    except (binascii.Error, ValueError, UnicodeDecodeError, RecursionError, zlib.error) as error:
        raise ValueError("This simulation link could not be read.") from error
    return _validate_payload(payload, path)
