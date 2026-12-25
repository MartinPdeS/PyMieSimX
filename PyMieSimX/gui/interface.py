"""Studio web server and local launcher."""

import json
import logging
from urllib.error import URLError
from urllib.request import Request, urlopen
import webbrowser

from flask import Flask, redirect

from PyMieSimX.gui.admin import admin_login, admin_logout
from PyMieSimX.gui.material_catalog import ensure_material_catalog
from PyMieSimX.gui.studio_api import studio
from PyMieSimX.gui.workspace_api import workspace
from PyMieSimX.gui.metadata import register_crawlers
from PyMieSimX.gui.site import site

LOGGER = logging.getLogger(__name__)
GITHUB_RELEASES_URL = "https://github.com/MartinPdeS/PyMieSim-Studio/releases"
GITHUB_LATEST_RELEASE_API_URL = "https://api.github.com/repos/MartinPdeS/PyMieSim-Studio/releases/latest"
PLATFORM_HINTS = {
    "windows": ("windows", "win", ".exe", ".msi"),
    "macos": ("mac", "darwin", "osx", ".dmg", ".pkg"),
    "linux": ("linux", "manylinux", "appimage", ".deb", ".rpm"),
}


def _initialize_material_catalog() -> None:
    """Prepare PyOptik data before any server builds Studio layout."""
    try:
        catalog_file = ensure_material_catalog()
        LOGGER.info("PyOptik material catalog ready at %s", catalog_file)
    except Exception as error:
        LOGGER.warning("Unable to initialize the PyOptik material catalog: %s", error)


def create_studio_app() -> Flask:
    """Create the standalone Studio application.

    Returns
    -------
    flask.Flask
        Public pages, optical simulations, downloads and protected administration.
    """
    application = Flask(__name__, static_folder="assets", static_url_path="/assets")
    application.register_blueprint(studio)
    application.register_blueprint(workspace)
    application.register_blueprint(site)
    application.add_url_rule("/admin/login", view_func=admin_login, methods=["GET", "POST"])
    application.add_url_rule("/admin/logout", view_func=admin_logout, methods=["POST"])
    _register_latest_download_route(application)
    register_crawlers(application)

    @application.errorhandler(404)
    def missing_page(error):
        """Keep unknown URLs out of search indexes."""
        return ('<!doctype html><html lang="en"><head><title>Page not found</title>'
                '<meta name="robots" content="noindex"></head><body><h1>Page not found</h1>'
                '<a href="/">Return to Studio</a></body></html>'), 404

    return application


def _register_latest_download_route(server: Flask) -> None:
    """Register a redirect endpoint for latest platform release downloads."""
    if "download_latest_release" in server.view_functions:
        return

    @server.get("/download/latest/<platform>")
    def download_latest_release(platform: str):
        hints = PLATFORM_HINTS.get(platform.lower())
        if not hints:
            return redirect(GITHUB_RELEASES_URL, code=302)
        try:
            request = Request(
                GITHUB_LATEST_RELEASE_API_URL,
                headers={"Accept": "application/vnd.github+json", "User-Agent": "PyMieSimX-GUI"},
            )
            with urlopen(request, timeout=5) as response:
                payload = json.load(response)
        except (URLError, TimeoutError, OSError, ValueError):
            LOGGER.debug("Unable to query latest release API", exc_info=True)
            return redirect(GITHUB_RELEASES_URL, code=302)

        for asset in payload.get("assets", []) if isinstance(payload, dict) else []:
            if any(hint in str(asset.get("name", "")).lower() for hint in hints):
                download_url = asset.get("browser_download_url")
                if isinstance(download_url, str) and download_url:
                    return redirect(download_url, code=302)
        return redirect(GITHUB_RELEASES_URL, code=302)


class OpticalSetupGUI:
    """Launch the Studio web application."""

    def __init__(self) -> None:
        self.app = app

    def run(self, host: str = "0.0.0.0", port: str = "8050", open_browser: bool = False, debug: bool = False) -> None:
        if open_browser:
            webbrowser.open(f"http://{host}:{port}/", new=2)
        self.app.run(debug=debug, host=host, port=port)


_initialize_material_catalog()
server = app = create_studio_app()


if __name__ == "__main__":
    OpticalSetupGUI().run(host="0.0.0.0", port="8050", debug=True)
