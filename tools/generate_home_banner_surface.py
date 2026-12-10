"""Generate the normalized angular scattering samples for the home banner."""

import json
from pathlib import Path
import numpy as np
from PyMieSimX.gui.computation import build_single_figure


def main() -> None:
    """Save a sampled Mie phase function for a representative dielectric sphere."""
    figure, _ = build_single_figure(
        source_type="Gaussian",
        source_values={"wavelength": "632.8"},
        scatterer_type="Sphere",
        scatterer_values={"diameter": "900", "material": "1.4", "medium": "1.0"},
        representation="spf",
        projection="3d_radial",
        sampling=45,
    )
    intensity = np.abs(np.asarray(figure.data[0].surfacecolor))
    relative_intensity = intensity / intensity.max()
    # Compress the radial intensity scale so weaker lobes are visible in the banner.
    radius = np.round(relative_intensity**0.36, 4)
    output = Path(__file__).resolve().parents[1] / "PyMieSimX/gui/assets/home-angular-mesh.json"
    output.write_text(json.dumps(radius.tolist(), separators=(",", ":")) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
