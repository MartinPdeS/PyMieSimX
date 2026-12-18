# Repository Coverage

[Full report](https://htmlpreview.github.io/?https://github.com/MartinPdeS/PyMieSimX/blob/python-coverage-comment-action-data/htmlcov/index.html)

| Name                                 |    Stmts |     Miss |   Branch |   BrPart |      Cover |   Missing |
|------------------------------------- | -------: | -------: | -------: | -------: | ---------: | --------: |
| PyMieSimX/gui/admin.py               |      152 |        0 |       38 |        1 |     99.47% |  97-\>104 |
| PyMieSimX/gui/calculator\_service.py |      133 |        0 |       50 |        1 |     99.45% | 104-\>124 |
| PyMieSimX/gui/calculators.py         |       45 |        2 |       14 |        2 |     93.22% |  164, 166 |
| PyMieSimX/gui/computation.py         |      671 |      140 |      240 |       41 |     77.28% |70, 110-112, 134, 141, 147-191, 195-\>194, 254-255, 260-261, 273, 344-346, 376, 414-416, 443-444, 457-466, 521-522, 526, 546-547, 551, 570-\>573, 581-582, 694-695, 704-705, 718-\>724, 746, 759-760, 774, 780-781, 790-793, 828-847, 868-869, 878-879, 969-\>971, 971-\>973, 998-1000, 1014-\>1016, 1073-\>1080, 1099-\>1101, 1108-1109, 1112, 1128-1140, 1147-1149, 1161-1166, 1183-1184, 1197, 1207-1224, 1230, 1233, 1256-1259 |
| PyMieSimX/gui/guided.py              |      178 |        2 |       68 |        3 |     97.97% |109, 146-\>148, 200 |
| PyMieSimX/gui/interface.py           |       67 |       24 |       14 |        2 |     55.56% |33-34, 67, 71-90, 97, 100-102, 110 |
| PyMieSimX/gui/jobs.py                |       96 |       13 |       14 |        3 |     85.45% |66, 85, 103-110, 120-121, 133 |
| PyMieSimX/gui/material\_browser.py   |       25 |        3 |       12 |        3 |     83.78% |26, 28, 41 |
| PyMieSimX/gui/material\_catalog.py   |       68 |       17 |       20 |        4 |     69.32% |77-78, 87-88, 95, 99, 101, 117, 126-127, 133-139 |
| PyMieSimX/gui/models.py              |        9 |        1 |        0 |        0 |     88.89% |        48 |
| PyMieSimX/gui/parsing.py             |      106 |       26 |       64 |       16 |     70.59% |23, 26-28, 31, 45, 50, 58, 69, 72-74, 84, 87, 93-95, 105, 118-123, 137, 148, 153, 159 |
| PyMieSimX/gui/plotting.py            |        2 |        2 |        0 |        0 |      0.00% |      5-19 |
| PyMieSimX/gui/population\_service.py |      137 |        5 |       58 |        5 |     94.87% |106, 120, 128, 137, 148 |
| PyMieSimX/gui/sharing.py             |      130 |       16 |       82 |       14 |     85.85% |51-52, 61, 68, 70, 72, 80, 82, 85, 108, 112, 123, 128, 131, 136, 148 |
| PyMieSimX/gui/site.py                |       96 |        8 |       22 |        4 |     89.83% |37-\>39, 94, 111-113, 127, 131-132, 154 |
| PyMieSimX/gui/usage\_metrics.py      |      120 |       47 |       20 |        5 |     58.57% |37, 60-63, 84-91, 121-136, 159-161, 172, 197-198, 207-210, 214-215, 227-239, 243-265 |
| PyMieSimX/gui/validation.py          |        2 |        2 |        0 |        0 |      0.00% |      5-19 |
| PyMieSimX/gui/visit\_location.py     |       44 |        5 |       12 |        3 |     85.71% |34, 50, 56, 61-62 |
| PyMieSimX/gui/workspace\_api.py      |       99 |        6 |       30 |        3 |     93.02% |38, 96, 106, 144, 146, 150 |
| **TOTAL**                            | **2410** |  **319** |  **820** |  **110** | **84.98%** |           |

14 files skipped due to complete coverage.


## Setup coverage badge

Below are examples of the badges you can use in your main branch `README` file.

### Direct image

[![Coverage badge](https://raw.githubusercontent.com/MartinPdeS/PyMieSimX/python-coverage-comment-action-data/badge.svg)](https://htmlpreview.github.io/?https://github.com/MartinPdeS/PyMieSimX/blob/python-coverage-comment-action-data/htmlcov/index.html)

This is the one to use if your repository is private or if you don't want to customize anything.

### [Shields.io](https://shields.io) Json Endpoint

[![Coverage badge](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/MartinPdeS/PyMieSimX/python-coverage-comment-action-data/endpoint.json)](https://htmlpreview.github.io/?https://github.com/MartinPdeS/PyMieSimX/blob/python-coverage-comment-action-data/htmlcov/index.html)

Using this one will allow you to [customize](https://shields.io/endpoint) the look of your badge.
It won't work with private repositories. It won't be refreshed more than once per five minutes.

### [Shields.io](https://shields.io) Dynamic Badge

[![Coverage badge](https://img.shields.io/badge/dynamic/json?color=brightgreen&label=coverage&query=%24.message&url=https%3A%2F%2Fraw.githubusercontent.com%2FMartinPdeS%2FPyMieSimX%2Fpython-coverage-comment-action-data%2Fendpoint.json)](https://htmlpreview.github.io/?https://github.com/MartinPdeS/PyMieSimX/blob/python-coverage-comment-action-data/htmlcov/index.html)

This one will always be the same color. It won't work for private repos. I'm not even sure why we included it.

## What is that?

This branch is part of the
[python-coverage-comment-action](https://github.com/marketplace/actions/python-coverage-comment)
GitHub Action. All the files in this branch are automatically generated and may be
overwritten at any moment.