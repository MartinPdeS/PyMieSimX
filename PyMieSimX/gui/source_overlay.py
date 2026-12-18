"""Display-only source schematics for single-particle Plotly scenes."""

import numpy as np
import plotly.graph_objects as go

SOURCE_META = "source-schematic"


def add_source_overlay(*, figure: go.Figure, source_type: str, polarization: float) -> None:
    """Draw the incident beam and its directions below the unit scattering surface.

    Parameters
    ----------
    figure : go.Figure
        Scene to modify in place. All geometry is in dimensionless display units.
    source_type : str
        PlaneWave or Gaussian. The Gaussian envelope illustrates the beam whose
        peak irradiance is used by GaussianPlaneWave, not a computed field map.
    polarization : float
        Linear polarization angle in radians from +x towards +y.
    """
    figure.add_traces(source_traces(source_type=source_type, polarization=polarization))
    figure.update_scenes(
        xaxis_range=[-1.15, 1.15],
        yaxis_range=[-1.15, 1.15],
        zaxis_range=[-2.4, 1.15],
        aspectmode="data",
        camera=dict(eye=dict(x=-1.85, y=0.95, z=0.9), up=dict(x=0, y=1, z=0)),
    )


def source_traces(*, source_type: str, polarization: float) -> list[dict]:
    """Return display-only source geometry for a polarization angle in radians."""
    traces = []
    # Match the normalized geometry in PyMieSim.single.source_plot.
    origin, length = -2.25, 1.1
    color = "#208da1"
    common = dict(meta=SOURCE_META, showlegend=False)
    lines = []
    if source_type == "Gaussian":
        label = "Gaussian beam · peak irradiance model"
        axial = np.linspace(0, 1, 41)
        angle = np.linspace(0, 2 * np.pi, 33)
        radius = length * 0.14 * np.hypot(1, (axial - 0.7) / 0.23)
        x = radius[:, None] * np.cos(angle)
        y = radius[:, None] * np.sin(angle)
        z = np.broadcast_to(origin + length * axial[:, None], x.shape)
        traces.append(
            dict(
                type="surface",
                x=x,
                y=y,
                z=z,
                name=label,
                opacity=0.16,
                showscale=False,
                colorscale=[[0, color], [1, color]],
                hoverinfo="skip",
                **common,
            )
        )
        mesh = np.stack((x, y, z), axis=-1)
        lines.extend(mesh[[0, 14, 28, 40]])
        lines.extend(mesh[:, index] for index in range(0, 32, 4))
    else:
        label = "Plane wave"
        grid = length * np.linspace(-0.4, 0.4, 5)
        for fraction in (0.12, 0.5, 0.88):
            z = origin + fraction * length
            for offset in grid:
                lines.append([[grid[0], offset, z], [grid[-1], offset, z]])
                lines.append([[offset, grid[0], z], [offset, grid[-1], z]])

    # Separate the grid segments in one trace to keep rotation responsive.
    points = np.concatenate([np.vstack((line, [np.nan] * 3)) for line in lines])
    traces.append(
        dict(
            type="scatter3d",
            x=points[:, 0],
            y=points[:, 1],
            z=points[:, 2],
            mode="lines",
            name=label,
            line=dict(color=color, width=2),
            hovertemplate=label + " (schematic)<extra></extra>",
            **common,
        )
    )
    for name, tint, direction, size in (
        ("Propagation +z", "#e75439", (0, 0, 1), length),
        ("Polarization", "#427aff", (np.cos(polarization), np.sin(polarization), 0), 0.55),
    ):
        start = np.array([0, 0, origin])
        tip = start + size * np.asarray(direction)
        traces.append(
            dict(
                type="scatter3d",
                x=[0, tip[0]],
                y=[0, tip[1]],
                z=[origin, tip[2]],
                mode="lines",
                line=dict(width=5, color=tint),
                name=name,
                hovertemplate=name + "<extra></extra>",
                **common,
            )
        )
        traces.append(
            dict(
                type="cone",
                x=[tip[0]],
                y=[tip[1]],
                z=[tip[2]],
                u=[direction[0]],
                v=[direction[1]],
                w=[direction[2]],
                anchor="tip",
                sizemode="absolute",
                sizeref=0.15,
                colorscale=[[0, tint], [1, tint]],
                name=name,
                showscale=False,
                hoverinfo="skip",
                **common,
            )
        )

    return traces
