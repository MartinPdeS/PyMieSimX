"""Page metadata for direct requests and navigation within the Dash shell."""

from html import escape
import json
from dash import Dash, Input, Output
from flask import Response, has_request_context, request
from PyMieSimX.gui.calculators import CALCULATORS, PAPER, THEORY, TUTORIALS


PAGE_METADATA = {
    "/examples": {
        "title": "Mie Scattering Examples — Nanoparticle Resonances & More | PyMieSimX",
        "description": "Explore Mie scattering examples: gold and silver nanoparticle resonances, silica size sweeps, gold nanoshells, angular scattering, and suspension optics.",
    },
    "/": {
        "title": "Online Mie Scattering Calculator | PyMieSimX",
        "description": "Calculate Mie scattering in your browser with PyMieSimX. Explore single particles, run parameter sweeps, and export results with the PyMieSim solver.",
    },
    "/single": {
        "title": "Mie Scattering Calculator — Single Scatterer | PyMieSimX",
        "description": "Explore nanoparticle scattering with the Single Scatterer calculator. Configure a source and particle to inspect angular scattering, polarization, and fields.",
    },
    "/experiment": {
        "title": "Mie Parameter Sweep — Parameter Scan | PyMieSimX",
        "description": "Run a Mie parameter sweep over source, particle, and detector settings. Plot scattering measures and export results as CSV with Parameter Scan.",
    },
    "/population": {
        "title": "Particle Population Scattering — Ensemble Optics | PyMieSimX",
        "description": "Explore optical scattering from particle size distributions with Ensemble Optics. Configure particle populations and compare their scattering response.",
    },
    "/documentation": {
        "title": "Mie Scattering Simulation Guide — Documentation | PyMieSimX",
        "description": "Learn to configure PyMieSimX scattering simulations, explore single particles, run parameter scans, and interpret optical inputs and results.",
    },
    "/documentation/install-local": {
        "title": "Local Installation — Documentation | PyMieSimX",
        "description": "Install PyMieSimX locally to run the Mie scattering GUI on your computer and use the Python API for optical simulations.",
    },
    "/documentation/sellmeier": {
        "title": "Sellmeier Refractive Index — Documentation | PyMieSimX",
        "description": "Learn how to specify wavelength-dependent refractive indices with Sellmeier coefficients for optical materials in PyMieSimX.",
    },
    "/documentation/field-syntax": {
        "title": "Input and Sweep Syntax — Documentation | PyMieSimX",
        "description": "Configure scientific inputs, physical units, and parameter ranges in PyMieSimX. Learn the field syntax for Mie scattering parameter sweeps.",
    },
    "/citation": {
        "title": "Citation | PyMieSimX",
        "description": "Find the publication and citation information for PyMieSim, the open-source solver used by PyMieSimX scattering simulations.",
    },
    "/settings": {
        "title": "Settings | PyMieSimX",
        "description": "Customize the appearance and plotting preferences of your PyMieSimX workspace.",
    },
    "/admin": {
        "title": "Administration | PyMieSimX",
        "description": "PyMieSimX administration dashboard.",
    },
}


PAGE_METADATA.update({
    path: {"title": page.title + " | PyMieSimX", "description": page.description}
    for path, page in CALCULATORS.items()
})
PUBLIC_URL = "https://pymiesim.onrender.com"
PUBLIC_PATHS = sorted(PAGE_METADATA.keys() - {"/admin", "/settings"})
PREVIEW = "https://martinpdes.github.io/PyMieSimX/docs/latest/_static/app-screenshot.png"
APP_SCHEMA = {
    "@context": "https://schema.org",
    "@type": "WebApplication",
    "name": "PyMieSimX",
    "url": PUBLIC_URL + "/",
    "description": PAGE_METADATA["/"]["description"],
    "applicationCategory": "ScienceApplication",
    "operatingSystem": "Any",
    "image": PREVIEW,
    "sameAs": "https://github.com/MartinPdeS/PyMieSimX",
}

SCHEMAS = {"/": APP_SCHEMA, **{
    path: {**APP_SCHEMA, "name": page.title, "description": page.description,
           "url": PUBLIC_URL + path, "citation": PAPER}
    for path, page in CALCULATORS.items()
}}


def preview_html(*, path):
    """Provide crawlable copy from the same trusted content as the hydrated page."""
    page = CALCULATORS.get(path)
    paths = page.related if page else CALCULATORS
    links = " · ".join(f'<a href="{route}">{escape(CALCULATORS[route].name)}</a>' for route in paths)
    title = page.title if page else "Online Mie scattering calculator"
    content = (f"<h2>Understanding the result</h2><p>{escape(page.interpretation)}</p>"
               f"<p>{escape(page.equation)}</p><p>{escape(page.limitation)}</p>") if page else ""
    return (
        f'<main class="calc-preview"><h1>{escape(title)}</h1><p>{escape(PAGE_METADATA[path]["description"])}</p>'
        f'{content}<h2>Guided simulations</h2><nav>{links}</nav><p><a href="{THEORY}">Scattering theory</a> · '
        f'<a href="{PAPER}">PyMieSim paper</a> · <a href="{TUTORIALS}">Interactive tutorials</a></p>'
        '<noscript>Enable JavaScript to calculate and export results.</noscript></main>'
    )


class SearchDash(Dash):
    """Include route-specific metadata in the initial HTML response."""

    def interpolate_index(self, **kwargs):
        """Render public URLs independently of proxy headers and shared inputs."""
        path = request.path if has_request_context() else "/"
        metadata = PAGE_METADATA.get(path, PAGE_METADATA["/"])
        title = escape(metadata["title"])
        description = escape(metadata["description"])
        kwargs["title"] = title
        kwargs["metas"] += f'<meta name="description" content="{description}">'
        if path in PUBLIC_PATHS:
            url = PUBLIC_URL + path
            kwargs["metas"] += (
                f'<link rel="canonical" href="{url}">'
                f'<meta property="og:url" content="{url}">'
                f'<meta property="og:title" content="{title}">'
                f'<meta property="og:description" content="{description}">'
                f'<meta property="og:image" content="{PREVIEW}">'
                '<meta property="og:type" content="website">'
                '<meta name="twitter:card" content="summary_large_image">'
            )
        else:
            kwargs["metas"] += '<meta name="robots" content="noindex">'
        if path in SCHEMAS:
            kwargs["metas"] += f'<script type="application/ld+json">{json.dumps(SCHEMAS[path])}</script>'
            kwargs["app_entry"] = f'<div id="react-entry-point">{preview_html(path=path)}</div>'
        return super().interpolate_index(**kwargs)


def register_page_metadata(application: Dash) -> None:
    """Expose public routes to crawlers and synchronize the head on navigation."""
    @application.server.get("/robots.txt")
    def robots():
        """Advertise the hosted sitemap."""
        return Response(f"User-agent: *\nAllow: /\nSitemap: {PUBLIC_URL}/sitemap.xml\n", mimetype="text/plain")

    @application.server.get("/sitemap.xml")
    def sitemap():
        """List only canonical, public workspaces and guides."""
        entries = "".join(f"<url><loc>{PUBLIC_URL}{path}</loc></url>" for path in PUBLIC_PATHS)
        return Response(f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{entries}</urlset>', mimetype="application/xml")

    application.clientside_callback(
        """function(pathname) {
            const pages = """ + json.dumps(PAGE_METADATA) + """;
            const publicPaths = """ + json.dumps(PUBLIC_PATHS) + """;
            const origin = """ + json.dumps(PUBLIC_URL) + """;
            const path = pathname || '/';
            const metadata = pages[path] || pages['/'];
            document.title = metadata.title;
            document.head.querySelector('meta[name="description"]').content = metadata.description;
            const update = (tag, key, name, value) => {
                let element = document.head.querySelector(tag + '[' + key + '="' + name + '"]');
                if (!value) {
                    if (element) element.remove();
                    return;
                }
                if (!element) {
                    element = document.createElement(tag);
                    element.setAttribute(key, name);
                    document.head.appendChild(element);
                }
                element.setAttribute(tag === 'link' ? 'href' : 'content', value);
            };
            const visible = publicPaths.includes(path);
            update('meta', 'name', 'robots', visible ? null : 'noindex');
            update('link', 'rel', 'canonical', visible && origin + path);
            update('meta', 'property', 'og:url', visible && origin + path);
            update('meta', 'property', 'og:title', visible && metadata.title);
            update('meta', 'property', 'og:description', visible && metadata.description);
            update('meta', 'property', 'og:image', visible && """ + json.dumps(PREVIEW) + """);
            update('meta', 'property', 'og:type', visible && 'website');
            update('meta', 'name', 'twitter:card', visible && 'summary_large_image');
            const schema = document.head.querySelector('script[type="application/ld+json"]');
            const schemas = """ + json.dumps(SCHEMAS) + """;
            if (schemas[path]) {
                const script = schema || document.createElement('script');
                script.type = 'application/ld+json';
                script.textContent = JSON.stringify(schemas[path]);
                if (!schema) document.head.appendChild(script);
            } else if (schema) {
                schema.remove();
            }
            const menu = document.getElementById('calculator-menu');
            if (menu) {
                const active = path !== '/' && Boolean(schemas[path]);
                menu.open = active && window.innerWidth > 1080;
            }
            for (const link of document.querySelectorAll('#calculator-menu a, #sidebar-link-citation')) {
                link.classList.toggle('active', link.pathname === path);
                if (link.pathname === path) link.setAttribute('aria-current', 'page');
                else link.removeAttribute('aria-current');
            }
            return path;
        }""",
        Output("page-metadata", "data"),
        Input("url", "pathname"),
    )
