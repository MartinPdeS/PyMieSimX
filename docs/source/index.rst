PyMieSim-Studio
===============

.. image:: ../images/logo-light.svg
   :alt: PyMieSim-Studio
   :align: center
   :width: 520px
   :class: only-light

.. image:: ../images/logo-dark.svg
   :alt: PyMieSim-Studio
   :align: center
   :width: 520px
   :class: only-dark

Explore light scattering in your browser or use the Python API in a notebook.
PyMieSim calculates the optical response and PyOptik supplies the material data.

.. container:: studio-actions

   .. button-link:: https://pymiesim.onrender.com/
      :color: primary

      Launch Studio

   .. button-link:: https://pymiesim.onrender.com/examples
      :color: primary
      :outline:

      Browse examples

.. image:: _static/app-screenshot.png
   :alt: Studio home with Single scatterer, Parameter scan, Ensemble optics and five featured examples
   :target: https://pymiesim.onrender.com/

Choose a workspace
------------------

.. grid:: 1 1 3 3
   :gutter: 2

   .. grid-item-card:: Single scatterer
      :link: https://pymiesim.onrender.com/single
      :class-card: studio-single

      Inspect angular scattering, polarization and near fields around one particle.

   .. grid-item-card:: Parameter scan
      :link: https://pymiesim.onrender.com/experiment
      :class-card: studio-scan

      Sweep wavelength, size or refractive index and compare multiple measures.

   .. grid-item-card:: Ensemble optics
      :link: https://pymiesim.onrender.com/population
      :class-card: studio-ensemble

      Calculate bulk optical properties of a dilute suspension of spheres.

User guide
----------

For a worked example, follow the :doc:`mie-scattering-calculator` guide for a 500 nm sphere.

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
   Calculators <calculators>
   Sphere example <mie-scattering-calculator>
   Tutorials <tutorials>
   how_it_works
   sharing
   Reference <reference>
   Project <project>
