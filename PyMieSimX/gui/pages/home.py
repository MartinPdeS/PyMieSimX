"""Home page composition."""

from importlib.metadata import PackageNotFoundError, version
from math import isfinite
from urllib.parse import quote
from dash import dcc, html
from PyMieSimX.gui.usage_metrics import show_public_metrics

_HOME_ICONS = {
    "views": '<path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6S2 12 2 12Z"/><circle cx="12" cy="12" r="2.5"/>',
    "citation": '<path d="M12 6C9 4 6 4 3 5v13c3-1 6-1 9 1 3-2 6-2 9-1V5c-3-1-6-1-9 1Zm0 0v13"/>',
    "lab": '<path d="M3 22h18M10 22v-4m-3 0h8a5 5 0 0 0 2-9m-3 5-5-5 5-5 5 5-5 5Zm1-9 2-2 3 3-2 2M7 15h5"/>',
    "install": '<path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"/>',
}


def _home_icon(*, name: str) -> html.Span:
    """Return a decorative icon that follows the link or metric color."""
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="black" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        f"{_HOME_ICONS[name]}</svg>"
    )
    return html.Span(
        className="home-small-icon",
        style={"--home-icon-mask": f'url("data:image/svg+xml,{quote(svg)}")'},
        **{"aria-hidden": "true"},
    )


def build_home_page(*, home_visits: int | float | None = None):
    """Build the landing page and its workflow cards."""
    return html.Div(
        className="page-content-stack",
        children=[
            html.Section(
                className="home-page-hero",
                children=[
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.Div(
                                        [html.Span("PyMieSimX"), html.Strong(f"v{_package_version()}")],
                                        className="home-hero-version",
                                    ),
                                    html.H1(["Light scattering ", html.Span("simulation")]),
                                    html.P(
                                        "Model one particle, sweep parameters, or simulate a particle ensemble with PyMieSim.",
                                        className="hero-text",
                                    ),
                                    dcc.Link(
                                        ["Explore example", html.Span("→", **{"aria-hidden": "true"})],
                                        href="/examples",
                                        refresh=False,
                                        className="home-hero-link",
                                    ),
                                ],
                                className="home-hero-copy",
                            ),
                            html.Img(src="/assets/home-angular-scattering.webp", alt="", className="home-hero-art"),
                            html.Canvas(
                                className="home-hero-surface",
                                **{"aria-hidden": "true", "data-mesh": "/assets/home-angular-mesh.json"},
                            ),
                        ],
                        className="home-hero-main",
                    ),
                    _home_actions(home_visits=home_visits),
                ],
            ),
            html.Div(
                className="home-capability-grid",
                children=[
                    _capability_card(
                        title="Single Scatterer",
                        description="Explore the angular scattering and polarization of one particle.",
                        href="/single",
                        illustration="/assets/home-sketch-single.webp",
                    ),
                    _capability_card(
                        title="Parameter Scan",
                        description="Sweep source, particle, or detector parameters and compare the results.",
                        href="/experiment",
                        illustration="/assets/home-sketch-experiment.webp",
                    ),
                    _capability_card(
                        title="Ensemble Optics",
                        description="Weight particle responses by size to estimate scattering, absorption, and albedo for a given size distribution and concentration.",
                        href="/population",
                        illustration="/assets/home-sketch-population.webp",
                    ),
                ],
            ),
            html.Nav(
                [
                    dcc.Link([_home_icon(name="citation"), html.Span("Cite PyMieSim")], href="/citation", refresh=False),
                    html.A([_home_icon(name="lab"), html.Span("Amsterdam Vesicle Center")], href="https://www.vesiclecenter.com/", target="_blank", rel="noopener noreferrer"),
                    dcc.Link([_home_icon(name="install"), html.Span("Install locally")], href="/documentation/install-local", refresh=False),
                ],
                className="home-resource-links",
                **{"aria-label": "Project resources"},
            ),
        ],
    )

def _home_actions(*, home_visits: int | float | None) -> html.Div:
    return html.Div(
        [
            _visit_metric(home_visits),
            html.Div(
                [
                    html.A(
                        [
                            html.Span("♥", className="home-support-icon", **{"aria-hidden": "true"}),
                            html.Span("Support Developer", className="home-support-label"),
                            html.Span("↗", className="home-support-arrow", **{"aria-hidden": "true"}),
                        ],
                        id="home-support-developer",
                        href="https://github.com/sponsors/MartinPdeS",
                        target="_blank",
                        rel="noopener noreferrer",
                        className="home-support-button",
                    ),
                    html.A(
                        [
                            html.Span("☆", className="home-support-icon", **{"aria-hidden": "true"}),
                            html.Span("Star on GitHub", className="home-support-label"),
                            html.Span("↗", className="home-support-arrow", **{"aria-hidden": "true"}),
                        ],
                        id="home-star-repository",
                        **{"aria-label": "Star PyMieSim on GitHub"},
                        href="https://github.com/MartinPdeS/PyMieSim",
                        target="_blank",
                        rel="noopener noreferrer",
                        className="home-support-button home-star-button",
                    ),
                ],
                className="home-support-actions",
            ),
        ],
        className="home-hero-actions",
    )


def _visit_metric(home_visits: int | float | None):
    """Show an available server count without displaying local or failed metrics."""
    if not show_public_metrics() or home_visits is None or not isfinite(home_visits) or home_visits < 0:
        return None
    return html.Div(
        [
            _home_icon(name="views"),
            html.Strong(f"{int(home_visits):,}", id="home-public-visit-count", className="home-visit-value"),
            html.Span("Home page views", className="home-visit-label"),
        ],
        className="home-visit-metric",
    )


def _package_version() -> str:
    try:
        return version("PyMieSimX")
    except PackageNotFoundError:
        return "development"


def _capability_card(*, title: str, description: str, href: str, illustration: str):
    """Build a workflow link with its illustration above the caption."""
    return html.A(
        [
            html.Div(
                html.Img(src=illustration, alt="", className="home-workflow-figure"),
                className="home-workflow-visual",
            ),
            html.H2(title),
            html.P([description, html.Span(" →", **{"aria-hidden": "true"})]),
        ],
        href=href,
        id=f"home-workflow-{href.strip('/')}",
        className="home-workflow-tile",
        **{"aria-label": f"Open {title}"},
    )
