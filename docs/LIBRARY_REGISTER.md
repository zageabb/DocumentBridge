# Library register

| Library | Purpose | Local test version | Licence |
|---|---|---|---|
| PyMuPDF | PDF renderer | 1.26.6 | Installed metadata: AGPL-3.0 or Artifex commercial licence |
| Pillow | Raster renderer | 13.0.0 | Installed metadata: MIT-CMU |
| python-docx | Word content parser | 1.2.0 | Installed metadata: MIT |
| openpyxl | Excel content parser | 3.1.5 | Installed metadata: MIT |
| python-pptx | PowerPoint content parser | 1.0.2 | Installed metadata: MIT |
| Graphviz (`dot` executable) | Controlled DOT and basic Mermaid graph layout | 2.42.4 | Local Debian package copyright: EPL-1.0 for main sources; component licences also listed |
| xlrd | Legacy XLS saved values | 2.0.1 | Installed metadata: BSD |
| olefile | Selected MSG compound streams | Not installed locally | Verify exact image version and licence before release |
| antiword | Legacy DOC text conversion | Not installed locally | Verify exact image package licence before release |
| catppt | Legacy PPT text conversion | Not installed locally | Verify executable, version and licence before release |

The project depends on these libraries; it does not include their source or binaries. The existing approved CI image pins the CI environment by image digest. The package metadata gives compatible version ranges, not a reproducible runtime lock. Obtain the exact image package versions and review licence obligations and security updates before release. The owner must select the project licence; this candidate makes no separate licence grant. No commercial licence is assumed. Use separate dependency adapters to permit replacement.

Graphviz is an existing system executable in the approved image, not a new Python package. Record the actual image version and review its component licences before distribution. No Graphviz binaries or Mermaid source code are included in this repository.

The CI image contains xlrd, extract_msg and antiword from the earlier inventory. Olefile is expected as an extract_msg dependency; verify it explicitly. Catppt availability is not yet verified. Do not install packages during CI or claim converter acceptance without real fixture evidence.
