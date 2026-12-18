Online Mie scattering calculator for spheres
============================================

Does doubling the particle diameter quadruple the scattered power?
Use the `free online Mie scattering calculator <https://pymiesim.onrender.com/experiment>`__
to test this at a fixed vacuum wavelength of 650 nm. No installation or
material catalogue is needed for these constant refractive indices.

Run a diameter scan
-------------------

#. In **Parameter Scan**, select Gaussian illumination. Enter 650 nm for
   wavelength, 0 degrees for polarization, 0.001 W for optical power and
   0.2 for numerical aperture. This source uses the plane-wave scattering
   pattern at the beam's peak irradiance.
#. Choose a sphere. Enter ``250,500,750`` for diameter in nm, ``1.4`` for
   the particle refractive index and ``1.0`` for the surrounding medium.
#. Select no detector and choose scattering efficiency (``Qsca``).
   Press **Run** and use the arrow beside it to export the data as CSV.

.. list-table::
   :header-rows: 1

   * - Diameter (nm)
     - Scattering efficiency
     - Cross section (µm²)
   * - 250
     - 0.258
     - 0.0127
   * - 500
     - 1.629
     - 0.320
   * - 750
     - 3.210
     - 1.418

Multiply efficiency by the projected area of the sphere to get the cross
section. Doubling diameter from 250 to 500 nm increases that area fourfold
and efficiency about 6.3 times. At the same irradiance the sphere scatters
about **25 times as much power**. A finite detector will also depend on
how the angular distribution changes.

Try ``250:750:101`` for a finer scan. Use :doc:`sharing` to send the
configuration to a colleague. Record the solver version and keep the CSV
alongside the link so that you can compare future runs.

Check the middle point in Python
---------------------------------

.. literalinclude:: ../examples/sphere_efficiency.py
   :language: python

See :doc:`getting_started` for installation and :doc:`api` for other measures.
