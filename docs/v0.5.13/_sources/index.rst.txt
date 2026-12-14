PyMieSimX
=========

.. image:: ../images/logo-light.svg
   :alt: PyMieSimX
   :align: center
   :width: 520px
   :class: only-light

.. image:: ../images/logo-dark.svg
   :alt: PyMieSimX
   :align: center
   :width: 520px
   :class: only-dark

`Open the free online Mie scattering calculator <https://pymiesim.onrender.com/>`__ or follow the :doc:`mie-scattering-calculator` example for a 500 nm sphere.

Configure and explore `PyMieSim <https://martinpdes.github.io/PyMieSim/>`_
scattering simulations in the Dash interface, or call the lightweight Python
API from scripts and notebooks.

.. grid:: 1 2 3 3
   :gutter: 2

   .. grid-item-card:: Interactive tutorials
      :link: tutorials
      :link-type: doc

      Test the Rayleigh approximation, find resonances and measure detector collection.

   .. grid-item-card:: Getting started
      :link: getting_started
      :link-type: doc

      Install the package and start exploring simulations.

   .. grid-item-card:: How it works
      :link: how_it_works
      :link-type: doc

      Learn how the interface and calculations fit together.

   .. grid-item-card:: Sharing simulations
      :link: sharing
      :link-type: doc

      Share a simulation setup and export results.

   .. grid-item-card:: Reference
      :link: reference
      :link-type: doc

      Browse the Python API and graphical interface.

   .. grid-item-card:: Project
      :link: project
      :link-type: doc

      Find project and contribution information.

.. toctree::
   :hidden:
   :maxdepth: 2
   :caption: User guide

   getting_started
   calculators
   mie-scattering-calculator
   tutorials
   how_it_works
   sharing
   Reference <reference>
   Project <project>

Key features
------------

* Configure single scatterer, parameter-scan, and ensemble optics studies.
* Explore scattering, absorption, extinction, efficiencies, and angular plots.
* Share a complete simulation setup with a URL and export computed results as
  CSV files.
* Use the same calculations without starting Dash through the Python API.

PyMieSim provides the scientific solver, and PyOptik provides the material
catalogue. The interface handles input validation, plotting, and export.
