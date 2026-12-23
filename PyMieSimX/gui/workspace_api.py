"""HTTP boundary for the standalone simulation workspaces."""

import json
from flask import Blueprint, request
from PyMieSimX.gui.chart_data import scan_chart, single_chart
from PyMieSimX.gui.computation import (
    ANGULAR_MEASURES, NORMALIZATIONS, available_measures, build_figure, build_single_figure, export_result_to_csv,
    export_single_result_to_csv, prepare_experiment,
)
from PyMieSimX.gui.defaults import DEFAULT_PLOT_SETTINGS, DEFAULT_WORKSPACE_SETTINGS
from PyMieSimX.gui.jobs import ExperimentQueueFull, experiment_jobs
from PyMieSimX.gui.material_browser import material_spectrum
from PyMieSimX.gui.material_catalog import material_dropdown_options
from PyMieSimX.gui.schemas import projection_options
from PyMieSimX.gui import usage_metrics
from PyMieSimX.gui.site import render_workspace
from PyMieSimX.gui.population_service import compute_population_optics, export_population_to_csv
from PyMieSimX.gui.python_export import simulation_arguments, simulation_script
from PyMieSimX.gui.sharing import (
    MAX_PAYLOAD_BYTES, SCHEMAS, WORKSPACES, _validate_payload, control_key, encode_simulation, read_simulation,
)

workspace = Blueprint("workspace", __name__, url_prefix="/studio")


@workspace.get("/single")
@workspace.get("/experiment")
@workspace.get("/population")
def workspace_page():
    """Serve the same static shell for each simulator."""
    return render_workspace(path=request.path.removeprefix("/studio"))


@workspace.errorhandler(ValueError)
def invalid_setup(error):
    """Report input errors without exposing a server traceback."""
    return {"error": str(error)}, 400


@workspace.get("/api/v1/schema")
def workspace_schema():
    """Describe native input fields, model choices and available materials."""
    models = {}
    for section, choices in SCHEMAS.items():
        models[section] = {}
        for model, fields in choices.items():
            models[section][model] = [
                {"key": control_key({"kind": "field", "section": section, "name": field.name}),
                 "name": field.name, "label": field.label, "kind": field.kind, "default": field.default,
                 "unit": f"{field.unit:~}" if field.unit is not None else "", "help": field.help_text}
                for field in fields
            ]
    return {
        "angular_measures": ANGULAR_MEASURES, "normalizations": NORMALIZATIONS,
        "models": models, "defaults": DEFAULT_WORKSPACE_SETTINGS, "plot": DEFAULT_PLOT_SETTINGS,
        "measures": {particle: {detector: available_measures(particle, detector) for detector in SCHEMAS["detector"]}
                     for particle in SCHEMAS["scatterer"]},
        "projections": {name: projection_options(representation=name) for name in (
            "s1s2", "mueller", "mueller_stokes", "stokes", "stokes_q", "stokes_u", "stokes_v", "spf", "farfields",
            "nearfields", "nearfields_ex", "nearfields_ey", "nearfields_ez",
        )},
        "material": material_dropdown_options(), "medium": material_dropdown_options(medium=True),
    }


@workspace.get("/api/v1/material")
def optical_constants():
    """Return bounded n and k samples and a probe in vacuum wavelengths (nm)."""
    try:
        data = material_spectrum(identifier=request.args.get("id"), **{
            key: float(request.args.get(key, "")) for key in ("lower_nm", "upper_nm", "wavelength_nm")
        })
    except (ValueError, RuntimeError) as error:
        return {"error": str(error)}, 400
    probe = data["probe"]
    return {"nm": data["wavelengths"].tolist(), "n": data["indices"].real.tolist(), "k": data["indices"].imag.tolist(),
            "bounds": [data["minimum"], data["maximum"]], "probe": None if probe is None else [probe.real, probe.imag]}


@workspace.get("/api/v1/setup")
def shared_workspace():
    """Decode a versioned simulation link for the selected workspace."""
    return {"setup": read_simulation(request.query_string.decode("ascii"), request.args.get("page"))}


@workspace.delete("/api/v1/jobs/<job_id>")
def cancel_scan(job_id):
    """Cancel a queued scan before its worker starts."""
    if experiment_jobs.cancel(job_id):
        return {"status": "cancelled"}
    return {"error": "Only queued scans can be cancelled."}, 409


@workspace.post("/api/v1/<action>")
def simulation_action(action):
    """Validate a versioned setup before running, exporting or plotting it."""
    if request.content_length is None or request.content_length > MAX_PAYLOAD_BYTES:
        return {"error": "Setup exceeds the JSON size limit."}, 413
    if not request.is_json:
        return {"error": "Expected a JSON setup."}, 415
    setup = request.get_json(silent=True)
    path = setup.get("page") if isinstance(setup, dict) else None
    if not isinstance(path, str) or path not in WORKSPACES:
        raise ValueError("Choose a simulation workspace.")
    try:
        _validate_payload(setup, path)
        controls = setup["controls"]
        if action == "share":
            return {"token": encode_simulation(setup)}
        options = dict(path=path, controls=controls, settings={WORKSPACES[path]: setup.get("plot_settings", {})},
                       theme="dark" if request.args.get("theme") == "dark" else "light")
        if action == "python":
            return {"source": simulation_script(**options)}
        arguments, presentation = simulation_arguments(**options)
        if action == "validate":
            return {"valid": True}
        if action == "run":
            if path == "/experiment":
                job_id = experiment_jobs.submit(request=prepare_experiment(**arguments))
                return {"status": "pending", "id": job_id}, 202
            if path == "/population":
                result = compute_population_optics(**arguments)
                return {"population": result, "csv": export_population_to_csv(result)}
            if request.args.get("format") == "samples":
                response = single_chart(arguments=arguments)
                usage_metrics.record_single_run()
                return response
            figure, summary = build_single_figure(**arguments)
            usage_metrics.record_single_run()
            payload = json.loads(figure.to_json())
            return {"figure": payload, "summary": summary, "csv": export_single_result_to_csv({"figure": payload})}
        if action == "result" and path == "/experiment":
            snapshot = experiment_jobs.snapshot(request.args.get("id"))
            if not snapshot:
                return {"error": "Scan expired or missing. Run again."}, 404
            if snapshot["status"] != "succeeded":
                return {"status": snapshot["status"], "error": snapshot["error"]}
            result = snapshot["result"]
            if request.args.get("format") == "samples":
                return scan_chart(result=result, x_axis=presentation["x_axis"], projection=presentation["projection"])
            figure = build_figure(result, **presentation)
            return {"status": "succeeded", "figure": json.loads(figure.to_json()), "rows": result["row_count"],
                    "csv": export_result_to_csv(result)}
        return {"error": "Unknown action."}, 404
    except ExperimentQueueFull as error:
        return {"error": str(error)}, 429
    except (KeyError, TypeError, AttributeError, OverflowError):
        return {"error": "Incomplete or incompatible simulation inputs."}, 400
    except RuntimeError as error:
        return {"error": str(error)}, 422
