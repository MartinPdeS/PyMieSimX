"""Every curated example links to a valid setup with real solver results."""

import json
from urllib.parse import urlsplit

import numpy as np
import plotly.graph_objects as go
import pytest

from PyMieSimX.gui.experiment_service import run_experiment
from PyMieSimX.gui.interface import create_studio_app
from PyMieSimX.gui.examples import EXAMPLES, example_link
from PyMieSimX.gui.population_service import compute_population_optics
from PyMieSimX.gui.sharing import read_simulation
from PyMieSimX.gui.single_service import build_single_figure


def _raw_fields(controls, section):
    fields = {}
    for key, value in controls.items():
        if key.startswith("{"):
            field = json.loads(key)
            if field["section"] == section:
                fields[field["name"]] = value
    return fields


def test_gallery_links_and_parameters():
    """Every setup is discoverable before filtering or running JavaScript."""
    client = create_studio_app().test_client()
    page = client.get("/examples").text
    assert len({item["id"] for item in EXAMPLES}) == len(EXAMPLES)
    for item in EXAMPLES:
        assert f'id="example-{item["id"]}"' in page
        assert example_link(item) in page
        preview = f"/assets/example-{item['id']}.webp"
        assert preview in page
        assert client.get(preview).mimetype == "image/webp"
        for _, value in item["parameters"]:
            assert value in page


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda example: example["id"])
def test_example_links_restore_complete_setups_and_compute_finite_results(example):
    url = urlsplit(example_link(example))
    setup = read_simulation(url.query, url.path)
    assert setup == example["setup"]
    controls = setup["controls"]
    if setup["page"] == "/experiment":
        result = run_experiment(
            source_type=controls["source-type"], source_values=_raw_fields(controls, "source"),
            scatterer_type=controls["scatterer-type"], scatterer_values=_raw_fields(controls, "scatterer"),
            detector_type=controls["detector-type"], detector_values={}, measure=controls["measure-select"],
        )
        assert result["measures"] == controls["measure-select"]
        assert result["row_count"] > 100
        assert controls["x-axis-select"] in result["parameter_columns"]
        for measure in result["measures"]:
            assert np.isfinite([row[measure] for row in result["rows"]]).all()
        if example["id"] == "gold-nanoshell":
            assert len({row["shell_thickness"] for row in result["rows"]}) == 3
    elif setup["page"] == "/single":
        figure, _ = build_single_figure(
            source_type=controls["single-source-type"], source_values=_raw_fields(controls, "single-source"),
            scatterer_type=controls["single-scatterer-type"], scatterer_values=_raw_fields(controls, "single-scatterer"),
            representation=controls["single-representation"], sampling=int(controls["single-sampling"]),
            projection=controls["single-projection"], plot_settings=setup["plot_settings"],
        )
        assert figure.data
        if controls["single-representation"] == "s1s2":
            assert all(np.isfinite(trace.r).all() for trace in figure.data)
        elif controls["single-representation"] == "spf":
            surface = figure.data[0]
            assert surface.type == "surface"
            assert np.isfinite(surface.surfacecolor).all()
            assert np.isfinite(surface.z).all()
        if controls["single-representation"] == "nearfields":
            assert figure.data[0].colorscale == go.Heatmap(colorscale="Inferno").colorscale
            assert np.isfinite(figure.data[0].z).all()
            assert np.shape(figure.data[0].z) == (180, 180)
    else:
        result = compute_population_optics(
            wavelength_nm=controls["population-wavelength"], **_raw_fields(controls, "population"),
            distribution=controls["population-distribution"], diameter_nm=controls["population-diameter"],
            width=controls["population-width"], minimum_nm=controls["population-minimum"],
            maximum_nm=controls["population-maximum"], sampling=controls["population-sampling"],
            concentration_basis=controls["population-concentration-basis"], concentration=controls["population-concentration"],
        )
        assert result["results"]
        assert all(row["value"] is None or np.isfinite(row["value"]) for row in result["results"])
        assert len(result["distribution"]["number_fractions"]) == 96
