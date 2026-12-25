PyMieSim-Studio
===============

Run ``pymiesim-studio --host 127.0.0.1`` to open Studio. The command-line
launcher and ``PyMieSimX.application.wsgi:server`` both use the Flask
application. Import ``create_studio_app`` from :mod:`PyMieSimX` to create
an independent instance. Importing the calculation API starts no server.

**Guided simulations** links to the sphere explorer and all seven
calculators. Each calculator keeps its original URL, includes a worked
comparison and can transfer the inputs to a simulation workspace.
**Examples** opens reproducible setups. **Resources** contains the input
reference, material models, downloads, tutorials and citation.
**Settings** saves plot preferences in the current browser.

Simulation workspaces
---------------------

Single Scatterer, Parameter Scan and Ensemble Optics run once when opened.
A shared setup runs after its controls have loaded. After editing inputs,
choose **Run** or press Ctrl+Enter (⌘+Enter on macOS).

Open **Materials** beside the run controls to compare two PyOptik datasets. Set the
wavelength interval and probe in nm to read the refractive index and
extinction coefficient. Each curve stops at its published limits. Choose a
destination and apply the first material to update the form.

Choose **Python** beside **Run** to download an
editable script using the current inputs, including unsubmitted changes.
Run it in an environment with PyMieSimX and the relevant optical datasets.
Single and scan scripts display their plots. Ensemble scripts print CSV.

In Ensemble Optics the charts share an initial diameter range. Each optical
bar is the number fraction times the scattering or absorption cross section
in nm². Summing a color across all bins gives the corresponding mean cross
section. Zoom out to include the tails.

.. automodule:: PyMieSimX.gui.interface
   :members: create_studio_app, OpticalSetupGUI
   :show-inheritance:

Studio
------

Visit ``/single``, ``/experiment`` or ``/population``. Studio uses a custom HTML,
CSS and JavaScript client. SVG draws axes and curves, Canvas maps field
values to colors and Three.js renders the two 3D views.
Drag either 3D view to rotate both together. The scene illustrates the geometry
and polarization. Its dimensions and colors are schematic. The analysis
plot uses the numerical simulation.

In Parameter Scan, choose **+ Add measure** above the plot. Search by
name or symbol, tick the quantities you want, then choose **Apply** and
**Run**. Use **×** to remove individual measures. At least one measure
must remain selected. The available choices depend on the particle and
detector models.

**Save JSON** writes a version 1 setup containing the workspace, controls
and plot preferences. **Open JSON** validates the file in the corresponding
workspace and recalculates the result with the installed solver and material
catalog. For an archive, save the CSV separately. **Copy link** creates a shareable URL.
The previous ``/studio/`` workspace URLs continue to accept shared setups.

The Flask blueprint in ``gui/workspace_api.py`` serves the client and the
``/studio/api/v1/`` endpoints. GET ``schema`` describes the field definitions,
units, available models and materials. POST ``validate``, ``run``, ``python``
and ``share`` accept a setup JSON object. Single and ensemble requests
return directly. A parameter scan returns HTTP 202 and an opaque ID.
Poll POST ``result?id=...`` with the setup until completion. DELETE
``jobs/<id>`` cancels a queued scan. Jobs are held in the existing in-process
queue, so polling must reach the same server process. Restarting the process
clears jobs. Saved setup files remain usable.

Three.js 0.180.0 browser modules and their MIT license are bundled in
``gui/studio/``. Running Studio requires no Node.js build step.
The Python plotting API continues to return Plotly figures.

Studio requests ``format=samples`` for single-particle results and completed
parameter scans. Dense arrays use little-endian float64 values in row-major
order with shape metadata. The browser builds grid CSV exports from these
samples. Requests without this parameter retain the original figure and CSV
response.

Plot controls
-------------

Use the mouse wheel or **+** and **−** to zoom. Drag a Cartesian chart
to pan, hover to inspect samples, and click a legend entry to hide or
restore its series. Double-click to reset the view. Style changes apply
to the displayed result without running the solver again. Changes to
physical inputs and projection require **Run**.

On a near-field map, select **Profile** and click a point to display the
horizontal and vertical cuts through its nearest sampled grid point. Both
curves use the existing field samples. Select **Profile** again to resume
panning.

Choose **SVG** for editable axes and curves or **PNG** for a double-resolution
image. Heatmaps and 3D surfaces are embedded as raster layers in SVG.
Use **CSV** to retain the numerical samples.

Example gallery
---------------

Open **Examples** to filter simulations by workspace or topic. Search by
material, title or parameter value. Expand **Parameters** to inspect a setup
before opening it. Each card opens a versioned simulation that runs once
and remains editable. Copy the gallery URL to share a filtered selection.

The gallery uses precomputed previews. Ensemble curves are scaled to their
individual peaks. Open the example to inspect the full distribution and
absolute values. After changing a setup in ``gui/examples.py``, regenerate
the gallery images from the checkout with
``python -m tools.generate_example_previews``.
