PyMieSimX
=========

.. image:: https://raw.githubusercontent.com/MartinPdeS/PyMieSimX/HEAD/docs/images/logo-light.svg#gh-light-mode-only
   :alt: PyMieSimX logo
   :width: 100%

.. image:: https://raw.githubusercontent.com/MartinPdeS/PyMieSimX/HEAD/docs/images/logo-dark.svg#gh-dark-mode-only
   :alt: PyMieSimX logo
   :width: 100%

Free online Mie scattering calculator for single particles, parameter sweeps and dilute populations.

|mps-pypi| |mps-downloads| |mps-pypi-release|

|mps-conda| |mps-conda-downloads| |mps-conda-release|

|mps-demo|

`Open the free online Mie scattering calculator <https://pymiesim.onrender.com/>`__. No installation is required.

Try the `interactive scattering tutorials <https://martinpdes.github.io/PyMieSimX/docs/latest/tutorials.html>`__
on the Rayleigh limit, resonances and detector collection.

Explore how particle size, composition, and illumination change scattering with
`PyMieSim <https://github.com/MartinPdeS/PyMieSim>`_. Open a setup from the
**Examples** page, adjust its inputs, and select **Run**.

* **Single Scatterer** shows the angular scattering, polarization, and fields of one particle.
* **Parameter Scan** sweeps source, scatterer, or detector parameters and compares the resulting measures.
* **Ensemble Optics** averages optical properties over a dilute population of spheres with a chosen size distribution and concentration.

Export results as CSV or copy a link to share the setup.
Opening a shared link reruns it with the receiving installation's solver and material data.

To run locally after installation, launch ``pymiesimx``. The first launch downloads
PyOptik's refractive-index catalogue.

|mps-docs| |mps-python|

.. figure:: https://raw.githubusercontent.com/MartinPdeS/PyMieSimX/HEAD/docs/source/_static/app-screenshot.png

   PyMieSimX home page with the Single Scatterer and Parameter Scan workspaces.

Installation
------------

Requires Python ``>=3.11``.

**PyPI**

.. code-block:: bash

   python -m pip install PyMieSimX

**Conda · martinpdes channel**

.. code-block:: bash

   conda install -c martinpdes pymiesimx

Calculate scattering efficiency in Python
-----------------------------------------

Compute the scattering efficiency of a 500 nm sphere at a wavelength of 650 nm.
With these inputs, the dimensionless scattering efficiency is approximately 1.629.

.. code-block:: python

   from PyMieSimX import run_experiment

   result = run_experiment(
       source_type="GaussianSet",
       source_values={
           "wavelength": "650",
           "polarization": "0",
           "optical_power": "1e-3",
           "numerical_aperture": "0.2",
       },
       scatterer_type="SphereSet",
       scatterer_values={"diameter": "500", "material": "1.4", "medium": "1.0"},
       detector_type="None",
       detector_values={},
       measure="Qsca",
   )
   print(result["rows"][0]["Qsca"])

`View the example source <https://github.com/MartinPdeS/PyMieSimX/blob/HEAD/docs/examples/sphere_efficiency.py>`__.

Documentation
-------------

Use the `PyMieSimX documentation <https://martinpdes.github.io/PyMieSimX/>`__ to work through
examples and look up the inputs and return values of individual functions.

Citation
--------

Cite `PyMieSimX <https://github.com/MartinPdeS/PyMieSimX/blob/HEAD/CITATION.cff>`__ as the interface
and the `PyMieSim article <https://doi.org/10.1364/OPTCON.473102>`__ for the solver.
Report both versions and save the simulation link alongside the exported data.

Contributing
------------

|mps-ci| |mps-coverage|

For an editable source installation:

.. code-block:: bash

   git clone https://github.com/MartinPdeS/PyMieSimX.git
   cd PyMieSimX
   python -m pip install -e .

For development setup, tests, and pull requests, see the `contributing guide <https://github.com/MartinPdeS/PyMieSimX/blob/HEAD/CONTRIBUTING.md>`__.

Contact
-------

For questions, contact `Martin Poinsinet de Sivry-Houle <mailto:martin.poinsinet.de.sivry@gmail.com?subject=PyMieSimX>`__.

License
-------

PyMieSimX is licensed under `MIT <https://github.com/MartinPdeS/PyMieSimX/blob/HEAD/LICENSE>`__.

.. |mps-python| image:: https://img.shields.io/pypi/pyversions/pymiesimx.svg?style=flat&labelColor=282D35&logoColor=white&label=Python&logo=python&color=505E70
   :height: 22px
   :alt: Supported Python versions
   :target: https://pypi.org/project/pymiesimx/

.. |mps-pypi| image:: https://img.shields.io/pypi/v/pymiesimx.svg?style=flat&labelColor=282D35&logoColor=white&label=PyPI&logo=pypi&color=23679C
   :width: 110px
   :height: 22px
   :alt: PyPI version
   :target: https://pypi.org/project/pymiesimx/

.. |mps-downloads| image:: https://img.shields.io/badge/dynamic/xml?url=https%3A%2F%2Fpepy.tech%2Fbadge%2Fpymiesimx&query=%28%2F%2F%2A%5Blocal-name%28%29%3D%27text%27%5D%29%5Blast%28%29%5D%2Ftext%28%29&style=flat&labelColor=282D35&logoColor=white&label=Total+downloads&logo=simpleanalytics&color=23679C
   :width: 165px
   :height: 22px
   :alt: Total PyPI downloads
   :target: https://pepy.tech/projects/pymiesimx

.. |mps-pypi-release| image:: https://img.shields.io/badge/dynamic/xml?url=https%3A%2F%2Fpypi.org%2Frss%2Fproject%2Fpymiesimx%2Freleases.xml&query=substring%28%2Frss%2Fchannel%2Fitem%5B1%5D%2FpubDate%2C+6%2C+11%29&style=flat&labelColor=282D35&logoColor=white&label=Released&logo=pypi&color=23679C
   :width: 167px
   :height: 22px
   :alt: Latest PyPI release date
   :target: https://pypi.org/project/pymiesimx/#history

.. |mps-demo| image:: https://img.shields.io/badge/Launch-PyMieSimX-282D35?style=flat&labelColor=282D35&logoColor=white&label=Launch&logo=rocket&color=505E70
   :height: 22px
   :alt: Launch PyMieSimX
   :target: https://pymiesim.onrender.com/

.. |mps-docs| image:: https://img.shields.io/github/actions/workflow/status/MartinPdeS/PyMieSimX/deploy_documentation.yml?style=flat&labelColor=282D35&logoColor=white&label=Docs&logo=readthedocs
   :height: 22px
   :alt: Documentation
   :target: https://martinpdes.github.io/PyMieSimX/

.. |mps-ci| image:: https://img.shields.io/github/actions/workflow/status/MartinPdeS/PyMieSimX/tests.yml?style=flat&labelColor=282D35&logoColor=white&label=Tests&logo=githubactions
   :height: 22px
   :alt: Tests
   :target: https://github.com/MartinPdeS/PyMieSimX/actions/workflows/tests.yml

.. |mps-coverage| image:: https://img.shields.io/badge/dynamic/xml?url=https%3A%2F%2Fraw.githubusercontent.com%2FMartinPdeS%2FPyMieSimX%2Fpython-coverage-comment-action-data%2Fbadge.svg&query=%28%2F%2F%2A%5Blocal-name%28%29%3D%27text%27%5D%29%5Blast%28%29%5D%2Ftext%28%29&style=flat&labelColor=282D35&logoColor=white&label=Coverage&logo=codecov&color=505E70
   :height: 22px
   :alt: Test coverage
   :target: https://htmlpreview.github.io/?https://github.com/MartinPdeS/PyMieSimX/blob/python-coverage-comment-action-data/htmlcov/index.html

.. |mps-conda| image:: https://img.shields.io/conda/vn/martinpdes/pymiesimx?style=flat&labelColor=282D35&logoColor=white&label=Conda&logo=anaconda&color=286A50
   :width: 110px
   :height: 22px
   :alt: Conda version
   :target: https://anaconda.org/martinpdes/pymiesimx

.. |mps-conda-downloads| image:: https://img.shields.io/conda/dn/martinpdes/pymiesimx?style=flat&labelColor=282D35&logoColor=white&label=Total+downloads&logo=simpleanalytics&color=286A50
   :width: 165px
   :height: 22px
   :alt: Total Conda downloads
   :target: https://anaconda.org/martinpdes/pymiesimx

.. |mps-conda-release| image:: https://img.shields.io/badge/dynamic/xml?url=https%3A%2F%2Fanaconda.org%2Fmartinpdes%2Fpymiesimx%2Fbadges%2Flatest_release_date.svg&query=%28%2F%2F%2A%5Blocal-name%28%29%3D%27text%27%5D%29%5Blast%28%29%5D%2Ftext%28%29&style=flat&labelColor=282D35&logoColor=white&label=Released&logo=anaconda&color=286A50
   :width: 167px
   :height: 22px
   :alt: Latest Conda release date
   :target: https://anaconda.org/martinpdes/pymiesimx
