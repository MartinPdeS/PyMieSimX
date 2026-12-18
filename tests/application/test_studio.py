"""Regression checks for the standalone sphere explorer."""

import pytest
from PyMieSimX.gui.interface import server


def test_studio_sweep():
    """Check the documented sphere efficiency and forward direction."""
    client = server.test_client()
    assert b"Scattering Studio" in client.get("/studio").data
    assert client.get("/studio/static/studio.js").status_code == 200
    samples = client.get("/studio/spectrum?diameter=600&index=1.4").get_json()["samples"]
    assert [sample["wavelength"] for sample in samples] == list(range(400, 801, 4))
    # Equal size parameter to the 500 nm sphere at 650 nm.
    sample = samples[95]
    assert sample["efficiency"] == pytest.approx(1.629, abs=0.001)
    assert len(sample["intensity"]) == 361
    assert sample["intensity"][0] == 1
    assert sample["intensity"][-1] < 1


@pytest.mark.parametrize("query", ["", "diameter=0&index=1.5", "diameter=500&index=nan", "diameter=500&index=3"])
def test_invalid_studio_parameters(query):
    """Reject invalid inputs before invoking PyMieSim."""
    assert server.test_client().get("/studio/spectrum?" + query).status_code == 400
