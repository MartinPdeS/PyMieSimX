"""Canonical page information for public Studio pages."""

from flask import Response
from PyMieSimX.gui.calculators import CALCULATORS, PAPER


PAGE_METADATA = {
    "/studio": {
        "title": "Scattering Studio — Sphere Explorer | PyMieSim-Studio",
        "description": "Explore a sphere’s far field, detector collection and wavelength sweep interactively.",
    },
    "/examples": {
        "title": "Mie Scattering Examples — Nanoparticle Resonances & More | PyMieSim-Studio",
        "description": "Explore Mie scattering examples: gold and silver nanoparticle resonances, silica size sweeps, gold nanoshells, angular scattering, and suspension optics.",
    },
    "/": {
        "title": "Online Mie Scattering Calculator | PyMieSim-Studio",
        "description": "Calculate Mie scattering in your browser with PyMieSim-Studio. Explore single particles, run parameter sweeps, and export results with the PyMieSim solver.",
    },
    "/single": {
        "title": "Mie Scattering Calculator — Single Scatterer | PyMieSim-Studio",
        "description": "Explore nanoparticle scattering with the Single Scatterer calculator. Configure a source and particle to inspect angular scattering, polarization, and fields.",
    },
    "/experiment": {
        "title": "Mie Parameter Sweep — Parameter Scan | PyMieSim-Studio",
        "description": "Run a Mie parameter sweep over source, particle, and detector settings. Plot scattering measures and export results as CSV with Parameter Scan.",
    },
    "/population": {
        "title": "Particle Population Scattering — Ensemble Optics | PyMieSim-Studio",
        "description": "Explore optical scattering from particle size distributions with Ensemble Optics. Configure particle populations and compare their scattering response.",
    },
    "/documentation": {
        "title": "Mie Scattering Simulation Guide — Documentation | PyMieSim-Studio",
        "description": "Learn to configure PyMieSim-Studio scattering simulations, explore single particles, run parameter scans, and interpret optical inputs and results.",
    },
    "/documentation/install-local": {
        "title": "Local Installation — Documentation | PyMieSim-Studio",
        "description": "Install PyMieSim-Studio locally to run the Mie scattering GUI on your computer and use the Python API for optical simulations.",
    },
    "/documentation/sellmeier": {
        "title": "Sellmeier Refractive Index — Documentation | PyMieSim-Studio",
        "description": "Learn how to specify wavelength-dependent refractive indices with Sellmeier coefficients for optical materials in PyMieSim-Studio.",
    },
    "/documentation/field-syntax": {
        "title": "Input and Sweep Syntax — Documentation | PyMieSim-Studio",
        "description": "Configure scientific inputs, physical units, and parameter ranges in PyMieSim-Studio. Learn the field syntax for Mie scattering parameter sweeps.",
    },
    "/citation": {
        "title": "Citation | PyMieSim-Studio",
        "description": "Find the publication and citation information for PyMieSim, the open-source solver used by PyMieSim-Studio scattering simulations.",
    },
    "/settings": {
        "title": "Settings | PyMieSim-Studio",
        "description": "Customize the appearance and plotting preferences of your PyMieSim-Studio workspace.",
    },
    "/admin": {
        "title": "Administration | PyMieSim-Studio",
        "description": "PyMieSim-Studio administration dashboard.",
    },
}


PAGE_METADATA.update({
    path: {"title": page.title + " | PyMieSim-Studio", "description": page.description}
    for path, page in CALCULATORS.items()
})
PUBLIC_URL = "https://pymiesim.onrender.com"
PUBLIC_PATHS = sorted(PAGE_METADATA.keys() - {"/admin", "/settings"})
PREVIEW = "https://martinpdes.github.io/PyMieSim-Studio/docs/latest/_static/app-screenshot.png"
APP_SCHEMA = {
    "@context": "https://schema.org",
    "@type": "WebApplication",
    "name": "PyMieSim-Studio",
    "url": PUBLIC_URL + "/",
    "description": PAGE_METADATA["/"]["description"],
    "applicationCategory": "ScienceApplication",
    "operatingSystem": "Any",
    "image": PREVIEW,
    "sameAs": "https://github.com/MartinPdeS/PyMieSim-Studio",
}

SCHEMAS = {"/": APP_SCHEMA, **{
    path: {**APP_SCHEMA, "name": page.title, "description": page.description,
           "url": PUBLIC_URL + path, "citation": PAPER}
    for path, page in CALCULATORS.items()
}}


def register_crawlers(application):
    """Serve the sitemap and robots policy on the public Flask server."""
    @application.get("/robots.txt")
    def robots():
        """Advertise the hosted sitemap."""
        return Response(f"User-agent: *\nAllow: /\nSitemap: {PUBLIC_URL}/sitemap.xml\n", mimetype="text/plain")

    @application.get("/sitemap.xml")
    def sitemap():
        """List only canonical, public workspaces and guides."""
        entries = "".join(f"<url><loc>{PUBLIC_URL}{path}</loc></url>" for path in PUBLIC_PATHS)
        return Response(f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{entries}</urlset>', mimetype="application/xml")
