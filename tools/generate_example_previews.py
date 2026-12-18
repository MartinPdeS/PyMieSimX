"""Render compact previews from the same Studio setups as the example links.

Run with python -m tools.generate_example_previews after editing the gallery.
"""

from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
from PyMieSim.units import ureg
from PyMieSimX import build_single_figure, compute_population_optics, run_experiment
from PyMieSimX.gui.examples import EXAMPLES
from PyMieSimX.gui.python_export import simulation_arguments
from PyMieSimX.gui.sharing import WORKSPACES

ASSETS = Path(__file__).resolve().parents[1] / "PyMieSimX/gui/assets"
COLORS = ("#52dcff", "#ffba62", "#bf9cff", "#6bf6c1")


def main() -> None:
    """Save a 2× raster of each plot without running solvers during page loads."""
    plt.rcParams.update({
        "figure.facecolor": "#10263e", "axes.facecolor": "#10263e", "axes.edgecolor": "#4c6a89",
        "text.color": "#e6f4ff", "xtick.color": "#bfd4eb", "ytick.color": "#bfd4eb",
        "axes.labelcolor": "#d2e8ff", "font.size": 8, "grid.color": "#294562", "axes.grid": True,
        "axes.prop_cycle": plt.cycler(color=COLORS), "legend.frameon": False,
    })
    for example in EXAMPLES:
        setup = example["setup"]
        path = setup["page"]
        inputs, options = simulation_arguments(
            path=path, controls=setup["controls"], theme="dark",
            settings={WORKSPACES[path]: setup["plot_settings"]},
        )
        figure = plt.figure(figsize=(4.2, 1.65), dpi=180, layout="constrained")
        if path == "/single":
            plot, _ = build_single_figure(**inputs)
            trace = plot.data[0]
            if trace.type == "scatterpolar":
                axes = figure.add_subplot(projection="polar")
                axes.set_theta_zero_location("N")
                for line in plot.data:
                    axes.plot(np.deg2rad(line.theta), line.r, label=line.name)
                axes.set_thetagrids([0, 90, 180, 270], ["0°", "90°", "180°", "−90°"])
                axes.set_yticklabels([])
                axes.legend(loc="center left", bbox_to_anchor=(1.34, .5))
            else:
                axes = figure.add_subplot()
                axes.grid(False)
                field = trace.type == "heatmap"
                values = np.asarray(trace.z if field else trace.surfacecolor)
                extent = (min(trace.x), max(trace.x), min(trace.y), max(trace.y)) if field else (-180, 180, -90, 90)
                image = axes.imshow(values, origin="lower", extent=extent, cmap="inferno" if field else "viridis")
                axes.set_xlabel("u (nm)" if field else "Azimuth (°)")
                axes.set_ylabel("v (nm)" if field else "Polar angle (°)")
                for shape in plot.layout.shapes or ():
                    if shape.type == "circle":
                        axes.add_patch(plt.Circle((0, 0), shape.x1, fill=False, color="white", lw=.8))
                figure.colorbar(image, ax=axes, label="|E| (V/m)" if field else "Phase function")
        else:
            axes = figure.add_subplot()
            axes.spines[["right", "top"]].set_visible(False)
            if path == "/experiment":
                result = run_experiment(**inputs)
                axis = options["x_axis"]
                unit = ureg.Unit(result["units"][axis])
                variants = [key for key in result["parameter_columns"] if key != axis]
                # Separate variants before plotting so traces never connect across sweeps.
                groups = {}
                for row in result["rows"]:
                    key = tuple(row[name] for name in variants)
                    groups.setdefault(key, []).append(row)
                measures = result["measures"][-1:] if variants else result["measures"]
                for key, rows in groups.items():
                    x = (np.array([row[axis] for row in rows]) * unit).to("nm").magnitude
                    for measure in measures:
                        label = measure
                        for name, value in zip(variants, key, strict=True):
                            if name == "shell_thickness":
                                thickness = (value * ureg.Unit(result["units"][name])).to("nm").magnitude
                                label += f" · {thickness:g} nm"
                            else:
                                label += f" · n = {value}"
                        axes.plot(x, [row[measure] for row in rows], label=label, linewidth=1.5)
                axes.set_ylabel("Efficiency")
                axes.set_xlabel(axis.capitalize() + " (nm)")
            else:
                distribution = compute_population_optics(**inputs)["distribution"]
                x = distribution["diameters_nm"]
                for key, label in (("number_fractions", "Number"), ("scattering_nm2", "Scattering")):
                    values = np.array(distribution[key])
                    axes.plot(x, values / values.max(), label=label)
                # Ignore extremely sparse tails only when framing the thumbnail.
                if inputs["distribution"] == "lognormal":
                    weights = np.array(distribution["number_fractions"])
                    high = np.searchsorted(np.cumsum(weights), .9999)
                    axes.set_xlim(0, x[high])
                axes.set_xlabel("Diameter (nm)")
                axes.set_ylabel("Relative to peak")
            axes.set_ylim(bottom=0)
            axes.margins(x=0.01)
            axes.legend(loc="lower center", bbox_to_anchor=(.5, 1), ncol=3, fontsize=7, borderaxespad=0)
        figure.savefig(ASSETS / f"example-{example['id']}.webp")
        plt.close(figure)


if __name__ == "__main__":
    main()
