Getting started
===============

Installation
------------

Install the application from PyPI::

   python -m pip install PyMieSimX

PyMieSimX uses PyOptik's material catalogue. Initialize the local catalogue
explicitly when setting up a new environment::

   python -m PyOptik setup --no-progress

Start the dashboard with::

   pymiesimx

The command accepts ``--host``, ``--port``, ``--no-browser``, and ``--debug``.
Run ``pymiesimx --help`` for the complete list.

First workflow
--------------

#. Open **Single scatterer** and configure the source and particle.
#. Choose a named material from PyOptik or enter a complex refractive index.
#. Select **Representation**, **Projection**, and **Angular sampling** in the
   same card. For example, try **Scattering phase function** with **3D radial surface**.
#. Press **Run** to apply your settings. Edits leave the last plot and its CSV
   unchanged until the next run. Use the arrow beside **Run** to export the data.

In **Plot options**, turn on **Axes** to show the 3D axes and enable the grid
control. **Source schematic** shows parallel wavefronts or a Gaussian envelope.
The red arrow indicates propagation along +z and the blue arrow indicates
linear polarization. The schematic uses display coordinates and is excluded
from CSV exports. The Gaussian model uses plane-wave scattering at the beam's
peak irradiance.

For parameter studies, use **Parameter scan** to select the varied quantities
and their ranges. PyMieSimX validates the sweep size before submitting it to a
bounded background worker, so the interface remains responsive while a run is
queued or executing.

Python API
----------

Calculate the scattering efficiency of one sphere without starting the dashboard.

.. literalinclude:: ../examples/sphere_efficiency.py
   :language: python

See :doc:`api` for result-size validation, multiple measures, population
optics, and CSV export helpers.
