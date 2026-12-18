"""Rebuild the three lesson datasets and editable calculator links in this directory.

Run with PyMieSimX 0.5.11 and PyMieSim 6.6.1. The source uses the Gaussian
peak irradiance and a plane-wave scattering pattern in air.
"""

import csv
from math import asin, degrees, pi
from pathlib import Path
from PyMieSimX import run_experiment
from PyMieSimX.gui.sharing import control_key, encode_simulation, read_simulation

DIRECTORY = Path(__file__).resolve().parent
WAVELENGTH_NM = 650
POWER_W = 0.001
SOURCE_NA = 0.2


def setup(*, diameter, index, aperture=None, sampling=2000):
    """Build a diameter scan in nm or an on-axis detector NA scan.

    Parameters
    ----------
    diameter : str
        Diameter or start:stop:count in nm.
    index : float
        Real sphere index in air.
    aperture : str, optional
        Detector NA range. Omitting it selects scattering efficiency.
    sampling : int
        Angular samples per detector cone.

    Returns
    -------
    dict
        PyMieSimX experiment inputs, with power in watts and angles in degrees.
    """
    return dict(
        source_type="GaussianSet",
        source_values=dict(
            wavelength=str(WAVELENGTH_NM),
            polarization="0",
            optical_power=str(POWER_W),
            numerical_aperture=str(SOURCE_NA),
        ),
        scatterer_type="SphereSet",
        scatterer_values=dict(diameter=diameter, material=str(index), medium="1.0"),
        detector_type="PhotodiodeSet" if aperture else "None",
        detector_values=dict(
            numerical_aperture=aperture, gamma_offset="0", phi_offset="0", sampling=str(sampling), medium="1.0"
        )
        if aperture
        else {},
        measure="coupling" if aperture else "Qsca",
    )


def save(*, name, inputs, rows):
    """Write numeric CSV rows and a validated share link for one named lesson."""
    controls = {
        "measure-select": [inputs["measure"]],
        "x-axis-select": "diameter" if inputs["detector_type"] == "None" else "numerical_aperture",
        "plot-experiment-projection": "cartesian",
    }
    for section in ("source", "scatterer", "detector"):
        controls[f"{section}-type"] = inputs[f"{section}_type"]
        for field, value in inputs[f"{section}_values"].items():
            controls[control_key({"kind": "field", "section": section, "name": field})] = value
    payload = {"v": 1, "page": "/experiment", "controls": controls}
    query = "?simulation=" + encode_simulation(payload)
    assert read_simulation(query, "/experiment") == payload
    with (DIRECTORY / f"{name}.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    link = f"https://pymiesim.onrender.com/experiment{query}"
    (DIRECTORY / f"{name}.inc").write_text(
        f"`Edit this simulation in PyMieSimX <{link}>`__ · :download:`Download CSV <../lessons/{name}.csv>`\n"
    )


def main():
    """Compute efficiency, approximation error and collection from solver outputs."""
    inputs = setup(diameter="10:250:121", index=1.5)
    rows = []
    for point in run_experiment(**inputs)["rows"]:
        diameter = round(point["diameter"] * 1e9, 8)
        size = pi * diameter / WAVELENGTH_NM
        rayleigh = 8 / 3 * size**4 * ((1.5**2 - 1) / (1.5**2 + 2)) ** 2
        error = 100 * abs(rayleigh - point["Qsca"]) / point["Qsca"]
        rows.append(dict(diameter_nm=diameter, error_percent=error, x=size, Qsca=point["Qsca"], rayleigh=rayleigh))
    save(name="rayleigh", inputs=inputs, rows=rows)

    inputs = setup(diameter="100:2200:421", index=1.59)
    rows = []
    for point in run_experiment(**inputs)["rows"]:
        diameter = round(point["diameter"] * 1e9, 8)
        area = pi * (diameter / 2000) ** 2
        rows.append(dict(diameter_nm=diameter, Qsca=point["Qsca"], area_um2=area, Csca_um2=area * point["Qsca"]))
    save(name="resonances", inputs=inputs, rows=rows)

    inputs = setup(diameter="500", index=1.4, aperture="0.05:0.95:91")
    efficiency = run_experiment(**setup(diameter="500", index=1.4))["rows"][0]["Qsca"]
    waist_nm = 0.61 * WAVELENGTH_NM / SOURCE_NA
    scattered = 2 * POWER_W / (pi * waist_nm**2) * efficiency * pi * 250**2
    rows = []
    for point in run_experiment(**inputs)["rows"]:
        fraction = point["coupling"] / scattered
        assert 0 < fraction < 1
        rows.append(
            dict(
                NA=round(point["NA"], 8),
                collected_percent=100 * fraction,
                half_angle_deg=degrees(asin(point["NA"])),
                power_uW=point["coupling"] * 1e6,
            )
        )
    save(name="collection", inputs=inputs, rows=rows)


if __name__ == "__main__":
    main()
