"""Controlled experiments and observations for the seven guided simulations."""

from dataclasses import dataclass
from math import asin, degrees, pi
import numpy as np
import plotly.graph_objects as go
from PyMieSimX.gui.calculator_service import Calculation, calculate
from PyMieSimX.gui.calculators import DETECTOR, EFFICIENCY, MIE, PHASE, POPULATION, RAYLEIGH, SHELL, parse_inputs


@dataclass(frozen=True, kw_only=True)
class Lesson:
    """A question, presets, physical interpretation and a prediction to test."""

    question: str
    mechanism: str
    equation: str
    trials: tuple[tuple[str, dict], ...]
    prediction: str
    answer: str


LESSONS = {
    MIE: Lesson(
        mechanism="The imaginary part k of the index describes attenuation inside the particle. The field inside also depends on k, so a change in k can affect both loss and the light reradiated by the sphere.",
        equation=r"Q_{\rm ext}=Q_{\rm sca}+Q_{\rm abs},\quad \omega_0=\frac{Q_{\rm sca}}{Q_{\rm ext}}",
        question="Where does the light removed from the beam go?",
        trials=(("Lossless glass", {"loss": 0}), ("Absorbing sphere", {"loss": 0.15}), ("Index matched", {"index": 1, "medium": 1, "loss": 0})),
        prediction="If absorption increases, must extinction increase by the same amount?",
        answer="Changing k changes the scattered field too. Add the scattering and absorption bars in each run separately. Their sum gives extinction even when the scattering bar shrinks.",
    ),
    RAYLEIGH: Lesson(
        mechanism="When the phase of the incident field varies little across a small sphere, the induced response resembles a single electric dipole. As the sphere grows, the phase varies across it and additional multipoles contribute. Shortening the vacuum wavelength has the same effect on x as increasing the diameter.",
        equation=r"Q_{\rm R}=\frac{8}{3}x^4\left|\frac{m^2-1}{m^2+2}\right|^2",
        question="How small must a sphere be for the dipole approximation to work?",
        trials=(("Small particles", {"start": 10, "stop": 80}), ("Blue light", {"wavelength": 450}), ("Near infrared", {"wavelength": 900})),
        prediction="What happens if you double both the wavelength and every diameter?",
        answer="The size parameter and relative index stay fixed for these nondispersive materials. The efficiencies and relative errors repeat at twice the diameter. Cross sections grow by a factor of four.",
    ),
    SHELL: Lesson(
        mechanism="The fields scattered at the inner and outer boundaries combine with a relative phase that depends on the optical path through the coating. That is why adding more material can increase or decrease the signal. The radial thickness t contributes twice to the diameter.",
        equation=r"d_{\rm out}=d_{\rm core}+2t,\quad Q_{\rm sca}=\frac{4C_{\rm sca}}{\pi d_{\rm out}^2}",
        question="Can a particle grow without scattering more light?",
        trials=(("Invisible shell", {"shell_index": 1}), ("Solid sphere", {"shell_index": 1.59}), ("Low-index coating", {"medium": 1.33, "shell_index": 1.38})),
        prediction="Which index should the shell match to make its outer boundary disappear?",
        answer="Match the surrounding medium. With no optical discontinuity at the outside, only the core scatters. Matching the core instead removes the inner boundary and produces a larger homogeneous sphere.",
    ),
    PHASE: Lesson(
        mechanism="In the small-particle limit, a dipole oscillating along the electric field radiates most strongly perpendicular to its axis. Try the dipole preset and find the dark directions. In a larger sphere several multipoles interfere and redistribute the intensity.",
        equation=r"I\propto |E_\theta|^2+|E_\phi|^2",
        question="Which viewing directions are sensitive to polarization?",
        trials=(("Dipole limit", {"diameter": 35}), ("Oblique polarization", {"polarization": 45}), ("Large sphere", {"diameter": 1500})),
        prediction="Does rotating linear polarization by 180° change this pattern?",
        answer="Reversing the field changes its sign. Squaring its magnitude removes that sign. A 90° turn instead exchanges the two transverse polarization directions and moves the dim regions around the sphere.",
    ),
    EFFICIENCY: Lesson(
        mechanism="The induced fields interfere with the incident wave. Their relative phases depend on size and refractive index. The resulting effective area describes how much power is scattered per unit incident irradiance, so it can exceed the geometric shadow.",
        equation=r"Q_{\rm sca}=\frac{C_{\rm sca}}{\pi d^2/4}",
        question="How can the scattering cross section exceed the particle’s shadow?",
        trials=(("First rise", {"diameter": 300}), ("Find resonances", {"diameter": 2000, "index": 1.8}), ("Scan color", {"axis": "wavelength", "diameter": 950, "wavelength": 950})),
        prediction="Does the highest point in a scan always identify a resonance?",
        answer="A maximum at the edge can be part of a rising curve. Look for a rise followed by a fall inside the interval. Extend the range or refine the scan in Parameter Scan to resolve narrow features.",
    ),
    POPULATION: Lesson(
        mechanism="In the Rayleigh limit the cross section scales as diameter to the sixth power. A sphere twice as large can therefore scatter 64 times as much light. Once the larger particles leave that limit, their individual Mie cross sections determine the average.",
        equation=r"\mu_s=N\langle C_{\rm sca}\rangle=N\sum_i w_i C_{\rm sca}(d_i)",
        question="How does size variation change scattering at fixed particle count?",
        trials=(("Nearly uniform", {"width": 1.01}), ("Broad distribution", {"width": 1.25}), ("Tenfold density", {"density": 1e7})),
        prediction="If only the particle concentration doubles, what moves on the plot?",
        answer="Neither the normalized number weights nor the mean cross section changes. The scattering coefficient doubles because it counts scattering area per unit volume. This assumes independent scattering.",
    ),
    DETECTOR: Lesson(
        mechanism="The photodiode sums power over a cone. Its position determines which part of the scattering pattern lies inside that cone. If the sphere sends most of the light forward, a small forward detector can collect more than a wider detector at the side.",
        equation=r"P_{\rm det}=\int_{\rm cone}\frac{{\rm d}P_{\rm sca}}{{\rm d}\Omega}\,{\rm d}\Omega",
        question="How does detector position change the collected power?",
        trials=(("Forward", {"angle": 0}), ("Side scatter", {"angle": 90}), ("Backscatter", {"angle": 180})),
        prediction="If you double the source power, does the cone need to widen?",
        answer="For this linear model every collected power doubles at the same aperture. The angular pattern and cone half-angle stay fixed. A wider aperture changes the set of collected directions instead.",
    ),
}


@dataclass(kw_only=True)
class ExperimentGuide:
    """Completed run, optional control and observations in the displayed units."""

    run: Calculation
    control: Calculation | None
    primary_label: str
    control_label: str
    finding: str
    explanation: str
    cue: str
    follow_up: str
    note: str
    detail: go.Figure


def _control(*, path: str, values: dict) -> tuple[str, str, dict]:
    """Change one input while preserving scan coordinates and all other settings."""
    if path == MIE:
        loss = values["loss"]
        other = 0 if loss else 0.1
        return f"k = {loss:g}", f"k = {other:g}", {"loss": other}
    if path == SHELL:
        shell = values["shell_index"]
        other = values["medium"] if shell != values["medium"] else values["core_index"]
        if shell == other:
            other = 1.5 if shell != 1.5 else 1.0
        return f"Shell n = {shell:g}", f"Shell n = {other:g}", {"shell_index": other}
    if path == DETECTOR:
        angle = values["angle"]
        other = 0 if angle else 90
        return f"{angle:g}° offset", f"{other}° offset", {"angle": other}
    if path == PHASE:
        angle = values["polarization"]
        other = (angle + 90) % 180
        return f"{angle:g}° polarization", f"{other:g}° polarization", {"polarization": other}
    if path == POPULATION:
        width = values["width"]
        other = 1.05 if width > 1.1 else 1.2
        return f"GSD {width:g}", f"GSD {other:g}", {"width": other}
    if path == EFFICIENCY:
        index = values["index"]
        other = 1.5 if index != 1.5 else 1.8
        return f"Particle n = {index:g}", f"Particle n = {other:g}", {"index": other}
    return "Mie theory", "Rayleigh", {}


def _observe(*, path: str, values: dict, run: Calculation, control: Calculation | None) -> tuple[str, str, str]:
    """Interpret the sampled observables without extrapolating outside the scan."""
    trace = run.figure.data[0]
    x, y = np.asarray(trace.x), np.asarray(trace.y)
    if path == RAYLEIGH:
        approximation = np.asarray(run.figure.data[1].y)
        errors = np.divide(100 * abs(approximation - y), y, out=np.full_like(y, np.nan), where=y > 0)
        outside = np.flatnonzero(errors > 5)
        if outside.size:
            first = outside[0]
            finding = f"First sampled error above 5% at {x[first]:.4g} nm"
            run.figure.add_vline(x=x[first], line_dash="dot", line_color="#b45a16")
            detail = f"At that diameter, Mie gives Qsca = {y[first]:.4g} and Rayleigh gives {approximation[first]:.4g}."
        else:
            finding = "No sampled error above 5%"
            detail = f"The scan ends at {x[-1]:g} nm. A wider scan may reveal a crossing."
        if y[-1] > 0:
            detail += f" At {x[-1]:g} nm, Rayleigh predicts {approximation[-1] / y[-1]:.3g} times the Mie efficiency."
        run.figure.data[1].update(fill="tonexty", fillcolor="rgba(220,118,32,0.16)", customdata=errors, hovertemplate="%{x:.4g} nm<br>Rayleigh %{y:.4g}<br>Error %{customdata:.3g}%<extra></extra>")
        return finding, detail, "The shaded gap shows the disagreement on a log scale. Hover over the dashed curve for relative error. The dipole model keeps growing as diameter to the fourth power."
    other = control.figure.data[0]
    if path == MIE:
        scattering, absorption, extinction = y
        if extinction <= 0:
            return "The particle is optically invisible", "With zero contrast and no absorption, extinction vanishes. A scattering fraction would divide by zero.", "Compare the three bars with the absorbing control."
        area = extinction * pi * (values["diameter"] / 2) ** 2
        return (
            f"{100 * scattering / extinction:.3g}% of extinction is scattering",
            f"Absorption accounts for {100 * max(0, absorption) / extinction:.3g}%. The extinction cross section is {area:.4g} nm². Changing only k takes Qext from {extinction:.4g} to {other.y[2]:.4g}.",
            "Compare the bars of one color at a time. Scattering plus absorption must equal extinction.",
        )
    if path == PHASE:
        intensity, rotated = np.asarray(trace.surfacecolor), np.asarray(other.surfacecolor)
        peak = max(intensity.max(), rotated.max())
        difference = abs(intensity - rotated)
        azimuth, elevation = trace.customdata[np.unravel_index(difference.argmax(), difference.shape)]
        return (
            f"Largest sampled change at {azimuth:.1f}° azimuth, {elevation:.1f}° elevation",
            f"Turning the polarization by 90° changes the intensity there by {100 * difference.max() / peak:.3g}% of the peak across both surfaces." if peak else "Both surfaces have zero intensity.",
            "Drag to rotate each surface. Longer lobes indicate stronger scattering. Colors share a scale. Open Explore for the angular difference.",
        )
    if path == POPULATION:
        mean = float(x @ y)
        spread = np.sqrt(((x - mean) ** 2) @ y)
        return (
            f"Diameter spread σ = {spread:.4g} nm",
            f"At the same median and density, changing the geometric standard deviation (GSD) takes μs from {run.metrics['μs']} to {control.metrics['μs']}. Each size contributes its number fraction times its own cross section.",
            "Compare the tails on the log diameter axis. Each bar is a quadrature weight, so compare its position as well as its height.",
        )
    if path == SHELL:
        outer = values["core"] + 2 * x[-1]
        if values["shell_index"] == values["medium"]:
            finding = "The outer boundary is optically invisible"
        else:
            finding = f"At {outer:.4g} nm outer diameter, Csca = {y[-1]:.4g} nm²"
        return (
            finding,
            f"At the same final thickness the control gives {other.y[-1]:.4g} nm². Both particles have the same outer area. Only the shell index changes.",
            "A shell matched to the medium leaves the scattering cross section flat even as the outer diameter grows.",
        )
    if path == DETECTOR:
        angle = degrees(asin(x[-1] / values["medium"]))
        return (
            f"{y[-1]:.4g} µW collected at NA {x[-1]:.3g}",
            f"The cone half-angle is {angle:.2f}°. The control gives {other.y[-1]:.4g} µW at the same aperture and source power.",
            "Steeper segments mean the next ring of accepted directions adds more scattered power. The last point covers only the selected cone.",
        )
    highest = int(y.argmax())
    run.figure.add_hline(y=1, line_dash="dot", line_color="#75879e")
    if not np.ptp(y):
        return "The scattering efficiency is constant", f"All sampled points give Qsca = {y[0]:.4g}. No unique maximum exists.", "Compare the particle and medium indices. If they match, the sphere is optically invisible."
    return (
        f"Maximum sampled Qsca = {y[highest]:.4g} at {x[highest]:.4g} nm",
        f"At this {values['axis']} the control gives {other.y[highest]:.4g}. The dotted line marks equality between scattering cross section and projected area.",
        "The maximum is on a scan boundary. Extend the scan before calling it a resonance." if highest in (0, len(x) - 1) else "Look for shifts of the peaks as the particle index changes. Above one, the effective scattering area exceeds the geometric area.",
    )


def _explore(*, path: str, values: dict, run: Calculation, control: Calculation | None) -> tuple[str, str, go.Figure]:
    """Build a second view from the same samples, with no interpolation or new solver calls."""
    first = run.figure.data[0]
    second = control.figure.data[0] if control else run.figure.data[1]
    figure = go.Figure()
    if path == PHASE:
        question = "Where does rotating the polarization make the biggest difference?"
        delta = np.asarray(first.surfacecolor) - np.asarray(second.surfacecolor)
        peak = max(np.max(first.surfacecolor), np.max(second.surfacecolor))
        change = 100 * delta / peak if peak else np.zeros_like(delta)
        limit = np.max(abs(change)) or 1
        figure.add_heatmap(x=first.customdata[0, :, 0], y=first.customdata[:, 0, 1], z=change, zmin=-limit, zmax=limit, colorscale=[[0, "#cc5500"], [0.5, "#f5f7fb"], [1, "#165ab5"]], colorbar=dict(title="% peak", thickness=12), hovertemplate="%{x:.1f}° azimuth<br>%{y:.1f}° elevation<br>%{z:.3g}% of peak<extra></extra>")
        figure.update_xaxes(title="Azimuth (°)")
        figure.update_yaxes(title="Elevation (°)")
        note = "Blue directions brighten in your run and orange directions brighten in the rotated control. White means equal intensity. Differences are divided by the largest intensity on either surface."
    elif path == MIE:
        question = "How is each unit of extinguished power divided?"
        for index, name, color in [(0, "Scattered", "#1664cd"), (1, "Absorbed", "#ce6415")]:
            shares = [100 * max(0, trace.y[index]) / trace.y[2] if trace.y[2] > 0 else None for trace in (first, second)]
            figure.add_bar(y=[first.name, second.name], x=shares, orientation="h", name=name, marker_color=color, hovertemplate="%{x:.3g}%<extra>%{fullData.name}</extra>")
        figure.update_layout(barmode="stack")
        figure.update_xaxes(title="Share of extinction (%)", range=[0, 100])
        note = "Each nonzero extinction budget adds up to 100%. The blue fraction is the single-scattering albedo. A missing bar means no power was removed, so the split is undefined."
    elif path == RAYLEIGH:
        question = "Where does the relative error cross 5%?"
        figure.add_scatter(x=first.x, y=second.customdata, mode="lines", fill="tozeroy", name="Relative error")
        figure.add_hline(y=5, line_dash="dot", line_color="#ce6415")
        figure.update_xaxes(title="Diameter (nm)")
        figure.update_yaxes(title="Absolute relative error (%)", rangemode="tozero")
        note = "Divide the absolute difference by the Mie efficiency at each diameter. The dotted line marks a chosen tolerance. Error can fall back below it, so the first crossing is specific to this grid."
    else:
        for index, trace in enumerate((first, second)):
            x, y = np.asarray(trace.x), np.asarray(trace.y)
            if path == POPULATION:
                question = "What fraction of particles is smaller than a chosen diameter?"
                y = 100 * np.cumsum(y)
                xlabel, ylabel = "Diameter (nm)", "Cumulative number (%)"
                note = "Read the fraction at or below each diameter. A steep staircase means the particles cluster in a narrow range. Steps reflect the numerical quadrature nodes."
            elif path == SHELL:
                question = "Does the coating change scattering per unit area?"
                x = values["core"] + 2 * x
                y = y / (pi * (x / 2) ** 2)
                xlabel, ylabel = "Outer diameter (nm)", "Scattering efficiency"
                note = "Divide the cross section by the projected area of the coated sphere. Even a perfectly matched shell lowers this efficiency as its outer diameter grows."
            elif path == DETECTOR:
                question = "How wide a cone collects half of the power in this scan?"
                x = np.degrees(np.arcsin(x / values["medium"]))
                y = 100 * y / y[-1] if y[-1] > 0 else np.full_like(y, np.nan)
                xlabel, ylabel = "Cone half-angle (°)", "Power relative to endpoint (%)"
                note = "Each curve uses its own power at the largest sampled NA as 100%. This is a fraction of that detector reading, not of all scattered light. Zero-power curves have no defined fraction."
            else:
                question = "Where is the effective scattering area largest?"
                diameter = x if values["axis"] == "diameter" else values["diameter"]
                y = y * pi * (diameter / 2) ** 2
                xlabel, ylabel = run.figure.layout.xaxis.title.text, "Cross section (nm²)"
                note = "Multiply efficiency by projected area. In a diameter scan the area grows as diameter squared, so a peak in efficiency and the largest cross section can occur at different sizes."
            figure.add_scatter(x=x, y=y, name=trace.name, mode="lines", line=dict(dash="dash" if index else "solid", shape="hv" if path == POPULATION else "linear"))
        figure.update_xaxes(title=xlabel)
        figure.update_yaxes(title=ylabel, rangemode="tozero")
        if path in (DETECTOR, POPULATION):
            figure.add_hline(y=50, line_dash="dot", line_color="#75879e")
        if path == POPULATION:
            figure.update_xaxes(type="log")
    figure.update_layout(margin=dict(l=45, r=20, t=15, b=50), colorway=["#1664cd", "#ce6415"], legend=dict(orientation="h", y=1.02, yanchor="bottom"))
    return question, note, figure


def guided_run(*, path: str, values: dict) -> ExperimentGuide:
    """Compute a guided run and its single-variable control in the same display units."""
    values = parse_inputs(path=path, values=values)
    primary, reference, changes = _control(path=path, values=values)
    run = calculate(path=path, values=values)
    control = calculate(path=path, values={**values, **changes}) if changes else None
    finding, explanation, cue = _observe(path=path, values=values, run=run, control=control)
    if control:
        first, second = run.figure.data[0], control.figure.data[0]
        if path == PHASE:
            maximum = max(np.max(first.surfacecolor), np.max(second.surfacecolor))
            for trace in (first, second):
                trace.update(cmin=0, cmax=maximum)
        else:
            first.update(name=primary)
            second.update(name=reference)
            if path in (POPULATION, MIE):
                first.update(marker_color="#1664cd")
                second.update(marker_color="#ce6415")
                run.figure.update_layout(barmode="group" if path == MIE else "overlay")
                if path == POPULATION:
                    # Frame the populated nodes while retaining the complete tails for zoom and export.
                    nodes = np.concatenate([np.asarray(trace.x)[np.asarray(trace.y) > 0.0001] for trace in (first, second)])
                    run.figure.update_xaxes(range=np.log10([nodes.min() / 1.05, nodes.max() * 1.05]), dtick="D1")
                    for trace in (first, second):
                        trace.update(width=0.8 * np.gradient(trace.x), opacity=0.72)
            else:
                second.update(line=dict(color="#ce6415", dash="dash", width=2.5))
            run.figure.add_trace(second)
            run.figure.update_layout(hovermode="closest" if path == POPULATION else "x unified")
    follow_up, note, detail = _explore(path=path, values=values, run=run, control=control)
    return ExperimentGuide(follow_up=follow_up, note=note, detail=detail, run=run, control=control, primary_label=primary, control_label=reference, finding=finding, explanation=explanation, cue=cue)
