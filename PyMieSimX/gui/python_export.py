"""Prepare simulations and editable scripts that call only the public PyMieSimX API."""

from pprint import pformat
from PyMieSimX.gui.computation import ANGULAR_MEASURES
from PyMieSimX.gui.sharing import control_key, SCHEMAS, WORKSPACES


def simulation_arguments(*, path: str, controls: dict, settings: dict, theme: str) -> tuple[dict, dict]:
    """Translate shared controls into calculation and presentation arguments.

    Parameters
    ----------
    path, theme : str
        Workspace route and light or dark plot theme.
    controls, settings : dict
        Versioned controls and per-workspace plot preferences.

    Returns
    -------
    tuple of dict
        Public calculation arguments and separate sweep plot arguments.
    """
    if path == "/population":
        inputs = {
            key: controls["population-" + name] for name, key in (
                ("wavelength", "wavelength_nm"), ("distribution", "distribution"),
                ("diameter", "diameter_nm"), ("width", "width"), ("minimum", "minimum_nm"),
                ("maximum", "maximum_nm"), ("sampling", "sampling"),
                ("concentration-basis", "concentration_basis"), ("concentration", "concentration"),
            )
        }
        for name in ("material", "medium"):
            inputs[name] = controls[control_key({"kind": "field", "section": "population", "name": name})]
        return inputs, {}

    single = path == "/single"
    prefix = "single-" if single else ""
    arguments = {}
    for kind in (("source", "scatterer") if single else ("source", "scatterer", "detector")):
        section = prefix + kind
        model = controls[section + "-type"]
        arguments[kind + "_type"] = model
        arguments[kind + "_values"] = {
            spec.name: controls[control_key({"kind": "field", "section": section, "name": spec.name})]
            for spec in SCHEMAS[section][model]
            if not spec.optional or control_key({"kind": "field", "section": section, "name": spec.name}) in controls
        }
    if (single and controls["single-representation"] in ("mueller", "mueller_stokes")) or (
        not single and set(controls["measure-select"]).intersection(ANGULAR_MEASURES)
    ):
        arguments["normalization"] = controls.get("normalization", "mie")
        arguments["stokes"] = controls.get("stokes", "1,0,0,0")
        if not single:
            arguments["scattering_angle"] = controls.get("scattering_angle", "90")
    plot_prefix = "plot-single-" if single else "plot-experiment-"
    plot = dict(settings.get(WORKSPACES[path], {}))
    for control, key in (
        ("x-scale", "x_scale"), ("y-scale", "log_y"), ("font-size", "font_size"),
        ("line-width", "line_width"), ("legend", "show_legend"), ("grid", "show_grid"),
        ("axes", "show_axes"), ("source", "show_source"),
    ):
        value = controls.get(plot_prefix + control)
        if value is not None:
            plot[key] = value
    # The workspace selection takes precedence over the browser's saved default.
    if single:
        plot["coordinate_system"] = "polar" if controls["single-projection"] == "polar_1d" else "cartesian"
    elif controls.get("plot-experiment-projection"):
        plot["coordinate_system"] = controls["plot-experiment-projection"]
    presentation: dict = {"plot_settings": plot, "theme": theme}
    if single:
        arguments.update(
            representation=controls["single-representation"], projection=controls["single-projection"],
            sampling=controls["single-sampling"] or 120,
            nearfield_mode="absolute" if "absolute" in (controls.get("single-nearfield-mode") or []) else "real",
            include_incident_field="include" in (controls.get("single-include-incident-field") or []),
            **presentation,
        )
        return arguments, {}
    arguments["measure"] = controls["measure-select"]
    presentation.update(x_axis=controls.get("x-axis-select"), projection=controls.get("plot-experiment-projection") or "cartesian")
    return arguments, presentation


def simulation_script(*, path: str, controls: dict, settings: dict, theme: str) -> str:
    """Serialize the current form into a standalone Python script.

    Parameters
    ----------
    path : str
        Simulation route.
    controls : dict
        Scalar and sweep values in the form's displayed units.
    settings : dict
        Plot preferences keyed by workspace.
    theme : str
        Active light or dark theme.

    Returns
    -------
    str
        Python source with user input represented as literal data.
    """
    header = (
        "# Requires PyMieSimX and the PyOptik catalog for named materials.\n"
        "# Lengths are in nm, angles in degrees, power in W and amplitude in V/m.\n"
    )
    arguments, presentation = simulation_arguments(path=path, controls=controls, settings=settings, theme=theme)
    if path == "/population":
        return (
            header + "from PyMieSimX import compute_population_optics, export_population_to_csv\n\n"
            "# Number concentration is in particles/mL. Volume fraction is dimensionless.\n"
            f"inputs = {pformat(arguments, sort_dicts=False)}\n"
            "result = compute_population_optics(**inputs)\n"
            "print(export_population_to_csv(result))\n"
        )

    if path == "/single":
        return (
            header + "from PyMieSimX import build_single_figure\n\n"
            f"inputs = {pformat(arguments, sort_dicts=False)}\n"
            "figure, summary = build_single_figure(**inputs)\n"
            "print(summary)\nfigure.show()\n"
        )
    return (
        header + "from PyMieSimX import run_experiment, build_figure\n\n"
        "# Sweep notation is start:end:count. Commas select discrete values.\n"
        f"inputs = {pformat(arguments, sort_dicts=False)}\n"
        f"presentation = {pformat(presentation, sort_dicts=False)}\n"
        "result = run_experiment(**inputs)\n"
        "print(result['rows'][:5])\n"
        "figure = build_figure(result, **presentation)\nfigure.show()\n"
    )
