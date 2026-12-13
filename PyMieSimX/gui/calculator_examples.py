"""Standalone PyMieSim examples for the guided simulations."""

from PyMieSimX.gui.calculators import DETECTOR, MIE, PHASE, POPULATION, RAYLEIGH, SHELL


def python_example(*, path: str, values: dict, settings: dict, axis: str | None) -> str:
    """Generate an executable example for the completed simulation.

    Parameters
    ----------
    path : str
        Guided simulation route.
    values : dict
        Validated scalar inputs in nm, degrees and mW.
    settings : dict
        Corresponding solver settings, including grid endpoints and sampling.
    axis : str or None
        Scanned parameter, if the simulation uses a linear grid.

    Returns
    -------
    str
        Standalone Python source using PyMieSim, NumPy and Matplotlib.
    """
    imports = """import matplotlib.pyplot as plt
import numpy as np
"""
    if path == PHASE:
        return imports + f"""from PyMieSim import PlaneWave, PolarizationState, Simulation, Sphere, ureg

source = PlaneWave(
    wavelength={values['wavelength']} * ureg.nm,
    polarization=PolarizationState(angle={values['polarization']} * ureg.degree),
    amplitude=1 * ureg.volt / ureg.meter,
)
particle = Sphere(
    diameter={values['diameter']} * ureg.nm, material={values['index']}, medium={values['medium']},
)
simulation = Simulation(source=source, scatterer=particle)
intensity = np.asarray(simulation.spf(sampling={settings['sampling']}).SPF)
azimuth, elevation = np.meshgrid(
    np.linspace(-np.pi, np.pi, intensity.shape[1]),
    np.linspace(-np.pi / 2, np.pi / 2, intensity.shape[0]),
)
radius = intensity / intensity.max()
x = radius * np.cos(elevation) * np.cos(azimuth)
y = radius * np.cos(elevation) * np.sin(azimuth)
z = radius * np.sin(elevation)
figure = plt.figure()
axes = figure.add_subplot(projection="3d")
axes.plot_surface(x, y, z, facecolors=plt.cm.viridis(radius),
                  rstride=1, cstride=1, shade=False)
axes.set(xlim=(-1, 1), ylim=(-1, 1), zlim=(-1, 1))
axes.set_box_aspect((1, 1, 1))
axes.set_axis_off()
figure.colorbar(plt.cm.ScalarMappable(norm=plt.Normalize(0, intensity.max()),
                                    cmap="viridis"), ax=axes, label="SPF")
plt.show()
"""

    source_class = "GaussianPlaneWaveSet" if path == DETECTOR else "PlaneWaveSet"
    particle_class = "CoreShellSet" if path == SHELL else "SphereSet"
    imports += f"from PyMieSim import Experiment, {source_class}, PolarizationSet, {particle_class}, ureg\n"
    if path == DETECTOR:
        imports += "from PyMieSim import PhotodiodeSet\n"
    if path == POPULATION:
        imports += "from PyMieSim import ParticleSizeDistribution\n"

    # Use the same inclusive scan grid as the dashboard, expressed as plain NumPy.
    grid = ""
    if axis is not None:
        section = {"wavelength": "source", "numerical_aperture": "detector"}.get(axis, "scatterer")
        start, stop, count = settings[f"{section}_values"][axis].split(":")
        grid = f"{axis} = np.linspace({float(start)}, {float(stop)}, {int(count)})\n"
    wavelength = "wavelength" if axis == "wavelength" else values["wavelength"]
    illumination = "    amplitude=1 * ureg.volt / ureg.meter,"
    if path == DETECTOR:
        illumination = f"""    optical_power={values['power']} * ureg.mW,
    numerical_aperture={float(settings['source_values']['numerical_aperture'])},"""
    code = imports + f"""
{grid}source = {source_class}(
    wavelength={wavelength} * ureg.nm,
    polarization=PolarizationSet(angles=0 * ureg.degree),
{illumination}
)
medium = {values['medium']}
"""
    if path == SHELL:
        code += f"""core_index = {values['core_index']}
shell_index = {values['shell_index']}
particle = CoreShellSet(
    core_diameter={values['core']} * ureg.nm,
    shell_thickness=shell_thickness * ureg.nm,
    core_material=core_index,
    shell_material=shell_index,
    medium=medium,
)
"""
    else:
        if path == POPULATION:
            code += f"""distribution = ParticleSizeDistribution.lognormal(
    {values['median']} * ureg.nm, {values['width']}, sampling={settings['sampling']},
)
diameter = distribution.diameters.m_as("nm")
"""
        diameter = "diameter" if axis == "diameter" or path == POPULATION else values["diameter"]
        material = complex(values["index"], values["loss"]) if path == MIE else values["index"]
        code += f"""material = {material}
particle = SphereSet(diameter={diameter} * ureg.nm, material=material, medium=medium)
"""
    if path == DETECTOR:
        code += f"""detector = PhotodiodeSet(
    numerical_aperture=numerical_aperture,
    phi_offset={values['angle']} * ureg.degree,
    gamma_offset=0 * ureg.degree,
    sampling={int(settings['detector_values']['sampling'])},
    medium=medium,
)
experiment = Experiment(source_set=source, scatterer_set=particle, detector_set=detector)
"""
    else:
        code += "experiment = Experiment(source_set=source, scatterer_set=particle)\n"

    if path == POPULATION:
        return code + f"""
weights = np.asarray(distribution.number_fractions)
average = experiment.average_size_distribution(distribution, "Csca")
mean_area = average.as_numpy().item() if material != medium else 0.0  # m²
density = {values['density']} * 1e6  # particles per m³
print("Mean diameter (nm)", weights @ diameter)
print("Mean Csca (nm²)", mean_area * 1e18)
print("Scattering coefficient (1/mm)", density * mean_area / 1000)
plt.bar(diameter, weights, width=0.8 * np.gradient(diameter))
plt.xscale("log")
plt.xlabel("Diameter (nm)")
plt.ylabel("Number fraction")
plt.show()
"""
    if path == MIE:
        return code + """
efficiencies = experiment.run("Qsca", "Qabs", "Qext").as_numpy().ravel()
if material == medium:
    efficiencies = np.zeros(3)
print("Qsca, Qabs, Qext", efficiencies)
plt.bar(["Scattering", "Absorption", "Extinction"], efficiencies)
plt.ylabel("Efficiency")
plt.show()
"""

    if path == SHELL:
        code += """
cross_section = experiment.run("Csca").quantity.m_as("nm**2").ravel()
if core_index == shell_index == medium:
    cross_section = np.zeros_like(cross_section)
plt.plot(shell_thickness, cross_section)
plt.xlabel("Radial thickness (nm)")
plt.ylabel("Cross section (nm²)")
"""
    elif path == DETECTOR:
        code += """
power = experiment.run("coupling").quantity.m_as("uW").ravel()
if material == medium:
    power = np.zeros_like(power)
plt.plot(numerical_aperture, power)
plt.xlabel("Detector NA")
plt.ylabel("Collected power (µW)")
"""
    else:
        label = "Vacuum wavelength" if axis == "wavelength" else "Diameter"
        code += f"""
efficiency = experiment.run("Qsca").as_numpy().ravel()
if material == medium:
    efficiency = np.zeros_like(efficiency)
plt.plot({axis}, efficiency, label="Mie")
plt.xlabel("{label} (nm)")
plt.ylabel("Scattering efficiency")
"""
        if path == RAYLEIGH:
            code += f"""
relative_index = material / medium
size = np.pi * medium * diameter / {wavelength}
rayleigh = (8 / 3) * size**4 * ((relative_index**2 - 1) / (relative_index**2 + 2))**2
error = np.divide(100 * abs(rayleigh - efficiency), efficiency,
                  out=np.full_like(efficiency, np.nan), where=efficiency > 0)
crossings = diameter[error > 5]
print("First error above 5% (nm)", crossings[0] if crossings.size else "None sampled")
print("Final size parameter", size[-1])
print("Final error (%)", error[-1])
plt.plot(diameter, rayleigh, "--", label="Rayleigh")
plt.yscale("log")
plt.legend()
"""
    return code + "plt.show()\n"
