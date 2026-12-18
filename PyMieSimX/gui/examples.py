"""Curated examples that open reproducible, automatically run simulations."""

from urllib.parse import urlencode
from PyMieSimX.gui.defaults import DEFAULT_PLOT_SETTINGS
from PyMieSimX.gui.schemas import SECTION_FIELDS, SINGLE_SOURCE_FIELDS, SINGLE_SCATTERER_FIELDS
from PyMieSimX.gui.sharing import control_key, encode_simulation


GOLD = "main/Au/Olmon-ev"
SILVER = "main/Ag/Johnson"
SILICA = "main/SiO2/Malitson"


def _fields(section, specs, values):
    return {control_key({"kind": "field", "section": section, "name": spec.name}):
            values.get(spec.name, spec.default) for spec in specs}


def _sweep(wavelength, particles, *, model="SphereSet", axis="wavelength", measures=None):
    controls = {
        "source-type": "PlaneWaveSet", "scatterer-type": model, "detector-type": "None",
        "measure-select": measures or ["Qsca", "Qabs", "Qext"],
        "x-axis-select": axis, "plot-experiment-projection": "cartesian",
        **_fields("source", SECTION_FIELDS["source"]["PlaneWaveSet"], {"wavelength": wavelength}),
        **_fields("scatterer", SECTION_FIELDS["scatterer"][model], particles),
    }
    return {"v": 1, "page": "/experiment", "controls": controls, "plot_settings": dict(DEFAULT_PLOT_SETTINGS)}


def _single(*, diameter="1000", material="organic/polystyrene/Sultanova", representation="s1s2", wavelength="633"):
    """Build a plane-wave setup for one sphere in water."""
    controls = {
        "single-source-type": "PlaneWave", "single-scatterer-type": "Sphere",
        "single-representation": representation, "single-sampling": "180",
        "single-projection": {"s1s2": "polar_1d", "nearfields": "2d", "spf": "3d_radial"}[representation],
        "single-nearfield-mode": ["absolute"], "single-include-incident-field": ["include"],
        **_fields("single-source", SINGLE_SOURCE_FIELDS["PlaneWave"], {"wavelength": wavelength}),
        **_fields("single-scatterer", SINGLE_SCATTERER_FIELDS["Sphere"], {
            "diameter": diameter, "material": material, "medium": "1.33"}),
    }
    return {"v": 1, "page": "/single", "controls": controls, "plot_settings": dict(DEFAULT_PLOT_SETTINGS)}


def _suspension(*, distribution="lognormal", width="1.25", minimum="100", maximum="1500"):
    controls = {f"population-{name}": value for name, value in {
        "wavelength": "633", "distribution": distribution, "diameter": "500", "width": width,
        "minimum": minimum, "maximum": maximum, "sampling": "96", "concentration-basis": "number",
        "concentration": "1e8",
    }.items()}
    controls.update({control_key({"kind": "field", "section": "population", "name": name}): value
                     for name, value in {"material": SILICA, "medium": "1.33"}.items()})
    return {"v": 1, "page": "/population", "controls": controls, "plot_settings": {}}


EXAMPLES = (
    {
        "id": "gold-resonance", "title": "Gold nanoparticle resonances", "topic": "Plasmonics",
        "description": "Compare the scattering, absorption, and extinction spectra of a gold nanosphere in water.",
        "parameters": [("Particle", "80 nm gold sphere"), ("Wavelength", "400–850 nm · 181 points"), ("Medium", "n = 1.33")],
        "setup": _sweep("400:850:181", {"diameter": "80", "material": GOLD, "medium": "1.33"}),
    },
    {
        "id": "gold-near-field", "title": "Electric field around gold", "topic": "Near fields",
        "description": "Locate the strongest total field on a central slice through a gold nanosphere in water.",
        "parameters": [("Particle", "80 nm gold sphere"), ("Wavelength", "532 nm"), ("View", "|E| · 180 × 180 samples")],
        "setup": _single(diameter="80", material=GOLD, representation="nearfields", wavelength="532"),
    },
    {
        "id": "silica-suspension", "title": "Optics of a silica suspension", "topic": "Ensemble optics",
        "description": "Combine a lognormal size distribution and concentration to calculate the optical properties of a dilute suspension.",
        "parameters": [("Distribution", "500 nm median · GSD 1.25"), ("Concentration", "10⁸ particles/mL"), ("Illumination", "633 nm · n = 1.33")],
        "setup": _suspension(),
    },
    {
        "id": "silica-size", "title": "From Rayleigh to Mie scattering", "topic": "Particle size",
        "description": "Sweep the diameter of a silica sphere at a fixed wavelength to explore how scattering changes with size.",
        "parameters": [("Particle", "Silica · 30–1600 nm diameter"), ("Wavelength", "633 nm"), ("Medium", "n = 1.00")],
        "setup": _sweep("633", {"diameter": "30:1600:160", "material": SILICA, "medium": "1.0"},
                        axis="diameter", measures=["Qsca", "Qext"]),
    },
    {
        "id": "gold-nanoshell", "title": "Tune a gold nanoshell", "topic": "Core–shell particles",
        "description": "Compare three gold shell thicknesses around the same silica core across a wavelength sweep.",
        "parameters": [("Core", "80 nm silica diameter"), ("Gold shell", "5, 15, and 30 nm thick"), ("Wavelength", "450–1100 nm · n = 1.33")],
        "setup": _sweep("450:1100:161", {"core_diameter": "80", "shell_thickness": "5,15,30",
                         "core_material": SILICA, "shell_material": GOLD, "medium": "1.33"}, model="CoreShellSet"),
    },
    {
        "id": "bead-angular", "title": "Where does a bead scatter light?", "topic": "Angular scattering",
        "description": "Inspect the two angular scattering amplitudes of a micrometre-sized polystyrene bead in water.",
        "parameters": [("Particle", "1 µm polystyrene bead"), ("Wavelength", "633 nm · linear polarization"), ("View", "S1 / S2 · 180 samples · n = 1.33")],
        "setup": _single(),
    },
    {
        "id": "silver-resonance", "title": "Silver nanoparticle resonances", "topic": "Plasmonics",
        "description": "Explore the wavelength-dependent response of a silver nanosphere immersed in water.",
        "parameters": [("Particle", "60 nm silver sphere"), ("Wavelength", "300–650 nm · 141 points"), ("Medium", "n = 1.33")],
        "setup": _sweep("300:650:141", {"diameter": "60", "material": SILVER, "medium": "1.33"}),
    },
    {
        "id": "size-index-contrast", "title": "Size dependence in air and water", "topic": "Particle size",
        "description": "Compare scattering efficiency for the same silica diameter sweep in two surrounding media.",
        "parameters": [("Particle", "Silica · 50–1500 nm diameter"), ("Wavelength", "633 nm"), ("Media", "n = 1.00 and 1.33")],
        "setup": _sweep("633", {"diameter": "50:1500:151", "material": SILICA, "medium": "1.00,1.33"},
                        axis="diameter", measures=["Qsca"]),
    },
    {
        "id": "silica-coated-gold", "title": "A dielectric coating on gold", "topic": "Core–shell particles",
        "description": "Vary the thickness of a silica coating around a gold core and compare the extinction spectra.",
        "parameters": [("Core", "60 nm gold diameter"), ("Silica shell", "5, 15, and 30 nm thick"), ("Wavelength", "450–850 nm · n = 1.33")],
        "setup": _sweep("450:850:121", {"core_diameter": "60", "shell_thickness": "5,15,30",
                         "core_material": GOLD, "shell_material": SILICA, "medium": "1.33"},
                        model="CoreShellSet", measures=["Qext"]),
    },
    {
        "id": "small-bead-angular", "title": "Angular pattern of a small bead", "topic": "Angular scattering",
        "description": "Compare this 80 nm bead with the 1 µm bead under the same illumination to isolate the effect of particle size.",
        "parameters": [("Particle", "80 nm polystyrene bead"), ("Wavelength", "633 nm · linear polarization"), ("View", "S1 / S2 · 180 samples · n = 1.33")],
        "setup": _single(diameter="80"),
    },
    {
        "id": "gaussian-suspension", "title": "A narrow Gaussian size distribution", "topic": "Ensemble optics",
        "description": "Compare a narrow silica bead population with the lognormal suspension at the same number concentration.",
        "parameters": [("Distribution", "500 nm mean · 25 nm standard deviation"), ("Concentration", "10⁸ particles/mL"), ("Illumination", "633 nm · n = 1.33")],
        "setup": _suspension(distribution="gaussian", width="25"),
    },
    {
        "id": "forward-lobe", "title": "Forward scattering in 3D", "topic": "Angular scattering",
        "description": "Rotate the radial phase function and follow its forward lobe along the incident beam.",
        "parameters": [("Particle", "1 µm polystyrene bead"), ("Wavelength", "633 nm"), ("View", "Radial phase function · water")],
        "setup": _single(representation="spf"),
    },
    {
        "id": "dielectric-resonances", "title": "High-index dielectric resonances", "topic": "Particle size",
        "description": "Find the scattering peaks as a lossless sphere grows at fixed refractive index.",
        "parameters": [("Diameter", "60–800 nm · 301 points"), ("Wavelength", "633 nm"), ("Indices", "Sphere 3.5 · air 1.0")],
        "setup": _sweep("633", {"diameter": "60:800:301", "material": "3.5", "medium": "1.0"},
                        axis="diameter", measures=["Qsca"]),
    },
    {
        "id": "uniform-suspension", "title": "Equal counts across particle sizes", "topic": "Ensemble optics",
        "description": "Compare the scattering contributions of small and large beads when each diameter bin is equally populated.",
        "parameters": [("Distribution", "Uniform · 100–900 nm"), ("Concentration", "10⁸ silica beads/mL"), ("Illumination", "633 nm · water")],
        "setup": _suspension(distribution="uniform", minimum="100", maximum="900"),
    },
    {
        "id": "silica-near-field", "title": "Electric field around silica", "topic": "Near fields",
        "description": "Compare this field map with the gold sphere at the same size, wavelength and medium index.",
        "parameters": [("Particle", "80 nm silica sphere"), ("Wavelength", "532 nm"), ("View", "|E| · 180 × 180 samples")],
        "setup": _single(diameter="80", material=SILICA, representation="nearfields", wavelength="532"),
    },
)


def example_link(example):
    """Build a portable link using the same format as user-shared simulations."""
    setup = example["setup"]
    return setup["page"] + "?" + urlencode({"simulation": encode_simulation(setup)})
