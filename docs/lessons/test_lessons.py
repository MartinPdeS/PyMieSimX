"""Recompute the downloadable examples and check their stated conclusions."""
import numpy as np
from docs.lessons import lessons
from PyMieSimX.gui.sharing import read_simulation


def test_lessons(tmp_path, monkeypatch):
    """Check all plotted values and the raw settings encoded in the share links."""
    published = lessons.DIRECTORY
    monkeypatch.setattr(lessons, "DIRECTORY", tmp_path)
    lessons.main()
    for name in ("rayleigh", "resonances", "collection"):
        filename = f"{name}.csv"
        expected = np.loadtxt(published / filename, delimiter=",", skiprows=1)
        actual = np.loadtxt(tmp_path / filename, delimiter=",", skiprows=1)
        np.testing.assert_allclose(actual, expected, rtol=1e-6, atol=1e-10)
        payloads = []
        for directory in (published, tmp_path):
            link = (directory / f"{name}.inc").read_text()
            query = link.split("/experiment?", 1)[1].split(">", 1)[0]
            payloads.append(read_simulation(query, "/experiment"))
        assert payloads[0] == payloads[1]
        if name == "rayleigh":
            assert actual[actual[:, 1] > 5, 0][0] == 198
        elif name == "resonances":
            assert actual[actual[:, 1].argmax(), 0] == 705
            np.testing.assert_allclose(actual[:, 1] * actual[:, 2], actual[:, 3])
        else:
            assert actual[actual[:, 1] > 50, 0][0] == 0.63
            assert np.all(np.diff(actual[:, 1]) > 0)
