"""Regression coverage for population weighting, units, and the dedicated page."""

import json
from io import StringIO

import numpy as np
import pandas as pd
import pytest
from PyMieSim.single import Simulation
from PyMieSim.single.scatterer import Sphere
from PyMieSim.single.source import PlaneWave
from PyMieSim.units import ureg

from PyMieSimX import compute_population_optics, export_population_to_csv
from PyMieSimX.gui.population_service import build_population_distribution


def _values(result):
    return {row["parameter"]: row["value"] for row in result["results"]}


def _single(diameter):
    setup = Simulation(scatterer=Sphere(diameter=diameter * ureg.nm, material=1.5+0.01j, medium=1.33),
                  source=PlaneWave(wavelength=650 * ureg.nm, polarization=0 * ureg.degree,
                                   amplitude=1 * ureg.volt / ureg.meter))
    return {name: float(setup.run(name).magnitude) for name in ("Csca", "Cabs", "Cext", "Qsca", "g")}


def test_monodisperse_matches_single_solver_and_units():
    result = compute_population_optics(distribution="monodisperse", concentration=1e9)
    values = _values(result)
    single = _single(500)
    assert values["mu_s"] == pytest.approx(single["Csca"] * 1e12)
    assert values["mu_a"] == pytest.approx(single["Cabs"] * 1e12)
    assert values["mean_Csca"] == pytest.approx(single["Csca"] * 1e18)
    assert values["mean_Qsca_number"] == pytest.approx(single["Qsca"])
    assert values["mean_Qsca_area"] == pytest.approx(single["Qsca"])
    assert values["g"] == pytest.approx(single["g"])
    assert values["albedo"] == pytest.approx(single["Csca"] / single["Cext"])
    assert values["mu_s_prime"] == pytest.approx(values["mu_s"] * (1-values["g"]))
    assert values["mu_ext"] == pytest.approx(values["mu_s"] + values["mu_a"])
    assert result["results"][0]["unit"] == "mm^-1"
    json.dumps(result, allow_nan=False)
    json.dumps(compute_population_optics(sampling=np.int64(32)), allow_nan=False)


def test_distribution_uses_cross_section_weighted_ratios():
    result = compute_population_optics(distribution="uniform", minimum_nm=100, maximum_nm=900, sampling=16)
    values = _values(result)
    weights = np.array(result["distribution"]["number_fractions"])
    diameters = np.array(result["distribution"]["diameters_nm"])
    singles = [_single(diameter) for diameter in diameters]
    csca = np.array([item["Csca"] for item in singles])
    cext = np.array([item["Cext"] for item in singles])
    g = np.array([item["g"] for item in singles])
    qsca = np.array([item["Qsca"] for item in singles])
    np.testing.assert_allclose(result["distribution"]["scattering_nm2"], weights * csca * 1e18)
    np.testing.assert_allclose(result["distribution"]["absorption_nm2"], weights * (cext - csca) * 1e18, atol=1e-8)
    assert values["g"] == pytest.approx(weights @ (csca*g) / (weights @ csca))
    assert values["albedo"] == pytest.approx(weights @ csca / (weights @ cext))
    assert values["albedo"] != pytest.approx(weights @ (csca/cext))
    assert values["mean_Qsca_number"] == pytest.approx(weights @ qsca)
    assert values["mean_Qsca_area"] == pytest.approx(weights @ csca / (weights @ (np.pi/4*(diameters*1e-9)**2)))
    assert values["mean_Qsca_number"] != pytest.approx(values["mean_Qsca_area"])


def test_concentration_conversion_scaling_and_zero():
    base = _values(compute_population_optics())
    doubled = _values(compute_population_optics(concentration=2e9))
    volume = _values(compute_population_optics(concentration_basis="volume", concentration=base["volume_fraction"]))
    zero = _values(compute_population_optics(concentration=0))
    for name in ("mu_s", "mu_a", "mu_ext", "mu_s_prime"):
        assert doubled[name] == pytest.approx(2*base[name])
        assert volume[name] == pytest.approx(base[name])
        assert zero[name] == 0
    assert volume["number_concentration"] == pytest.approx(1e9)
    for name in ("albedo", "g", "mean_Qsca_number", "mean_Csca"):
        assert doubled[name] == pytest.approx(base[name])
        assert zero[name] == pytest.approx(base[name])


@pytest.mark.parametrize("distribution,width", [("monodisperse", 1.2), ("lognormal", 1.2), ("gaussian", 70), ("uniform", 1.2)])
def test_native_distributions_are_normalized_positive_and_serializable(distribution, width):
    particles = build_population_distribution(distribution=distribution, width=width)
    assert np.sum(particles.number_fractions) == pytest.approx(1)
    assert np.all(particles.diameters.magnitude > 0)
    assert np.all(particles.number_fractions >= 0)
    if distribution in {"gaussian", "uniform"}:
        assert np.all(particles.diameters.to("nm").magnitude >= 100)
        assert np.all(particles.diameters.to("nm").magnitude <= 1000)
    result = compute_population_optics(distribution=distribution, width=width)
    json.dumps(result, allow_nan=False)


def test_lognormal_narrow_limit_and_convergence():
    mono = _values(compute_population_optics(distribution="monodisperse"))
    narrow = _values(compute_population_optics(width=1.0001))
    fine = _values(compute_population_optics(sampling=128))
    standard = _values(compute_population_optics(sampling=64))
    assert narrow["mu_s"] == pytest.approx(mono["mu_s"], rel=1e-5)
    assert fine["mu_s"] == pytest.approx(standard["mu_s"], rel=1e-3)


def test_lossless_matched_and_named_materials():
    assert _values(compute_population_optics(material="1.5"))["albedo"] == pytest.approx(1)
    matched = _values(compute_population_optics(material="1.33"))
    assert matched["mu_s"] == matched["mu_a"] == matched["mu_s_prime"] == 0
    assert matched["g"] is None and matched["albedo"] is None
    assert _values(compute_population_optics(material="fused_silica"))["mu_s"] > 0


@pytest.mark.parametrize("kwargs", [
    {"wavelength_nm": "600:700:3"}, {"wavelength_nm": 0}, {"wavelength_nm": None},
    {"wavelength_nm": float("nan")}, {"concentration": -1}, {"concentration": 1e30},
    {"concentration_basis": "mass"}, {"concentration_basis": "volume", "concentration": 1.1},
    {"distribution": "other"}, {"sampling": 257}, {"sampling": 15}, {"sampling": 16.5},
    {"width": 1}, {"width": 3.1}, {"diameter_nm": -5},
    {"distribution": "gaussian", "minimum_nm": -1},
    {"distribution": "uniform", "minimum_nm": 1000, "maximum_nm": 100},
    {"distribution": "gaussian", "diameter_nm": 2000}, {"distribution": "gaussian", "width": 0},
    {"material": "1.5,1.6"}, {"material": ""}, {"material": "1.5-0.01j"},
    {"medium": "1.33+0.1j"}, {"medium": "0"}, {"material": "nan"},
    {"distribution": "monodisperse", "diameter_nm": 1e9},
])
def test_invalid_inputs_are_rejected(kwargs):
    with pytest.raises(ValueError):
        compute_population_optics(**kwargs)


def test_export_retains_properties_units_and_distribution():
    result = compute_population_optics()
    csv_text = export_population_to_csv(result)
    frame = pd.read_csv(StringIO(csv_text.split("\n\n")[0]))
    assert frame["parameter"].tolist() == [row["parameter"] for row in result["results"]]
    assert frame.loc[0, "unit"] == "mm^-1"
    assert "wavelength_nm,650" in csv_text
    assert "diameter_nm,number_fraction" in csv_text
    assert len(csv_text.split("diameter_nm,number_fraction")[1].strip().splitlines()) == 128
