# Library register

| Library | Purpose | Local test version | Licence |
|---|---|---|---|
| PyMuPDF | PDF renderer | 1.26.6 | Installed metadata: AGPL-3.0 or Artifex commercial licence |
| Pillow | Raster renderer | 13.0.0 | Installed metadata: MIT-CMU |
| python-docx | Word content parser | 1.2.0 | Installed metadata: MIT |
| openpyxl | Excel content parser | 3.1.5 | Installed metadata: MIT |
| python-pptx | PowerPoint content parser | 1.0.2 | Installed metadata: MIT |

The project depends on these libraries; it does not include their source or binaries. The existing approved CI image pins the CI environment by image digest. The package metadata gives compatible version ranges, not a reproducible runtime lock. Obtain the exact image package versions and review licence obligations and security updates before release. The owner must select the project licence; this candidate makes no separate licence grant. No commercial licence is assumed. Use separate dependency adapters to permit replacement.
