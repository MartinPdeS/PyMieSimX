Three interactive Mie scattering experiments
=============================================

Move each slider with your mouse or arrow keys to inspect a calculated
sample. The curves use a 650 nm vacuum wavelength, air and lossless spheres.
Each calculator link opens the full scan so you can change the assumptions.
The sliders use the accompanying CSV files and work offline.

When does the Rayleigh approximation break down?
-------------------------------------------------

Suppose an error of 5% is acceptable. For a sphere of index 1.50, how
large can the diameter get before the approximation first misses that target?

.. raw:: html

   <div class="mie-lesson" data-lesson="rayleigh" data-samples="@rayleigh@"></div>

.. include:: ../lessons/rayleigh.inc

For relative index :math:`m` and size parameter :math:`x=\pi d/\lambda`
in air, the electric dipole approximation gives

.. math::

   Q_R = \frac{8}{3} x^4 \left|\frac{m^2-1}{m^2+2}\right|^2.

The plot shows :math:`100 |Q_R-Q_{sca}|/Q_{sca}`. At 196 nm the error is
4.97%. At 198 nm it reaches 5.35%. This brackets the first crossing on a
2 nm grid. The error can decrease again as different contributions cancel.

**Try it.** Tighten the tolerance to 1%. Inspect 98 and 100 nm. Then
double the wavelength in the calculator. With the same index, doubling the
diameter restores the original size parameter and efficiency.

Why can scattering efficiency exceed one?
------------------------------------------

Find the strongest peak for a sphere of index 1.59. Compare the projected
area with the scattering cross section at the peak and on either side.

.. raw:: html

   <div class="mie-lesson" data-lesson="resonances" data-samples="@resonances@"></div>

.. include:: ../lessons/resonances.inc

.. math::

   Q_{sca}=\frac{C_{sca}}{\pi d^2/4}, \qquad P_{sca}=I_{inc} C_{sca}.

At 705 nm diameter the sampled efficiency reaches 4.60. The particle
scatters as much power as the incident wave carries through 1.80 µm²,
although its projected area is only 0.39 µm². The wave extends beyond the
particle outline. Interference in the forward direction accounts for the
power removed from the incident wave. For this lossless model extinction
equals scattering.

**Try it.** Move from the 705 nm peak to the one near 845 nm. Efficiency
falls but cross section grows. Which particle scatters more power at the
same irradiance? As diameter changes, different electric and magnetic
multipoles resonate. Refine the 5 nm spacing before quoting a peak location.

How much scattered light does a detector collect?
--------------------------------------------------

Place an ideal photodiode on the forward axis of a 500 nm sphere of index
1.40. Find the smallest sampled numerical aperture (NA) that collects half
the total scattered power. The direct beam is excluded.

.. raw:: html

   <div class="mie-lesson" data-lesson="collection" data-samples="@collection@"></div>
   <script defer src="_static/lessons.js"></script>

.. include:: ../lessons/collection.inc

In air the cone half-angle is :math:`\theta=\arcsin(\mathrm{NA})`.
The Gaussian plane-wave model uses 1 mW, source NA 0.2 and linear polarization
at zero degrees. It evaluates a plane-wave pattern at the peak irradiance

.. math::

   w=0.61\lambda/\mathrm{NA}_{source}, \quad
   I_0=\frac{2P_0}{\pi w^2}, \quad
   \eta=\frac{P_{det}}{I_0 C_{sca}}.

At detector NA 0.50, the 30° cone captures about 18.5 µW, or 35.7% of
the scattered light. The first sampled value above 50% is 0.63. These
fractions depend on the angular scattering pattern. A real instrument
also has transmission losses, stray light and a finite responsivity.

**Try it.** In the calculator, change the detector phi offset to 90°.
Compare collected power at the same aperture. Keep source NA fixed so
that the incident irradiance stays constant.

Reproduce the experiments
---------------------------

:download:`Download the Python script <../lessons/lessons.py>` and run
``python lessons.py`` in a writable folder with PyMieSimX 0.5.11 and
PyMieSim 6.6.1 installed. It writes all three CSV files and calculator
links beside the script. Existing files of the same names are replaced.
The calculator plots the raw efficiency or detector power. The script
adds the approximation error, areas and normalized collection shown here.

For the scattering model see the
`PyMieSim paper <https://doi.org/10.1364/OPTCON.473102>`__.
For the small-particle limit and multipole expansion see Bohren and
Huffman, `Absorption and Scattering of Light by Small Particles
<https://doi.org/10.1002/9783527618156>`__, chapters 4 and 5.
