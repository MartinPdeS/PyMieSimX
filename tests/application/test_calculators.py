"""Calculator scientific checks, crawlable HTML and workspace transfers."""

from urllib.parse import urlsplit
import json
import matplotlib.pyplot as plt
import numpy as np
import pytest
from PyMieSimX.gui.calculators import (
    CALCULATORS,
    DETECTOR,
    EFFICIENCY,
    MIE,
    PHASE,
    POPULATION,
    RAYLEIGH,
    SHELL,
    shared_inputs,
)
from PyMieSimX.gui.calculator_service import calculate
from PyMieSimX.gui.interface import create_dash_app
from PyMieSimX.gui.sharing import read_simulation


@pytest.fixture(scope="module")
def calculator_client():
    """Create one Flask test client to inspect direct requests without JavaScript."""
    return create_dash_app().server.test_client()


@pytest.mark.parametrize("path", CALCULATORS)
def test_scientific_html(calculator_client, path):
    """Check that the server includes indexable explanations with a clean canonical URL."""
    response = calculator_client.get(path + "?private=hidden-example")
    page = CALCULATORS[path]
    head, body = response.text.split("</head>")
    assert f"<h1>{page.title}</h1>" in body
    assert page.equation in body
    assert all(f'href="{related}"' in body for related in page.related)
    assert "hidden-example" not in response.text
    schema = json.loads(head.split('type="application/ld+json">')[1].split("</script>")[0])
    assert schema["url"] == "https://pymiesim.onrender.com" + path


@pytest.mark.parametrize("path", CALCULATORS)
def test_defaults(path):
    """Check graph, download, Python syntax and restoration of every calculator."""
    result = calculate(path=path, values={})
    assert result.csv and result.metrics and result.figure.data
    assert "from PyMieSim import" in result.code and "PyMieSimX" not in result.code
    compile(result.code, "<calculator>", "exec")
    target = urlsplit(result.advanced)
    assert target.path == {PHASE: "/single", POPULATION: "/population"}.get(path, "/experiment")
    assert read_simulation(target.query, target.path)["controls"]
    if path == MIE:
        scattering, absorption, extinction = result.figure.data[0].y
        assert scattering + absorption == pytest.approx(extinction)
        assert absorption > 0
    if path == RAYLEIGH:
        assert result.metrics["First error > 5%"] == "198 nm"
        mie, approximation = result.figure.data
        np.testing.assert_allclose(mie.y[0], approximation.y[0], rtol=2e-4)
    if path == PHASE:
        assert np.shape(result.figure.data[0].z) == (90, 90)
    if path == POPULATION:
        assert sum(result.figure.data[0].y) == pytest.approx(1)
    if path == DETECTOR:
        assert np.all(np.diff(result.figure.data[0].y) > 0)


def test_reference_and_limits():
    """Recover the documentation example and an optically invisible shell."""
    inputs = shared_inputs(path=MIE, search="?index=1.4&loss=0")
    result = calculate(path=MIE, values=inputs)
    assert result.figure.data[0].y[0] == pytest.approx(1.62901594)
    cross_sections = calculate(path=SHELL, values={"shell_index": 1.33, "medium": 1.33}).figure.data[0].y
    np.testing.assert_allclose(cross_sections, cross_sections[0], rtol=1e-6)
    scan = calculate(path=EFFICIENCY, values={"axis": "wavelength", "wavelength": 800})
    np.testing.assert_allclose(scan.figure.data[0].x[[0, -1]], [300, 800])


@pytest.mark.parametrize(
    "path, query",
    [
        (RAYLEIGH, "?stop=5"),
        (MIE, "?loss=-1"),
        (MIE, "?index=nan"),
        (PHASE, "?diameter=1:50:1000"),
        (DETECTOR, "?aperture=1.1"),
        (EFFICIENCY, "?axis=unknown"),
        (POPULATION, "?width=1"),
    ],
)
def test_invalid_inputs(path, query):
    """Reject invalid shared parameters before setting up the solver."""
    with pytest.raises(ValueError):
        shared_inputs(path=path, search=query)


def test_matched_sphere_has_no_spurious_peak():
    """Discard solver roundoff when the lossless sphere matches its medium."""
    result = calculate(path=EFFICIENCY, values={"index": 1.33, "medium": 1.33})
    np.testing.assert_array_equal(result.figure.data[0].y, 0)
    assert result.metrics["Peak at"] == "Flat scan"


@pytest.mark.parametrize(
    "path, values",
    [
        (MIE, {"loss": 0.04, "index": 1.65}),
        (RAYLEIGH, {"medium": 1.33, "stop": 420}),
        (SHELL, {"core": 160, "thickness": 44}),
        (PHASE, {"polarization": 37, "diameter": 320}),
        (EFFICIENCY, {"diameter": 650}),
        (EFFICIENCY, {"axis": "wavelength", "wavelength": 785}),
        (POPULATION, {"median": 300, "width": 1.12, "density": 2e6}),
        (DETECTOR, {"angle": 45, "power": 3, "medium": 1.33}),
    ],
)
def test_standalone_python(*, path, values, monkeypatch, capsys):
    """Run each copied script and compare its Matplotlib data with the dashboard."""
    result = calculate(path=path, values=values)
    monkeypatch.setattr(plt, "show", lambda: None)
    figure, axes = plt.subplots()
    try:
        exec(result.code, {})
        trace = result.figure.data[0]
        if path == PHASE:
            np.testing.assert_allclose(axes.images[0].get_array(), trace.z)
        elif path in (MIE, POPULATION):
            np.testing.assert_allclose([bar.get_height() for bar in axes.patches], trace.y)
            if path == POPULATION:
                output = capsys.readouterr().out.splitlines()
                numbers = [float(line.split()[-1]) for line in output[-3:]]
                expected = [float(value.split()[0]) for value in result.metrics.values()]
                np.testing.assert_allclose(numbers, expected, rtol=5e-4)
                np.testing.assert_allclose([bar.get_x() + bar.get_width() / 2 for bar in axes.patches], trace.x)
        else:
            for line, trace in zip(axes.lines, result.figure.data, strict=True):
                np.testing.assert_allclose(line.get_xdata(), trace.x)
                np.testing.assert_allclose(line.get_ydata(), trace.y)
    finally:
        plt.close(figure)
