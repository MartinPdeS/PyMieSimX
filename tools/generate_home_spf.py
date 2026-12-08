"""Generate the animated SPF preview used on the home page."""

from pathlib import Path

import numpy as np
import matplotlib
from matplotlib import cm
from matplotlib.colors import Normalize
from PIL import Image, ImageDraw

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from PyMieSimX.gui.computation import build_single_figure


OUTPUT_PATH = Path(__file__).parents[1] / "PyMieSimX" / "gui" / "assets" / "home-spf-radial.webp"
CAMERA_ELEVATION = 18
FRAME_COUNT = 49


def main() -> None:
    figure, _summary = build_single_figure(
        source_type="Gaussian",
        source_values={},
        scatterer_type="Sphere",
        scatterer_values={"diameter": "100"},
        representation="spf",
        projection="3d_radial",
        sampling=120,
    )
    trace = figure.data[0]
    intensity = trace.surfacecolor

    # Keep the small-particle preview gentle and readable: a linear radial
    # scale preserves the dipole-like shape without exaggerating numerical
    # noise or collapsing the surface into a featureless sphere.
    values = np.asarray(intensity, dtype=float)
    azimuth = np.deg2rad(np.linspace(-180.0, 180.0, values.shape[1]))
    polar = np.deg2rad(np.linspace(-90.0, 90.0, values.shape[0]))
    azimuth_grid, polar_grid = np.meshgrid(azimuth, polar)
    sphere_x = np.cos(polar_grid) * np.cos(azimuth_grid)
    sphere_y = np.cos(polar_grid) * np.sin(azimuth_grid)
    sphere_z = np.sin(polar_grid)

    lower, upper = float(values.min()), float(values.max())
    normalized = (values - lower) / (upper - lower) if upper > lower else np.ones_like(values)
    radius = 0.24 + 0.76 * normalized

    x_values = sphere_x * radius
    y_values = sphere_y * radius
    z_values = sphere_z * radius
    surface_colors = cm.viridis(Normalize(vmin=lower, vmax=upper)(values))

    output = plt.figure(figsize=(5.5, 5.5), dpi=110, facecolor="none")
    axes = output.add_subplot(111, projection="3d")
    axes.set_facecolor("none")
    axes.plot_surface(
        x_values,
        y_values,
        z_values,
        facecolors=surface_colors,
        rcount=60,
        ccount=60,
        edgecolor="#000000",
        linewidth=0.22,
        antialiased=True,
        shade=False,
    )
    axes.set_proj_type("ortho")
    extent = max(
        float(abs(x_values).max()),
        float(abs(y_values).max()),
        float(abs(z_values).max()),
    )
    axes.set_xlim(-extent, extent)
    axes.set_ylim(-extent, extent)
    axes.set_zlim(-extent, extent)
    axes.set_box_aspect((1, 1, 1))
    axes.set_axis_off()
    output.subplots_adjust(left=0, right=1, bottom=0, top=1)

    frames = []
    for frame in range(FRAME_COUNT):
        progress = np.sin(np.pi * frame / (FRAME_COUNT - 1)) ** 2
        azimuth = 30 + 52.5 * progress
        elevation = CAMERA_ELEVATION + 12 * np.sin(np.deg2rad(azimuth))
        axes.view_init(elev=elevation, azim=azimuth)
        output.canvas.draw()
        surface = Image.fromarray(np.asarray(output.canvas.buffer_rgba()).copy())
        surface = surface.crop((125, 90, 497, 462))
        side = round(322 * (1 + 0.045 * progress))
        surface = surface.resize((side, side), Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA", (440, 380))
        orbit = np.linspace(0, 2 * np.pi, 240)
        draw = ImageDraw.Draw(canvas)
        draw.line(list(zip(220 + 185 * np.cos(orbit), 223 + 29 * np.sin(orbit) - 22 * np.cos(orbit))),
                  fill="#bfced8", width=2)
        canvas.alpha_composite(surface, ((440 - side) // 2, (380 - side) // 2))
        frames.append(canvas)

    frames[0].save(OUTPUT_PATH.with_name("home-spf-rest.webp"), lossless=True)
    frames[0].save(OUTPUT_PATH, save_all=True, append_images=frames[1:], duration=40,
                   loop=1, quality=90, method=5)
    plt.close(output)


if __name__ == "__main__":
    main()
