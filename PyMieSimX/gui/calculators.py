"""Public calculator descriptions and bounded inputs shared by Studio and search previews."""

from dataclasses import dataclass
from math import isfinite
from urllib.parse import parse_qs

MIE = "/mie-scattering-calculator"
RAYLEIGH = "/rayleigh-scattering"
SHELL = "/core-shell-scattering"
PHASE = "/phase-function"
EFFICIENCY = "/scattering-efficiency"
POPULATION = "/particle-size-distribution"
DETECTOR = "/detector-collection"
PAPER = "https://doi.org/10.1364/OPTCON.473102"
TUTORIALS = "https://martinpdes.github.io/PyMieSim-Studio/docs/latest/tutorials.html"
THEORY = "https://martinpdes.github.io/PyMieSim/docs/latest/theory.html"


@dataclass(frozen=True, kw_only=True)
class Calculator:
    """Scientific copy, form fields and plot title for a canonical calculator URL."""

    name: str
    title: str
    description: str
    fields: tuple[str, ...]
    plot: str
    equation: str
    interpretation: str
    limitation: str
    related: tuple[str, str]


FIELDS = {
    "wavelength": ("Vacuum wavelength (nm)", 650, 300, 2000),
    "diameter": ("Sphere diameter (nm)", 500, 10, 2000),
    "index": ("Particle index", 1.5, 1, 3),
    "medium": ("Medium index", 1, 1, 2),
    "loss": ("Extinction coefficient k", 0.01, 0, 1),
    "start": ("Minimum diameter (nm)", 10, 1, 1999),
    "stop": ("Maximum diameter (nm)", 850, 2, 2000),
    "core": ("Core diameter (nm)", 200, 20, 1000),
    "core_index": ("Core index", 1.59, 1, 3),
    "shell_index": ("Shell index", 1.45, 1, 3),
    "thickness": ("Maximum shell thickness (nm)", 80, 2, 300),
    "polarization": ("Polarization angle (°)", 0, 0, 180),
    "axis": ("Scan variable", "diameter", None, None),
    "median": ("Median diameter (nm)", 250, 20, 600),
    "width": ("Geometric standard deviation", 1.15, 1.01, 1.25),
    "density": ("Particles per mL", 1000000, 1, 1e9),
    "angle": ("Detector offset (°)", 0, 0, 180),
    "aperture": ("Maximum detector NA", 0.9, 0.1, 0.99),
    "power": ("Source power (mW)", 1, 0.01, 100),
}
SPHERE = ("wavelength", "diameter", "index", "medium")
CALCULATORS = {
    MIE: Calculator(
        name="Mie scattering",
        title="Mie scattering calculator",
        description="Calculate scattering, absorption and extinction efficiencies for a homogeneous sphere under plane-wave illumination.",
        fields=(*SPHERE, "loss"),
        plot="Efficiency by process",
        equation="Qext = Qsca + Qabs     ·     Csca = Qsca × πd² / 4",
        interpretation="Extinction measures power removed from the incident wave. Scattering redirects part of it and the particle absorbs the rest. Set k to zero to test energy balance.",
        limitation="Enter the absolute particle index as n and a nonnegative k. The solver uses n + ik and a transparent host. Efficiencies are normalized by projected area.",
        related=(EFFICIENCY, SHELL),
    ),
    RAYLEIGH: Calculator(
        name="Rayleigh scattering",
        title="Rayleigh scattering calculator",
        description="Compare the Rayleigh dipole approximation with Lorenz–Mie theory and find where the scattering efficiency differs by more than 5%.",
        fields=("wavelength", "start", "stop", "index", "medium"),
        plot="Scattering efficiency vs diameter",
        equation="Qᴿ = (8/3) x⁴ |(m² − 1)/(m² + 2)|²",
        interpretation="Use x = π nₘ d / λ₀ and m = nₚ / nₘ, where λ₀ is vacuum wavelength. Doubling a sufficiently small diameter multiplies the efficiency by 16.",
        limitation="For real indices, the first sampled error above 5% depends on contrast and grid spacing. Relative error is measured against Mie theory and can decrease again.",
        related=(MIE, EFFICIENCY),
    ),
    SHELL: Calculator(
        name="Core-shell scattering",
        title="Core-shell scattering calculator",
        description="Sweep radial shell thickness around a spherical core and compare scattering cross sections at fixed wavelength.",
        fields=("wavelength", "core", "thickness", "core_index", "shell_index", "medium"),
        plot="Coating response",
        equation="dₒᵤₜ = dcore + 2t     ·     Csca = Qsca × πdₒᵤₜ² / 4",
        interpretation="Changing thickness alters the outer area and the optical contrast. Match the shell index to the medium to make the coating optically invisible.",
        limitation="The scan begins at 1 nm. The model assumes a concentric, uniform, lossless shell and a spherical core. A matched shell leaves cross section constant even as efficiency changes.",
        related=(MIE, POPULATION),
    ),
    PHASE: Calculator(
        name="Phase function",
        title="Mie scattering phase function calculator",
        description="Explore the angular scattering pattern of a linearly polarized plane wave incident on a sphere. Vary diameter, polarization and refractive index.",
        fields=(*SPHERE, "polarization"),
        plot="Angular scattering pattern",
        equation="I ∝ |Eθ|² + |Eφ|²",
        interpretation="Each direction on a 3D surface represents a viewing angle. Radius is intensity divided by the peak for that polarization. Look for an intense forward lobe as diameter grows and rotate the polarization to see how azimuthal structure changes.",
        limitation="Color shows the solver’s scattering intensity for a 1 V/m plane wave. It is not normalized to unit solid-angle integral. A finite detector integrates over a cone.",
        related=(DETECTOR, RAYLEIGH),
    ),
    EFFICIENCY: Calculator(
        name="Scattering efficiency",
        title="Scattering efficiency calculator",
        description="Find Mie resonances by scanning sphere diameter or vacuum wavelength. Compare scattering efficiency with the geometric cross section.",
        fields=("axis", *SPHERE),
        plot="Scattering efficiency scan",
        equation="Qsca = Csca / (πd² / 4)",
        interpretation="The incident wave extends beyond the particle outline. A cross section larger than the projected area gives an efficiency above one without violating energy conservation.",
        limitation="Scan from 10 nm to the entered diameter or from 300 nm to the entered wavelength. Indices stay constant. The largest sampled value can miss a narrow resonance.",
        related=(RAYLEIGH, MIE),
    ),
    POPULATION: Calculator(
        name="Size distribution",
        title="Particle size distribution calculator",
        description="Calculate the mean scattering cross section and scattering coefficient of a dilute lognormal population of homogeneous spheres.",
        fields=("wavelength", "median", "width", "density", "index", "medium"),
        plot="Number weights by diameter",
        equation="⟨Csca⟩ = Σ wᵢ Csca(dᵢ)     ·     μs = N ⟨Csca⟩",
        interpretation="The weights are number fractions at quadrature nodes and sum to one. A small population of large particles can contribute disproportionately to scattered power.",
        limitation="The geometric standard deviation controls the spread. Number density N is converted from particles per mL. Independent scattering excludes multiple scattering and particle interactions.",
        related=(SHELL, EFFICIENCY),
    ),
    DETECTOR: Calculator(
        name="Detector collection",
        title="Detector collection calculator",
        description="Calculate scattered power reaching an ideal photodiode as numerical aperture increases. Adjust detector offset to compare forward and side collection.",
        fields=(*SPHERE, "aperture", "angle", "power"),
        plot="Photodiode collection",
        equation="NA = nₘ sin θ     ·     Pdet = ∫cone (dPsca / dΩ) dΩ",
        interpretation="The cone half-angle θ grows with detector NA. Zero offset looks forward and 90° looks sideways. Compare both positions at the same aperture.",
        limitation="The scan starts at NA 0.05. The source uses Gaussian peak irradiance with source NA 0.2 and a plane-wave pattern at 0° polarization. Only scattered light is included.",
        related=(PHASE, MIE),
    ),
}


def parse_inputs(*, path, values):
    """Validate form or shared values against the same finite physical ranges.

    Returns
    -------
    dict
        Numerical values in displayed units and the optional scan axis.
    """
    parsed = {}
    for key in CALCULATORS[path].fields:
        label, default, low, high = FIELDS[key]
        value = values.get(key, default)
        if key == "axis":
            if value not in ("diameter", "wavelength"):
                raise ValueError("Choose diameter or wavelength.")
            parsed[key] = value
            continue
        try:
            number = float(value)
        except (ValueError, TypeError, OverflowError):
            number = float("nan")
        if not isfinite(number) or not low <= number <= high:
            raise ValueError(f"{label} must be between {low:g} and {high:g}.")
        parsed[key] = number
    if path == RAYLEIGH and parsed["start"] >= parsed["stop"]:
        raise ValueError("Maximum diameter must exceed minimum diameter.")
    if path == EFFICIENCY and parsed[parsed["axis"]] <= FIELDS[parsed["axis"]][2]:
        raise ValueError("Choose a scan endpoint above the minimum.")
    if path in (RAYLEIGH, PHASE) and parsed["index"] == parsed["medium"]:
        raise ValueError("Choose different indices to produce a nonzero scattering signal.")
    return parsed


def shared_inputs(*, path, search):
    """Decode a calculator query without accepting arbitrary sweep expressions."""
    query = parse_qs(search.lstrip("?"), keep_blank_values=True, max_num_fields=40)
    return parse_inputs(path=path, values={key: items[0] for key, items in query.items()})
