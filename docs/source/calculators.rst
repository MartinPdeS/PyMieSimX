Online optical calculators
==========================

Choose **Simulations** in the sidebar to configure your own experiment, scan or ensemble.
Choose **Guided simulations** to explore one scattering question.
Each page runs a default example. Open a setup card to edit inputs.
Enter absolute refractive indices and lengths in nanometres. Press **Run** to update the plot,
headline values, Python example and downloads together.

Reading a comparison
--------------------

Choose a preset to start a fresh experiment with the other inputs at their
defaults. The first trace shows your run. The control changes one setting
and holds the rest fixed. Rayleigh scattering instead compares two models
for the same spheres. Select a legend entry to hide or restore a curve.

Open **Explore** to see a second plot calculated from the same samples.
For example, try **Invisible shell** in Core-shell scattering. The cross
section stays constant. The efficiency falls as the projected area grows.
Use **Predict** to check your explanation before trying another preset.

Guided experiments
------------------

* `Mie scattering <https://pymiesim.onrender.com/mie-scattering-calculator>`__
  compares extinction, absorption and scattering for one sphere. Set the
  extinction coefficient to zero to model a lossless particle.
* `Rayleigh scattering <https://pymiesim.onrender.com/rayleigh-scattering>`__
  compares the dipole approximation and Mie theory over 421 diameters.
  The default scan spans 10 to 850 nm. Shading highlights the gap between the curves.
  The first 5% crossing is a sampled estimate.
* `Core-shell scattering <https://pymiesim.onrender.com/core-shell-scattering>`__
  varies radial thickness with the core diameter held fixed.
* `Phase function <https://pymiesim.onrender.com/phase-function>`__
  displays two rotatable 3D surfaces. Radius shows intensity relative to each
  peak, and color shows intensity on a shared scale. **Explore** shows their
  angular difference. The CSV retains azimuth and elevation in degrees in
  the x and y columns respectively.
* `Scattering efficiency <https://pymiesim.onrender.com/scattering-efficiency>`__
  scans diameter or wavelength up to the value entered for that variable.
* `Particle size distribution <https://pymiesim.onrender.com/particle-size-distribution>`__
  shows discrete quadrature weights for a lognormal number distribution
  and reports mean properties in the independent-scattering approximation.
* `Detector collection <https://pymiesim.onrender.com/detector-collection>`__
  scans detector NA at a chosen offset. Source power is entered in mW.

Reusing a calculation
---------------------

Open the arrow beside **Run** to share, export or reset.
**Share link** opens the last calculated inputs in a new URL. Use the
clipboard icon to copy it. Parameter values are visible in the URL.
**Reset** reopens the original defaults. **Export CSV** saves your results.
**Control CSV** saves the comparison when a second simulation was run.
The Rayleigh export includes both models and their relative error. Expand **Equivalent Python code** to reproduce the last run
with PyMieSim, NumPy and Matplotlib. The script runs without PyMieSim-Studio.

The link below the plot names the simulation workspace that will receive your inputs,
for example **Open in Parameter Scan**. The destination reruns the model
and uses the workspace's native units and plots. For example, the
Rayleigh calculator hands off the Mie efficiency sweep, and the detector
workspace reports watts. See :doc:`sharing` and :doc:`tutorials`.
