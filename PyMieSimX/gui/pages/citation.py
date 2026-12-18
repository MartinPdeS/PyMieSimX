"""Citation page composition."""

from dash import html

from PyMieSimX.gui.components import Card


from PyMieSimX.gui.citation import PYMIESIM_DOI, PYMIESIM_ARTICLE_URL, PYMIESIM_BIBTEX


def build_citation_page():
    """Build the citation page shown by the home-page citation button."""
    return html.Div(
        className="page-content-stack",
        children=[
            html.Section(
                className="page-hero documentation-page-hero",
                children=[
                    html.P("PyMieSim reference", className="eyebrow"),
                    html.H1("Cite PyMieSim"),
                    html.P(
                        "Use this reference when PyMieSim contributes to a scientific workflow, analysis, or publication.",
                        className="hero-text",
                    ),
                ],
            ),
            html.Section(
                className=Card.classes(color="blue", extra="panel documentation-card"),
                children=[
                    html.Div(className="card-header panel-header", children=[html.H2("BibTeX")]),
                    html.Div(className="card-body", children=[
                        html.Div("Copy this reference into your bibliography file.", className="home-info-copy"),
                        html.Pre(PYMIESIM_BIBTEX, className="citation-bibtex"),
                    ]),
                ],
            ),
            html.Section(
                className=Card.classes(color="blue", extra="panel documentation-card"),
                children=[
                    html.Div(className="card-header panel-header", children=[html.H2("Publication")]),
                    html.Div(className="card-body", children=[
                        html.Div(f"DOI: {PYMIESIM_DOI}", className="home-info-copy"),
                        html.A("View publication", href=PYMIESIM_ARTICLE_URL, target="_blank", rel="noopener noreferrer", className="inline-action"),
                    ]),
                ],
            ),
            html.Section(
                className=Card.classes(color="blue", extra="panel documentation-card"),
                children=[
                    html.Div(className="card-header panel-header", children=[html.H2("Citation guidance")]),
                    html.Div(className="card-body", children=[html.P("Please cite the publication above when using PyMieSim in academic work.")]),
                ],
            ),
        ],
    )
