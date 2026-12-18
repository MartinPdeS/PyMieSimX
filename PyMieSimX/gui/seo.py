"""Page metadata for direct requests and navigation within the Dash shell."""

from html import escape
import json
from dash import Dash, Input, Output
from flask import has_request_context, request
from PyMieSimX.gui.calculators import CALCULATORS, PAPER, THEORY, TUTORIALS


from PyMieSimX.gui.metadata import PAGE_METADATA, PUBLIC_URL, PUBLIC_PATHS, PREVIEW, SCHEMAS, register_crawlers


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
    register_crawlers(application.server)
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
                const active = Array.from(menu.querySelectorAll('a')).some(link => link.pathname === path);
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
