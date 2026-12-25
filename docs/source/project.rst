Project
=======

Find guidance for sharing simulations and contributing to PyMieSim-Studio.

.. toctree::
   :maxdepth: 2

   contributing

Citing PyMieSim-Studio
----------------------

Cite PyMieSim-Studio as the interface and record both software versions. Keep the
exported CSV and :doc:`shared setup <sharing>` with your analysis.
Use :download:`the software citation file <../../CITATION.cff>` for release
metadata. Cite the `PyMieSim article <https://doi.org/10.1364/OPTCON.473102>`__
for the underlying scattering library. The article DOI identifies the paper
and should be kept separate from software version identifiers.

.. code-block:: bibtex

   @article{Poinsinet2023PyMieSim,
     author = {Poinsinet de Sivry-Houle, Martin and Godbout, Nicolas and Boudoux, Caroline},
     title = {{PyMieSim}: an open-source library for fast and flexible far-field Mie scattering simulations},
     journal = {Optics Continuum},
     volume = {2},
     number = {3},
     pages = {520--534},
     year = {2023},
     doi = {10.1364/OPTCON.473102}
   }

Server-side usage metrics
-------------------------

Studio can share a PostgreSQL metrics database with RosettaX. Configure
the Render service with::

    PYMIESIMX_USAGE_METRICS_BACKEND=postgres
    DATABASE_URL=<the shared PostgreSQL URL>

PyMieSim-Studio writes namespaced counters to the shared ``metrics_counters`` table:
``pymiesimx_home_page_visit_count``, ``pymiesimx_experiment_run_count``, and
``pymiesimx_single_run_count``. Metrics are collected only when the PostgreSQL
backend is explicitly configured and available. Local installations do not
persist usage counters.

To show a small **Webapp visits** box in the homepage's top card, set this
environment variable on the Render service and redeploy::

    SHOW_METRIC=true

The box is hidden by default and requires the PostgreSQL configuration above.
It shows the total home-page visit count, including repeat visits, rather than
unique visitors. If the database is unavailable, the box stays hidden.

Administration page
-------------------

Detailed usage counters are shown on the hidden, token-protected administration
page. Configure a server-side token with::

    PYMIESIMX_ADMIN_TOKEN=<a long random value>

Then open ``/admin`` and enter the token on the sign-in page. A successful
sign-in grants access for 30 minutes. The page is intentionally absent
from the public sidebar and refreshes its counters every 30 seconds.

Recent activity shows the UTC time, approximate location, public IP address,
and page for the latest 200 visits. Select **View details** for the network
organization and browser user agent. Traffic charts and unique visitor counts
use these retained visits, with unique visitors counted by distinct public IP
address. Earlier records without connection details display ``N/A``.

The visit history stores the public IP address, approximate location, network
organization, and browser user agent for requests with a resolvable public IP
address. PyMieSim-Studio sends the public IP address to IPinfo to look up the city,
region, country, and network organization, and caches the result in server
memory. The history is shared between workers when PostgreSQL is configured
and is otherwise held in the current process's memory.

On Render, optionally set ``PYMIESIMX_IPINFO_TOKEN`` to use your IPinfo
account and redeploy. The lookup also runs without a token.

Behind a reverse proxy, set ``PYMIESIMX_TRUSTED_PROXY_COUNT`` to the number
of trusted proxies that append addresses to ``X-Forwarded-For``. The
default is one on Render and zero for direct connections.

Docker Compose
--------------

From the checkout, run ``docker compose up --build`` and open
``http://localhost:8050``. Set ``PYMIESIMX_PORT=8051`` to run alongside
RosettaX on port 8050. To enable the admin page, export
``PYMIESIMX_ADMIN_TOKEN`` before starting Compose.

Compose forwards ``PYMIESIMX_IPINFO_TOKEN`` when set.
