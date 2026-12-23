"""Regression tests for coatings, polarization transfer and detector optics."""

from io import StringIO
import numpy as np
import pandas as pd
import pytest
from PyMieSimX import (
    build_single_figure, estimate_sweep_size, export_result_to_csv,
    run_experiment, validate_experiment_inputs,
)


SCAN = dict(
    source_type="PlaneWaveSet", source_values={"wavelength": "600"},
    scatterer_type="ThreeLayerSphereSet", scatterer_values={},
    detector_type="None", detector_values={},
)


def test_two_coatings_and_zero_thickness_limit():
    """Removing the outer shell gives the same sphere with one coating."""
    scan = run_experiment(**{**SCAN, "scatterer_values": {"outer_shell_thickness": "0,45"}}, measure="Qsca")
    reference = run_experiment(**{
        **SCAN, "scatterer_type": "CoreShellSet",
        "scatterer_values": dict(core_diameter=200, shell_thickness=25, core_material=1.61, shell_material=2.03, medium=1.33),
    }, measure="Qsca")
    assert scan["rows"][0]["Qsca"] == pytest.approx(reference["rows"][0]["Qsca"])
    assert scan["rows"][1]["Qsca"] != pytest.approx(reference["rows"][0]["Qsca"])
    figure, _ = build_single_figure(
        source_type="PlaneWave", source_values={}, scatterer_type="ThreeLayerSphere",
        scatterer_values={}, representation="nearfields", sampling=24, projection="2d",
    )
    np.testing.assert_allclose([shape.x1 for shape in figure.layout.shapes], [100, 125, 170])


def test_matrix_scan_matches_single_and_preserves_axis_order():
    """Compare two wavelengths, three coatings and a reversed grid against individual particles."""
    inputs = {**SCAN, "source_values": {"wavelength": "510,620"},
              "scatterer_values": {"inner_shell_thickness": "5,17,29"}, "scattering_angle": "180,90,0"}
    result = run_experiment(**inputs, measure=["M11", "M12", "M33", "M34", "I", "Q", "U", "V"],
                            normalization="phase_function", stokes=[1, 0, 0, 1])
    assert result["row_count"] == estimate_sweep_size(**inputs) == 18
    assert result["units"]["scattering_angle"] == "degree"
    assert result["units"]["M11"] == "1 / steradian"
    frame = pd.read_csv(StringIO(export_result_to_csv(result)))
    np.testing.assert_allclose(frame.wavelength * 1e9, np.repeat([510, 620], 9))
    np.testing.assert_allclose(frame.inner_shell_thickness * 1e9, np.tile(np.repeat([5, 17, 29], 3), 2))
    np.testing.assert_allclose(frame.scattering_angle, np.tile([180, 90, 0], 6))
    np.testing.assert_allclose(frame[["I", "Q", "U", "V"]], frame[["M11", "M12", "M34", "M33"]])
    figure, _ = build_single_figure(
        source_type="PlaneWave", source_values={"wavelength": "620"}, scatterer_type="ThreeLayerSphere",
        scatterer_values={"inner_shell_thickness": "29"}, representation="mueller", sampling=25,
        normalization="phase_function", projection="2d",
    )
    for trace in figure.data:
        np.testing.assert_allclose(frame[trace.name].tail(3), trace.y[::-12], atol=1e-14)


def test_ordered_analyzer_cartesian_axes():
    """A plate between crossed polarizers transmits at 45 degrees and blocks at zero."""
    inputs = {**SCAN, "detector_type": "PhotodiodeSet", "detector_values": {"optics": "P 0 | HWP 0,45 | P 0,45,90"}}
    result = run_experiment(**inputs, measure="coupling")
    assert estimate_sweep_size(**inputs) == result["row_count"] == 6
    assert result["parameter_columns"] == ["optic_2:angle", "optic_3:angle"]
    assert result["units"]["optic_2:angle"] == "radian"
    power = np.array([row["coupling"] for row in result["rows"]])
    assert power[0] > 0
    np.testing.assert_allclose(power / power[0], [1, 0.5, 0, 0, 0.5, 1], atol=1e-14)


@pytest.mark.parametrize("changes,field", [
    ({"scattering_angle": "0:181:3"}, "scattering_angle"),
    ({"stokes": "1,2,0,0"}, "stokes"),
    ({"scatterer_values": {"inner_shell_thickness": "-1"}}, "inner_shell_thickness"),
    ({"measure": ["Qsca", "M11"]}, "measure"),
    ({"detector_type": "PhotodiodeSet", "detector_values": {"optics": "P 0", "polarization_filter": "0"}}, "optics"),
    ({"detector_type": "PhotodiodeSet", "measure": "coupling", "detector_values": {"optics": "P 0:90:300 | QWP 0:90:300"}}, "sweep"),
])
def test_invalid_polarization_scan(changes, field):
    """Report invalid or oversized requests before the solver runs."""
    issues = validate_experiment_inputs(**{**SCAN, "measure": "I", **changes})
    assert field in {issue.field for issue in issues}
