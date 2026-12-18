"""Reusable card primitives shared by all dashboard pages."""


from collections.abc import Sequence

from dash import html


def workspace_header(title: str, *, materials: bool = False):
    """Build the heading shared by simulation workspaces."""
    return html.Div(className="workspace-banner", children=[
        html.H1(title, className="workspace-header"),
        html.Div(className="edit-tools", role="group", **{"aria-label": "Workspace tools"}, children=[
            *([html.Button("Materials", id="browse-materials", n_clicks=0, title="Compare optical constants and apply a material")] if materials else []),
            html.Button("↶", id="undo-field", disabled=True, title="Undo field edit (Ctrl or ⌘ + Z)", **{"aria-label": "Undo field edit"}),
            html.Button("↷", id="redo-field", disabled=True, title="Redo field edit (Ctrl or ⌘ + Shift + Z)", **{"aria-label": "Redo field edit"}),
            html.Button("?", id="keyboard-help", title="Keyboard shortcuts", **{"aria-label": "Keyboard shortcuts"}),
        ]),
        html.Dialog(id="shortcuts", children=[
            html.H2("Keyboard shortcuts"),
            html.P("Use Ctrl on Windows and Linux or ⌘ on macOS."),
            html.Dl([item for label, keys in (
                ("Run simulation", "Ctrl + Enter"), ("Undo field edit", "Ctrl + Z"),
                ("Redo field edit", "Ctrl + Shift + Z"), ("Toggle sidebar", "Ctrl + B"),
                ("Resize focused divider", "←  →"), ("Close shortcuts", "Esc"),
            ) for item in (html.Dt(label), html.Dd(html.Kbd(keys)))]),
            html.P("History covers text and number fields on this page. While typing, undo and redo edit the text."),
            html.Button("Close", id="close-shortcuts"),
        ]),
    ])


class Card:
    """Build a RosettaX-style card with an optional colored left accent."""

    @classmethod
    def classes(cls, *, color: str = "blue", extra: str = "") -> str:
        """Return the shared card class names for any page component."""
        return " ".join(filter(None, ["card", "ui-card", f"ui-card--{color}", extra]))

    def __init__(self, children, *, class_name: str = "", color: str = "blue"):
        self.children = children
        self.class_name = class_name
        self.color = color

    def render(self):
        return html.Section(className=self.classes(color=self.color, extra=self.class_name), children=self.children)


class HeaderCard(Card):
    """Build a workflow header with an intro and embedded step cards."""

    def __init__(self, title: str, description: str, steps: Sequence[tuple[str, str, str, str]], *, color: str = "green"):
        super().__init__(children=[], class_name="workflow-header-card", color=color)
        self.title = title
        self.description = description
        self.steps = steps

    def render(self):
        return html.Section(
            className=self.classes(color=self.color, extra=self.class_name),
            children=[
                html.Div(
                    className="card-body workflow-header-body",
                    children=[
                        html.Div(
                            className="header-card-intro",
                            children=[html.H2(self.title), html.P(self.description)],
                        ),
                        html.Div(
                            className="header-card-steps",
                            children=[
                                html.Div(
                                    className=f"rosettax-workflow-step-card rosettax-workflow-step-card--{color}",
                                    children=[
                                        html.Div(number, className="header-step-number"),
                                        html.H6(step_title),
                                        html.P(step_description),
                                    ],
                                )
                                for number, step_title, step_description, color in self.steps
                            ],
                        ),
                    ],
                ),
            ]
        )
