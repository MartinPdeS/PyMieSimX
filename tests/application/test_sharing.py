"""Simulation links preserve setup state and reject malformed configurations."""

import ast
import base64
import json
import zlib
from urllib.parse import urlencode

import pytest

from PyMieSimX.gui.python_export import simulation_script
from PyMieSimX.gui.sharing import (
    MAX_TOKEN_LENGTH, MAX_PAYLOAD_BYTES, control_key, encode_simulation, read_simulation,
)


def field_key(section, name):
    return control_key({"kind": "field", "section": section, "name": name})


def sweep_payload():
    return {"v": 1, "page": "/experiment", "controls": {
        "source-type": "PlaneWaveSet", "scatterer-type": "SphereSet", "detector-type": "None",
        "measure-select": ["Qsca", "Qext"], "x-axis-select": "diameter", "plot-experiment-projection": "cartesian",
        field_key("source", "wavelength"): "600:700:3", field_key("source", "polarization"): "0,90",
        field_key("source", "amplitude"): "1", field_key("scatterer", "diameter"): "80,120",
        field_key("scatterer", "material"): "1.45+0.02j", field_key("scatterer", "medium"): "1.33",
        "plot-experiment-font-size": 22, "plot-experiment-grid": False,
    }, "plot_settings": {"font_size": 22, "show_grid": False, "template": "plotly_dark", "graph_height": 640}}


def search_for(payload):
    return "?" + urlencode({"simulation": encode_simulation(payload)})


def test_round_trip_preserves_raw_sweeps_multiple_measures_and_plot_settings():
    payload = sweep_payload()
    assert read_simulation(search_for(payload), "/experiment") == payload
    assert read_simulation("?other=ordinary", "/experiment") is None


@pytest.mark.parametrize("search", ["?simulation=", "?simulation=!!!", "?simulation=e30", "?simulation=YQ&simulation=Yg",
                                    "?simulation=" + "a" * (MAX_TOKEN_LENGTH + 1)])
def test_invalid_link_is_rejected(search):
    with pytest.raises(ValueError):
        read_simulation(search, "/experiment")


@pytest.mark.parametrize("changes", [{"v": 2}, {"v": True}, {"controls": {"run-experiment-button": 1}},
                                     {"controls": {"source-type": ["PlaneWaveSet"]}},
                                     {"plot_settings": {"template": {"bad": "value"}}}])
def test_untrusted_payload_is_rejected(changes):
    payload = {**sweep_payload(), **changes}
    token = base64.urlsafe_b64encode(zlib.compress(json.dumps(payload).encode())).decode()
    with pytest.raises(ValueError):
        read_simulation("?simulation=" + token, "/experiment")


def test_wrong_workspace_and_oversized_configuration_are_rejected():
    with pytest.raises(ValueError, match="different workspace"):
        read_simulation(search_for(sweep_payload()), "/single")
    payload = sweep_payload()
    payload["controls"][field_key("source", "wavelength")] = "1," * MAX_PAYLOAD_BYTES
    with pytest.raises(ValueError, match="too large"):
        encode_simulation(payload)


@pytest.mark.parametrize("material", ["1.47+0.03j", "main/SiO2/Malitson", "gold"])
def test_material_mode_and_raw_input_restore_together(material):
    setup = sweep_payload()
    setup["controls"][field_key("scatterer", "material")] = material
    restored = read_simulation(search_for(setup), "/experiment")
    assert restored == setup


def test_compressed_payload_expansion_is_bounded():
    token = base64.urlsafe_b64encode(zlib.compress(b"a" * (MAX_PAYLOAD_BYTES + 1))).decode()
    with pytest.raises(ValueError, match="could not be read"):
        read_simulation("?simulation=" + token, "/experiment")


def test_python_export_preserves_sweeps_and_quotes_field_text():
    controls = sweep_payload()["controls"]
    text = "1.5'\nraise RuntimeError('invalid')"
    controls[field_key("scatterer", "material")] = text
    script = simulation_script(path="/experiment", controls=controls, settings={}, theme="dark")
    tree = ast.parse(script)
    inputs = ast.literal_eval(tree.body[1].value)
    assert inputs["scatterer_values"]["material"] == text
    assert inputs["source_values"]["wavelength"] == "600:700:3"
    assert inputs["measure"] == ["Qsca", "Qext"]
    assert not any(isinstance(node, ast.Raise) for node in ast.walk(tree))
