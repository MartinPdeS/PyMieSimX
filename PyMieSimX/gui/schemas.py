"""Declarative field schemas for Studio experiments."""

from dataclasses import dataclass
from typing import Any, Optional

from PyMieSim.units import ureg


@dataclass(frozen=True)
class FieldSpec:
    """Describe one configurable experiment field rendered by Studio."""

    name: str
    label: str
    kind: str
    default: str
    unit: Optional[Any] = None
    optional: bool = False
    help_text: str = ""
    placeholder: str = ""


POPULATION_OPTICAL_FIELDS = (
    FieldSpec("material", "Particle material", "material", "1.5+0.01j", help_text="Use one refractive index n+ik (k ≥ 0), or switch to Material to choose a PyOptik material."),
    FieldSpec("medium", "Medium", "medium", "1.33", help_text="Use one positive real refractive index, or switch to Material to choose a named medium."),
)


SOURCE_FIELDS = {
    "GaussianSet": (
        FieldSpec("wavelength", "Wavelength", "quantity", "600:1000:150", ureg.nanometer, help_text="Use a single value, comma-separated values, or start:end:count."),
        FieldSpec("polarization", "Polarization", "polarization", "0,90", ureg.degree, help_text="Angles in degrees used to build a PolarizationSet."),
        FieldSpec("optical_power", "Optical Power", "quantity", "1e-3", ureg.watt),
        FieldSpec("numerical_aperture", "Numerical Aperture", "numeric", "0.2"),
    ),
    "PlaneWaveSet": (
        FieldSpec("wavelength", "Wavelength", "quantity", "400:1000:350", ureg.nanometer),
        FieldSpec("polarization", "Polarization", "polarization", "0", ureg.degree),
        FieldSpec("amplitude", "Amplitude", "quantity", "1", ureg.volt / ureg.meter),
    ),
}

THREE_LAYER_FIELDS = (
    FieldSpec("core_diameter", "Core diameter", "quantity", "200", ureg.nanometer),
    FieldSpec("inner_shell_thickness", "Inner shell thickness", "thickness", "25", ureg.nanometer),
    FieldSpec("outer_shell_thickness", "Outer shell thickness", "thickness", "45", ureg.nanometer),
    FieldSpec("core_material", "Core material", "material", "1.61"),
    FieldSpec("inner_shell_material", "Inner shell material", "material", "2.03"),
    FieldSpec("outer_shell_material", "Outer shell material", "material", "1.42"),
    FieldSpec("medium", "Medium", "medium", "1.33"),
)

SCATTERER_FIELDS = {
    "SphereSet": (
        FieldSpec("diameter", "Diameter", "quantity", "100,200", ureg.nanometer),
        FieldSpec("material", "Material", "material", "4", help_text="Use refractive indices, complex values, or names such as fused_silica or silver."),
        FieldSpec("medium", "Medium", "medium", "1.0", help_text="Use refractive indices or named media such as water."),
    ),
    "InfiniteCylinderSet": (
        FieldSpec("diameter", "Diameter", "quantity", "400:1400:3", ureg.nanometer),
        FieldSpec("material", "Material", "material", "1.4", help_text="Use refractive indices (for example 1.45) or named materials (for example gold)."),
        FieldSpec("medium", "Medium", "medium", "1.0"),
    ),
    "CoreShellSet": (
        FieldSpec("core_diameter", "Core Diameter", "quantity", "800:1000:3", ureg.nanometer),
        FieldSpec("shell_thickness", "Shell Thickness", "quantity", "300", ureg.nanometer),
        FieldSpec("core_material", "Core Material", "material", "1.4", help_text="Use refractive indices or named materials (for example fused_silica)."),
        FieldSpec("shell_material", "Shell Material", "material", "1.5", help_text="Use refractive indices or named materials (for example silver)."),
        FieldSpec("medium", "Medium", "medium", "1.0"),
    ),
    "ThreeLayerSphereSet": THREE_LAYER_FIELDS,
}

DETECTOR_FIELDS = {
    "None": (),
    "PhotodiodeSet": (
        FieldSpec("numerical_aperture", "Numerical Aperture", "numeric", "0.2"),
        FieldSpec("gamma_offset", "Gamma Offset", "quantity", "0", ureg.degree),
        FieldSpec("phi_offset", "Phi Offset", "quantity", "0", ureg.degree),
        FieldSpec("sampling", "Sampling", "integer", "200"),
        FieldSpec("polarization_filter", "Polarization Filter", "quantity", "", ureg.degree, optional=True, placeholder="None"),
        FieldSpec("medium", "Detector Medium", "medium", "1.0", optional=True, placeholder="1.0 (default)"),
        FieldSpec("optics", "Ordered optics (°)", "optics", "", optional=True,
                  help_text="Use P (linear polarizer), HWP or QWP in beam order, e.g. QWP 45 | P 0:180:37. Leave Polarization Filter blank."),
    ),
    "CoherentModeSet": (
        FieldSpec("mode_number", "Mode Number", "mode", "LP01", help_text="Use a single mode label or comma-separated labels such as LP01,HG11."),
        FieldSpec("numerical_aperture", "Numerical Aperture", "numeric", "0.1"),
        FieldSpec("gamma_offset", "Gamma Offset", "quantity", "0", ureg.degree),
        FieldSpec("phi_offset", "Phi Offset", "quantity", "0", ureg.degree),
        FieldSpec("rotation", "Rotation", "quantity", "0", ureg.degree),
        FieldSpec("sampling", "Sampling", "integer", "200"),
        FieldSpec("polarization_filter", "Polarization Filter", "quantity", "", ureg.degree, optional=True, placeholder="None"),
        FieldSpec("medium", "Detector Medium", "medium", "1.0", optional=True, placeholder="1.0 (default)"),
    ),
}

SECTION_FIELDS = {
    "source": SOURCE_FIELDS,
    "scatterer": SCATTERER_FIELDS,
    "detector": DETECTOR_FIELDS,
}


SINGLE_SOURCE_FIELDS = {
    "Gaussian": (
        FieldSpec("wavelength", "Wavelength", "quantity", "632.8", ureg.nanometer),
        FieldSpec("polarization", "Polarization", "quantity", "0", ureg.degree),
        FieldSpec("optical_power", "Optical Power", "quantity", "1e-3", ureg.watt),
        FieldSpec("numerical_aperture", "Numerical Aperture", "numeric", "0.2"),
    ),
    "PlaneWave": (
        FieldSpec("wavelength", "Wavelength", "quantity", "632.8", ureg.nanometer),
        FieldSpec("polarization", "Polarization", "quantity", "0", ureg.degree),
        FieldSpec("amplitude", "Amplitude", "quantity", "1", ureg.volt / ureg.meter),
    ),
}

SINGLE_SCATTERER_FIELDS = {
    "Sphere": (
        FieldSpec("diameter", "Diameter", "quantity", "200", ureg.nanometer),
        FieldSpec("material", "Material", "material", "1.4", help_text="Use refractive indices (for example 1.45) or named materials (for example gold)."),
        FieldSpec("medium", "Medium", "medium", "1.0"),
    ),
    "InfiniteCylinder": (
        FieldSpec("diameter", "Diameter", "quantity", "200", ureg.nanometer),
        FieldSpec("material", "Material", "material", "1.4", help_text="Use refractive indices (for example 1.45) or named materials (for example gold)."),
        FieldSpec("medium", "Medium", "medium", "1.0"),
    ),
    "CoreShell": (
        FieldSpec("core_diameter", "Core Diameter", "quantity", "120", ureg.nanometer),
        FieldSpec("shell_thickness", "Shell Thickness", "quantity", "40", ureg.nanometer),
        FieldSpec("core_material", "Core Material", "material", "1.4", help_text="Use refractive indices or named materials (for example fused_silica)."),
        FieldSpec("shell_material", "Shell Material", "material", "1.5", help_text="Use refractive indices or named materials (for example silver)."),
        FieldSpec("medium", "Medium", "medium", "1.0"),
    ),
    "ThreeLayerSphere": THREE_LAYER_FIELDS,
}


def projection_options(*, representation: str) -> list[dict[str, str]]:
    """Return the projections available for the selected representation."""
    if representation == "s1s2":
        return [{"label": "2D plot", "value": "2d"}, {"label": "Polar 1D", "value": "polar_1d"}]
    if representation in {"mueller", "mueller_stokes"}:
        return [{"label": "2D plot", "value": "2d"}]
    options = [{"label": "2D heatmap", "value": "2d"}]
    if representation in {"stokes", "stokes_q", "stokes_u", "stokes_v", "spf", "farfields"}:
        options.extend([{"label": "3D sphere", "value": "3d"}, {"label": "3D radial surface", "value": "3d_radial"}])
    return options
