How it works
============

PyMieSim-Studio separates the interactive application from the optical calculations.
Studio sends inputs to the Flask API for validation and normalization before calling
PyMieSim. The browser draws the results directly from numerical samples in
the three simulation workspaces.

The main pieces are:

* **Setup and validation** normalize units, material choices, source settings,
  detector settings, and sweep bounds before a calculation starts.
* **PyMieSim** constructs the scatterer, source, and detector objects and
  computes the requested observables.
* **Background jobs** keep larger parameter scans away from the request thread
  and report queued, running, completed, and failed states to the UI.
* **Result guards** estimate dataframe and serialized payload sizes before a
  run, then check the actual result before it is sent to the browser.
* **Sharing** stores a validated configuration in a URL. Opening a shared URL
  restores the inputs and runs the setup again with the installed dependencies.

Material names are resolved by PyOptik and therefore follow the catalogue
available in the current environment. A direct ``n+ik`` value can be used when
an entry is not available.

Ensemble optics
---------------

The ensemble workflow evaluates a population of homogeneous spherical
particles at one wavelength. It supports monodisperse, truncated Gaussian,
lognormal, and uniform number-based diameter distributions. Cross sections are
averaged over the sampled population; effective anisotropy is weighted by
scattering cross section, and population albedo is the ratio of mean scattering
to mean extinction cross section.

Use dilute-population assumptions: particle interactions, multiple scattering,
and host-medium absorption are outside this model.

Source-model note
-----------------

The Gaussian source exposed by PyMieSim-Studio is not a generalized Lorenz--Mie
theory (GLMT) implementation. It is a convenience object for defining a
Gaussian illumination through its numerical aperture and optical power in
watts. The ``Gaussian`` and ``GaussianSet`` source options should therefore be
interpreted as a practical source parameterization, not as a separate GLMT
solver.
