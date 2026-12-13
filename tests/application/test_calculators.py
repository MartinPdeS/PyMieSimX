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
from PyMieSimX.gui.guided import LESSONS, guided_run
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
        assert mie.x[-1] == 850 and approximation.y[-1] > 10 * mie.y[-1]
        np.testing.assert_allclose(mie.y[0], approximation.y[0], rtol=2e-4)
    if path == PHASE:
        surface = result.figure.data[0]
        assert surface.type == "surface" and surface.z.shape == (90, 90)
        radius = np.sqrt(surface.x**2 + surface.y**2 + surface.z**2)
        np.testing.assert_allclose(radius, surface.surfacecolor / surface.surfacecolor.max())
        assert read_simulation(target.query, target.path)["controls"]["single-projection"] == "3d_radial"
        angular = np.loadtxt(result.csv.splitlines(), delimiter=",", skiprows=1, usecols=(1, 2, 3))
        np.testing.assert_allclose(angular[:, :2], surface.customdata.reshape(-1, 2))
        np.testing.assert_allclose(angular[:, 2], surface.surfacecolor.ravel())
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
        namespace = {}
        exec(result.code, namespace)
        trace = result.figure.data[0]
        if path == PHASE:
            assert namespace["axes"].name == "3d"
            for key in ("x", "y", "z"):
                np.testing.assert_allclose(namespace[key], trace[key], atol=1e-14)
            np.testing.assert_allclose(namespace["intensity"], trace.surfacecolor)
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
        if path == PHASE and "figure" in namespace:
            plt.close(namespace["figure"])
        plt.close(figure)

@pytest.mark.parametrize("path", CALCULATORS)
def test_guided_comparisons(*, path):
    """Check all presets, the single changed variable and the secondary plot units."""
    for _, values in LESSONS[path].trials:
        guide = guided_run(path=path, values=values)
        first = guide.run.figure.data[0]
        if path == RAYLEIGH:
            assert guide.control is None
            expected = 100 * np.abs(guide.run.figure.data[1].y / first.y - 1)
            np.testing.assert_allclose(guide.detail.data[0].y, expected, atol=1e-10)
            continue
        current_url = urlsplit(guide.run.advanced)
        control_url = urlsplit(guide.control.advanced)
        current = read_simulation(current_url.query, current_url.path)["controls"]
        reference = read_simulation(control_url.query, control_url.path)["controls"]
        assert current.keys() == reference.keys()
        assert sum(current[key] != reference[key] for key in current) == 1
        detail = guide.detail.data[0]
        if path == PHASE:
            other = guide.control.figure.data[0]
            assert first.cmax == other.cmax
            np.testing.assert_allclose(detail.z, (first.surfacecolor - other.surfacecolor) * 100 / first.cmax)
        elif path == POPULATION:
            assert detail.y[-1] == pytest.approx(100)
            assert np.all(np.diff(detail.y) >= 0)
        elif path == MIE:
            if first.y[2] == 0:
                assert detail.x[0] is None
            else:
                assert detail.x[0] + guide.detail.data[1].x[0] == pytest.approx(100)
        elif path == SHELL:
            np.testing.assert_allclose(detail.x, 200 + 2 * first.x)
            np.testing.assert_allclose(detail.y * np.pi * (detail.x / 2)**2, first.y)
        elif path == DETECTOR:
            np.testing.assert_allclose(np.sin(np.deg2rad(detail.x)), first.x)
            assert detail.y[-1] == pytest.approx(100)
        else:
            diameter = values["diameter"] if values.get("axis") == "wavelength" else first.x
            np.testing.assert_allclose(detail.y, first.y * np.pi * (diameter / 2)**2)


def test_guided_detector_in_medium():
    """Recover the configured NA from cone half-angles in a non-vacuum medium."""
    guide = guided_run(path=DETECTOR, values={"medium": 1.33, "angle": 35, "aperture": 0.6})
    np.testing.assert_allclose(1.33 * np.sin(np.deg2rad(guide.detail.data[0].x)), guide.run.figure.data[0].x)
    invisible = guided_run(path=DETECTOR, values={"medium": 1.5})
    assert np.all(np.isnan(invisible.detail.data[0].y))
