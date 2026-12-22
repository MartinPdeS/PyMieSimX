"""Integration checks for the custom browser client and HTTP simulation API."""

import time
import numpy as np
from PyMieSimX.gui.chart_data import scan_chart
from PyMieSimX.gui.computation import _plotly_array
import pytest
from PyMieSimX.gui.interface import server
from PyMieSimX.gui.sharing import control_key

API = "/studio/api/v1/"


@pytest.fixture
def client():
    """Return a Flask client sharing Studio's bounded job manager."""
    return server.test_client()


@pytest.fixture
def setup(client, request):
    """Build a setup using the same schema the browser receives."""
    models = client.get(API + "schema").json["models"]
    page = request.param
    if page == "/single":
        selections = {"single-source": "PlaneWave", "single-scatterer": "Sphere"}
        controls = {"single-representation": "s1s2", "single-projection": "2d", "single-sampling": "24"}
    elif page == "/population":
        selections = {"population": "Sphere"}
        controls = {"population-wavelength": "650", "population-diameter": "500", "population-width": "1.2",
                    "population-sampling": "16", "population-distribution": "lognormal", "population-minimum": "100",
                    "population-maximum": "1000", "population-concentration-basis": "number", "population-concentration": "1e9"}
    else:
        selections = {"source": "PlaneWaveSet", "scatterer": "SphereSet", "detector": "None"}
        controls = {"measure-select": ["Qsca", "Qext"]}
    for section, model in selections.items():
        if section != "population":
            controls[section + "-type"] = model
        controls.update({field["key"]: field["default"] for field in models[section][model]})
    if page == "/experiment":
        controls[control_key({"kind": "field", "section": "source", "name": "wavelength"})] = "450:750:3"
    return {"v": 1, "page": page, "controls": controls}


@pytest.mark.parametrize("setup", ["/single", "/experiment", "/population"], indirect=True)
def test_studio_roundtrip_and_results(client, setup):
    """Verify exported setups, solver results and the asynchronous scan lifecycle."""
    shell = client.get("/studio" + setup["page"]).data
    assert b"workspace.js" in shell
    assert client.post(API + "validate", json=setup).json["valid"]
    token = client.post(API + "share", json=setup).json["token"]
    restored = client.get(API + "setup", query_string={"simulation": token, "page": setup["page"]}).json["setup"]
    assert restored == setup
    compile(client.post(API + "python", json=setup).json["source"], "simulation.py", "exec")
    response = client.post(API + "run", json=restored)
    if setup["page"] == "/experiment":
        assert response.status_code == 202
        job_id = response.json["id"]
        for _ in range(100):
            response = client.post(API + "result?id=" + job_id, json=setup)
            if response.json.get("status") not in {"pending", "running"}:
                break
            time.sleep(.05)
        assert response.json["rows"] == 6
        assert "Qsca,Qext" in response.json["csv"].splitlines()[0]
        assert response.json["figure"]["data"]
        samples = client.post(API + "result?id=" + job_id + "&format=samples", json=setup).json
        assert samples["csv"] == response.json["csv"]
        assert len(samples["figure"]["data"]) == len(response.json["figure"]["data"])
        for series, original in zip(samples["figure"]["data"], response.json["figure"]["data"], strict=True):
            for coordinate in ("x", "y"):
                np.testing.assert_array_equal(series[coordinate], _plotly_array(original[coordinate]))
        assert client.post(API + "result?id=missing", json=setup).status_code == 404
    elif setup["page"] == "/single":
        assert len(response.json["figure"]["data"]) == 2
        assert len(response.json["csv"].splitlines()) == 49
    else:
        assert len(response.json["population"]["distribution"]["diameters_nm"]) == 16
        assert "mean_Csca" in response.json["csv"]
    assert response.status_code == 200


def test_studio_error_recovery_and_materials(client):
    """Reject unsupported files and handle invalid catalog probes."""
    for data in ([], {"v": 2, "page": "/single"}, {"v": 1, "page": "/single", "controls": {}}, {"page": []}):
        assert client.post(API + "run", json=data).status_code == 400
    assert client.post(API + "run", json={"data": "x"*33000}).status_code == 413
    assert client.delete(API + "jobs/missing").status_code == 409
    assert client.get(API + "material").status_code == 400
    probe = client.get(API + "material?id=main/SiO2/Malitson&lower_nm=400&upper_nm=800&wavelength_nm=632.8")
    assert probe.json["probe"] == pytest.approx([1.45702, 0], abs=1e-5)


@pytest.mark.parametrize("setup", ["/single"], indirect=True)
def test_deferred_grid_export(client, setup):
    """Omitting the redundant CSV leaves the complete plot and summary intact."""
    setup["controls"].update({"single-representation": "spf", "single-projection": "3d_radial", "plot-single-source": True})
    original = client.post(API + "run", json=setup).json
    deferred = client.post(API + "run?format=samples", json=setup).json
    assert len(original["csv"].splitlines()) == 24**2 + 1
    assert deferred["summary"] == original["summary"]
    assert deferred["csv"] is None
    for name in ("x", "y", "z", "surfacecolor"):
        np.testing.assert_array_equal(
            _plotly_array(deferred["figure"]["data"][0][name]),
            _plotly_array(original["figure"]["data"][0][name]),
        )
    assert all(item["meta"] == "source-schematic" for item in deferred["figure"]["data"][1:])


@pytest.mark.parametrize("route", ["/single", "/experiment", "/population", "/rayleigh-scattering"])
def test_studio_native_assets(client, route):
    """Studio loads native charts without downloading the Plotly bundle."""
    shell = client.get(route).text
    assert "/studio/static/charts.js" in shell
    assert "plotly.js" not in shell
    assert client.get("/studio/static/charts.js").status_code == 200


def test_native_scan_polar_units_and_panels():
    """Sort radian samples in degrees without reordering the numerical export."""
    result = {
        "parameter_columns": ["angle"], "measure": "Qsca", "measures": ["Qsca", "Csca"],
        "units": {"angle": "radian", "Qsca": "dimensionless", "Csca": "meter ** 2"},
        "rows": [{"angle": np.pi, "Qsca": 1, "Csca": 1e-12}, {"angle": np.pi / 2, "Qsca": 3, "Csca": 2e-12}],
        "row_count": 2,
    }
    response = scan_chart(result=result, x_axis="angle", projection="polar")
    first, second = response["figure"]["data"]
    assert [first["subplot"], second["subplot"]] == ["polar", "polar2"]
    assert first["theta"] == second["theta"] == [90, 180]
    assert first["r"] == [3, 1]
    assert second["r"] == [2e-12, 1e-12]
    assert float(response["csv"].splitlines()[1].split(",")[0]) == np.pi


@pytest.mark.parametrize("setup", ["/single"], indirect=True)
@pytest.mark.parametrize(("material", "wavelength", "bounds"), [
    ("organic/polystyrene/Sultanova", "233", "436.8–1052 nm"),
    ("main/Ag/Johnson", "2000", "187.9–1937 nm"),
])
def test_single_material_range(client, setup, material, wavelength, bounds):
    """Report the selected optical model's limits for both single result formats."""
    controls = setup["controls"]
    controls[control_key({"kind": "field", "section": "single-scatterer", "name": "material"})] = material
    controls[control_key({"kind": "field", "section": "single-source", "name": "wavelength"})] = wavelength
    for action in ("run", "run?format=samples"):
        response = client.post(API + action, json=setup)
        assert response.status_code == 400
        assert bounds in response.json["error"]
        assert material in response.json["error"]
        assert f"{wavelength} nm" in response.json["error"]
