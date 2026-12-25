#!/usr/bin/env python3
"""Generate the README with the Studio brand and the legacy package name."""

import argparse
from importlib.resources import files
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from martinpdes_maintenance.readme import ReadmeError, update_readme

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--check", action="store_true", help="Check whether the generated README is current.")
arguments = parser.parse_args()
root = Path(__file__).resolve().parents[1]
template = files("martinpdes_maintenance").joinpath("readme.rst.j2").read_text(encoding="utf-8")
if "python -m pip install {{ name }}" not in template or '{{ "=" * [name|length, 8]|max }}' not in template:
    raise SystemExit("The shared README template changed; review the Studio branding adapter.")
template = template.replace("{{ name }}", "PyMieSim-Studio")
template = template.replace("python -m pip install PyMieSim-Studio", "python -m pip install {{ name }}")
template = template.replace('[name|length, 8]', '[15, 8]')
template = template.replace('~ name|replace("-", "--")|replace("_", "__")', '~ "PyMieSim--Studio"')
template = template.replace('"Launch " ~ name, demo', '"Launch PyMieSim-Studio", demo')
with TemporaryDirectory(prefix="pymiesim-readme-") as temporary_directory:
    template_directory = Path(temporary_directory)
    (template_directory / "readme.rst.j2").write_text(template, encoding="utf-8")
    with patch("martinpdes_maintenance.readme.files", return_value=template_directory):
        try:
            update_readme(root=root, check=arguments.check)
        except ReadmeError as error:
            raise SystemExit(str(error)) from error
