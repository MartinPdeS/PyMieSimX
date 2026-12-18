"""Interactive sphere explorer with bounded wavelength sampling."""

from functools import lru_cache
import numpy as np
from flask import Blueprint, request
from PyMieSim import Measure, PlaneWave, PolarizationState, Simulation, Sphere, ureg

studio = Blueprint("studio", __name__, static_folder="studio", static_url_path="/studio/static")


@studio.get("/studio/spectrum")
def spectrum():
    """Return a lossless sphere sweep for a diameter in nm and real index in air."""
    diameter = request.args.get("diameter", type=int)
    index = request.args.get("index", type=float)
    if diameter is None or not 100 <= diameter <= 1500 or index is None or not 1.05 <= index <= 2.5:
        return {"error": "Choose a diameter of 100–1500 nm and an index of 1.05–2.50."}, 400
    return {"samples": sphere_sweep(diameter=diameter, index=index)}


@lru_cache(maxsize=12)
def sphere_sweep(*, diameter: int, index: float) -> list[dict]:
    """Compute unpolarized intensities and scattering efficiencies.

    Parameters
    ----------
    diameter : int
        Sphere diameter in nanometers.
    index : float
        Real, wavelength-independent refractive index in air.

    Returns
    -------
    list of dict
        Vacuum wavelength in nm, dimensionless Qsca and 361 angular intensities
        normalized to their peak, from forward to backward in half-degree steps.
    """
    angles = np.linspace(0, np.pi, 361) * ureg.radian
    samples = []
    for wavelength in range(400, 801, 4):
        source = PlaneWave(
            wavelength=wavelength * ureg.nanometer,
            polarization=PolarizationState(angle=0 * ureg.degree),
            amplitude=1 * ureg.volt / ureg.meter,
        )
        simulation = Simulation(
            source=source,
            scatterer=Sphere(diameter=diameter * ureg.nanometer, material=index, medium=1.0),
        )
        perpendicular, parallel = simulation.get_s1s2(angles=angles)
        intensity = (abs(perpendicular.magnitude) ** 2 + abs(parallel.magnitude) ** 2) / 2
        samples.append({
            "wavelength": wavelength,
            "efficiency": float(simulation.run(Measure.QSCA).magnitude),
            "intensity": (intensity / intensity.max()).round(10).tolist(),
        })
    return samples
