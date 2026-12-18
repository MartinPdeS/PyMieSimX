"""Public Studio pages and authenticated administration."""

import json
from urllib.parse import urlencode
from flask import Blueprint, redirect, render_template, request
from PyMieSimX.gui import usage_metrics
from PyMieSimX.gui.admin import (
    activity_values, collect_admin_dashboard_data, dashboard_values, has_admin_session, record_page_visit,
)
from PyMieSimX.gui.calculators import CALCULATORS, FIELDS, PAPER, PHASE, THEORY, TUTORIALS, shared_inputs
from PyMieSimX.gui.citation import PYMIESIM_ARTICLE_URL, PYMIESIM_BIBTEX
from PyMieSimX.gui.defaults import DEFAULT_PLOT_SETTINGS
from PyMieSimX.gui.examples import EXAMPLES, example_link
from PyMieSimX.gui.guided import LESSONS, guided_run
from PyMieSimX.gui.material_catalog import load_material_catalog
from PyMieSimX.gui.metadata import PAGE_METADATA, PREVIEW, PUBLIC_PATHS, PUBLIC_URL, SCHEMAS

site = Blueprint("site", __name__)
WORKSPACE_NAMES = {"/single": "Single scatterer", "/experiment": "Parameter scan", "/population": "Ensemble optics"}


def render_page(*, path: str, template: str, **context) -> str:
    """Render a Studio page with metadata from its canonical path.

    Parameters
    ----------
    path, template : str
        Known public or private path and server-selected template.
    **context
        Validated inputs and content for the requested page.

    Returns
    -------
    str
        Complete HTML with navigation and crawlable content.
    """
    if request.method == "GET":
        record_page_visit(route=path)
    return render_template(
        template, path=path, metadata=PAGE_METADATA[path], schema=SCHEMAS.get(path),
        canonical=PUBLIC_URL + path if path in PUBLIC_PATHS else None, preview=PREVIEW,
        workspaces=WORKSPACE_NAMES, calculators=CALCULATORS, tutorials=TUTORIALS, paper=PAPER,
        theory=THEORY, **context,
    )


@site.get("/single")
@site.get("/experiment")
@site.get("/population")
def render_workspace(*, path: str | None = None) -> str:
    """Open a simulation without discarding its versioned URL parameters."""
    return render_page(path=path or request.path, template="workspace.html")


@site.get("/")
def home():
    """Present Studio's simulation workspaces and guided entry points."""
    visits = usage_metrics.record_home_page_visit().home_page_visit_count if request.method == "GET" else None
    by_id = {item["id"]: item for item in EXAMPLES}
    featured = [
        by_id[key] for key in (
            "gold-near-field", "gold-resonance", "silica-suspension", "bead-angular", "gold-nanoshell",
        )
    ]
    return render_page(
        path="/", template="home.html", visits=visits if usage_metrics.show_public_metrics() else None,
        featured=featured, example_link=example_link, example_count=len(EXAMPLES),
    )


@site.get("/examples")
def examples():
    """Link directly to the existing versioned example setups."""
    return render_page(path=request.path, template="examples.html", examples=EXAMPLES, example_link=example_link)


@site.get("/settings")
def settings():
    """Edit separate local plotting defaults for each simulation."""
    return render_page(path=request.path, template="settings.html", defaults={**DEFAULT_PLOT_SETTINGS, "font_size": 14})


@site.get("/documentation")
@site.get("/documentation/install-local")
@site.get("/documentation/field-syntax")
@site.get("/documentation/sellmeier")
@site.get("/citation")
def reference():
    """Serve the existing documentation and citation URLs."""
    materials = []
    if request.path.endswith("/sellmeier"):
        materials = load_material_catalog()["sellmeier_reference"]
        if isinstance(materials, dict):
            materials = [materials]
    return render_page(path=request.path, template="reference.html", materials=materials,
                       article=PYMIESIM_ARTICLE_URL, bibtex=PYMIESIM_BIBTEX)


@site.get("/studio")
def explorer():
    """Open the interactive guided sphere explorer."""
    return render_page(path=request.path, template="explorer.html")


def calculator():
    """Render indexable calculator content, controls and reproducible trials."""
    path = request.path
    warning = ""
    try:
        values = shared_inputs(path=path, search=request.query_string.decode("ascii"))
    except ValueError as error:
        warning = f"Showing defaults. {error}"
        values = shared_inputs(path=path, search="")
    return render_page(path=path, template="guided.html", page=CALCULATORS[path], lesson=LESSONS[path],
                       values=values, fields=FIELDS, warning=warning, urlencode=urlencode)


for route in CALCULATORS:
    site.add_url_rule(route, view_func=calculator, methods=["GET"])


@site.get("/studio/api/v1/guided/<slug>")
def guided_result(slug):
    """Run one bounded guided calculation and its comparison."""
    path = "/" + slug
    if path not in CALCULATORS:
        return {"error": "Unknown calculator."}, 404
    try:
        values = shared_inputs(path=path, search=request.query_string.decode("ascii"))
        guide = guided_run(path=path, values=values)
    except (ValueError, ArithmeticError, RuntimeError) as error:
        return {"error": str(error)}, 400
    result = guide.run
    charts = [result.figure]
    if path == PHASE and guide.control:
        charts.append(guide.control.figure)
    return {
        "figures": [json.loads(chart.to_json()) for chart in charts],
        "detail": json.loads(guide.detail.to_json()), "metrics": result.metrics,
        "advanced": result.advanced, "csv": result.csv, "code": result.code,
        "control": {"csv": guide.control.csv, "code": guide.control.code} if guide.control else None,
        "labels": [guide.primary_label, guide.control_label], "finding": guide.finding,
        "explanation": guide.explanation, "cue": guide.cue, "follow_up": guide.follow_up, "note": guide.note,
        "share": path + "?" + urlencode(values),
    }


@site.get("/admin", strict_slashes=False)
def administration():
    """Require the existing signed session before rendering the admin shell."""
    if not has_admin_session():
        return redirect("/admin/login")
    if request.query_string or request.path.endswith("/"):
        return redirect("/admin")
    return render_page(path="/admin", template="admin.html")


@site.get("/studio/api/v1/activity")
def activity():
    """Serve private metrics only while the administrator session is valid."""
    if not has_admin_session():
        return {"error": "Sign in again."}, 401
    if request.args.get("paused") == "true":
        return "", 204
    views, unique, today, unique_today, traffic, pages, rows = activity_values(
        theme=request.args.get("theme", "light"), period=request.args.get("period", "all")
    )
    return {
        "totals": dashboard_values(collect_admin_dashboard_data()),
        "counts": [views, unique, today, unique_today], "rows": rows,
        "plots": [json.loads(figure.to_json()) for figure in (traffic, pages)],
    }


@site.after_request
def private_cache_policy(response):
    """Keep administration responses out of shared caches."""
    if request.endpoint in {"site.administration", "site.activity"}:
        response.headers["Cache-Control"] = "no-store"
    return response
