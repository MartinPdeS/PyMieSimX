"""Curated examples that open reproducible, automatically run simulations."""

from dash import html
from PyMieSimX.gui.components import Card
from PyMieSimX.gui.examples import EXAMPLES, THEME_COLORS, example_link


def build_examples_page():
    """Present a mixed selection of simulations without computing on page load."""
    return html.Div(className="page-content-stack examples-page", children=[
        html.Section(className="page-hero", children=[
            html.H1("Examples"),
            html.P("Choose an example to open its setup and run the simulation.", className="hero-text"),
        ]),
        html.Div(className="examples-grid", children=[_example_card(example) for example in EXAMPLES]),
    ])


def _example_card(example):
    return html.Article(id=f"example-{example['id']}", className=Card.classes(color=THEME_COLORS[example["topic"]], extra="example-card"), children=[
        html.Span(example["topic"], className="example-topic"),
        html.H2(example["title"]),
        html.P(example["description"], className="example-description"),
        html.Dl(className="example-parameters", children=[html.Div([html.Dt(label), html.Dd(value)]) for label, value in example["parameters"]]),
        html.Div(className="example-card-actions", children=[html.A("Open simulation →", href=example_link(example), className="example-open toolbar-button toolbar-button-primary")]),
    ])
