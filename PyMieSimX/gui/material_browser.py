"""Inspect PyOptik data before applying a material to the current simulation."""

import numpy as np
from PyMieSim.units import ureg
from PyOptik import load_material
from PyMieSimX.gui.material_catalog import _catalog, ensure_material_catalog, material_dropdown_options


def material_spectrum(*, identifier: str, wavelength_nm: float, lower_nm: float, upper_nm: float) -> dict:
    """Evaluate one supported dataset inside its published wavelength bounds.

    Parameters
    ----------
    identifier : str
        PyOptik page identifier from the selection list.
    wavelength_nm, lower_nm, upper_nm : float
        Vacuum wavelength for the readout and requested plot limits in nm.

    Returns
    -------
    dict
        Validity bounds in nm, sampled wavelengths and complex refractive
        indices, and a scalar probe value or None outside the dataset.
    """
    if identifier not in {option["value"] for option in material_dropdown_options()}:
        raise ValueError("Select an available material.")
    if not np.all(np.isfinite([wavelength_nm, lower_nm, upper_nm])) or not (0 < lower_nm < upper_nm and wavelength_nm > 0):
        raise ValueError("Use positive wavelengths with the lower limit below the upper limit.")
    model = load_material(name=identifier, catalog=_catalog(path=ensure_material_catalog()))
    minimum, maximum = model.wavelength_bound.to("nm").magnitude
    start, stop = max(lower_nm, minimum), min(upper_nm, maximum)
    if start >= stop:
        raise ValueError(f"{identifier} has data from {minimum:g} to {maximum:g} nm. Adjust the plot limits.")
    # Keep unit round trips at published endpoints inside the tabulated range.
    wavelengths = np.linspace(np.nextafter(start, stop), np.nextafter(stop, start), 301)
    probe = None
    if minimum <= wavelength_nm <= maximum:
        wavelengths = np.append(wavelengths, np.clip(wavelength_nm, np.nextafter(minimum, maximum), np.nextafter(maximum, minimum)))
    indices = np.asarray(model.compute_refractive_index(wavelengths * ureg.nm), dtype=complex)
    if not np.isfinite(indices).all():
        raise ValueError(f"No finite refractive index for {identifier} in this interval.")
    if len(wavelengths) > 301:
        probe = indices[-1]
        wavelengths, indices = wavelengths[:-1], indices[:-1]
    return {"minimum": minimum, "maximum": maximum, "wavelengths": wavelengths, "indices": indices, "probe": probe}
