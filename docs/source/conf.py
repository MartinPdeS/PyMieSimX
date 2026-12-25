"""Sphinx configuration for PyMieSimX."""

import csv
from html import escape
import json
import subprocess
import sys
from pathlib import Path
from textwrap import shorten
from docutils import nodes
from markupsafe import Markup
from martinpdes_docs import configure


# API autodoc imports the calculation services, which resolve named PyOptik
# materials. Populate the catalogue on a fresh documentation runner.
try:
    from PyOptik.directories import user_data_path
except ImportError:
    user_data_path = None
else:
    catalog_path = Path(user_data_path) / "rii" / "catalog-nk.yml"
    if not catalog_path.is_file():
        subprocess.run(
            [sys.executable, "-m", "PyOptik", "setup", "--no-progress"],
            check=True,
        )


project = "PyMieSim-Studio"
package = "PyMieSimX"
repository = "MartinPdeS/PyMieSim-Studio"
author = "Martin Poinsinet de Sivry-Houle"

# PyMieSimX documents a stable Python API and its Studio application; it does
# not currently have executable gallery examples.
globals().update(
    configure(
        project=project,
        docs_root=Path(__file__).resolve().parent,
        package=package,
        version="auto",
        author=author,
        repository=repository,
        logo="../images/logo-light.svg",
        logo_text="",
        logo_alt_text="PyMieSim-Studio home",
        html_theme_options={"logo": {"image_dark": "../images/logo-dark.svg"}},
        favicon="_static/favicon.svg",
        html_css_files=["pymiesimx.css"],
        include_gallery=False,
        autodoc_default_options={"members": True},
    )
)


html_baseurl = "https://martinpdes.github.io/PyMieSim-Studio/docs/latest/"
preview_url = html_baseurl + "_static/app-screenshot.png"


def add_search_metadata(app, pagename, templatename, context, doctree):
    """Describe each document using its title and first explanatory paragraph."""
    if doctree is None or not context.get("pageurl"):
        return
    title = Markup(context["title"]).striptags()
    if pagename == "index":
        title = context["title"] = "PyMieSim-Studio | Online Mie scattering calculator and Python API"
        description = "Use PyMieSim-Studio to simulate single particles, scan optical parameters and model dilute particle populations in a browser or with Python."
        schema = {
            "@context": "https://schema.org",
            "@type": "SoftwareSourceCode",
            "name": project,
            "codeRepository": f"https://github.com/{repository}",
            "url": context["pageurl"],
            "description": description,
            "programmingLanguage": "Python",
        }
        context["metatags"] += f'<script type="application/ld+json">{json.dumps(schema)}</script>'
    else:
        paragraphs = (node.astext() for node in doctree.findall(nodes.paragraph))
        summary = next((text for text in paragraphs if len(text) >= 45), f"Explore the {project} Python documentation.")
        description = shorten(f"{title} — {summary}", width=165, placeholder="…")
    context["metatags"] += (
        f'<meta name="description" content="{escape(description)}">'
        f'<meta property="og:title" content="{escape(title)}">'
        f'<meta property="og:description" content="{escape(description)}">'
        f'<meta property="og:url" content="{escape(context["pageurl"])}">'
        f'<meta property="og:image" content="{preview_url}">'
        '<meta property="og:type" content="website">'
        '<meta name="twitter:card" content="summary_large_image">'
    )


def write_sitemap(app, exception):
    """List published documents under the stable latest release URL."""
    if exception or app.builder.name != "html":
        return
    entries = "".join(
        f"<url><loc>{escape(html_baseurl + app.builder.get_target_uri(name))}</loc></url>"
        for name in sorted(app.env.found_docs)
        if name != "sg_execution_times" and not name.endswith("/sg_execution_times")
    )
    sitemap = Path(app.outdir) / "sitemap.xml"
    sitemap.write_text(f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{entries}</urlset>', encoding="utf-8")


def embed_lesson_data(app, docname, source):
    """Embed the downloadable numeric samples so sliders also work offline."""
    if docname != "tutorials":
        return
    for lesson in ("rayleigh", "resonances", "collection"):
        path = Path(app.srcdir).parent / "lessons" / f"{lesson}.csv"
        app.env.note_dependency(str(path))
        with path.open(newline="") as stream:
            reader = csv.reader(stream)
            next(reader)
            samples = [[float(value) for value in row] for row in reader]
        source[0] = source[0].replace(f"@{lesson}@", json.dumps(samples, allow_nan=False))


def setup(app):
    """Register HTML documentation hooks."""
    app.connect("source-read", embed_lesson_data)
    app.connect("html-page-context", add_search_metadata)
    app.connect("build-finished", write_sitemap)
