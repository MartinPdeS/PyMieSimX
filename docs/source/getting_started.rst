Getting started
===============

`Launch Studio in your browser <https://pymiesim.onrender.com/>`__ to try a featured example without installing anything.
Choose **Electric field around gold** to see a near-field slice through an 80 nm gold sphere, or
`browse all examples <https://pymiesim.onrender.com/examples>`__.

Local installation
------------------

Install the application from PyPI::

   python -m pip install PyMieSimX

PyMieSim-Studio uses PyOptik's material catalogue. Initialize the local catalogue
explicitly when setting up a new environment::

   python -m PyOptik setup --no-progress

Start Studio with::

   pymiesim-studio

The command accepts ``--host``, ``--port``, ``--no-browser``, and ``--debug``.
Run ``pymiesim-studio --help`` for the complete list.

First workflow
--------------

#. Open **Single scatterer** and configure the source and particle.
#. Choose a named material from PyOptik or enter a complex refractive index.
#. Choose **Phase function** under **Representation** and set **Sampling**.
   In **Plot options**, choose **3D radial surface** as the **Projection**.
#. Press **Run** after changing the setup or projection. These edits leave the last plot visible
   and disable **CSV** until the next run.

For 3D plots, **Grid** controls both floors and **Axes** adds the coordinate
axes to the analysis. **Source overlay** adds parallel wavefronts or a Gaussian
envelope to the analysis. **Color scale** controls the colorbar on surfaces and
heatmaps. Line plots offer **Line width** and **Legend** instead.

The red arrow indicates propagation along +z and the blue arrow indicates
linear polarization. The schematic uses display coordinates and is excluded
from CSV exports. The Gaussian model uses plane-wave scattering at the beam's
peak irradiance.

For parameter studies, use **Parameter scan** to select the varied quantities
and their ranges. Polar projection requires an angular X axis.
For other quantities, Studio displays Cartesian coordinates and explains why
in the status bar. PyMieSim-Studio validates the sweep size before submitting it to a
bounded background worker, so the interface remains responsive while a run is
queued or executing.

Python API
----------

Calculate the scattering efficiency of one sphere without starting Studio.

.. literalinclude:: ../examples/sphere_efficiency.py
   :language: python

See :doc:`api` for result-size validation, multiple measures, population
optics, and CSV export helpers.
