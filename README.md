# DocumentBridge

DocumentBridge makes PNG thumbnails from local files. It does not use LibreOffice or a network connection. Phase 1A–1H provides a Python library. The library does not have a web interface.

## Use the library

Install the package and its dependencies in an approved Python environment. Python 3.10 or later is necessary.

```bash
python -m pip install .
```

```python
from documentbridge import detect, thumbnail

kind = detect("report.pdf")
print(kind.format, kind.evidence)

result = thumbnail("report.pdf", width=400, output="report.png")
print(result.width, result.height, result.fidelity)
```

Omit `output` to get PNG bytes in `result.png`. The library does not overwrite an existing file.

| Format | Thumbnail |
|---|---|
| PDF | First page |
| PNG, JPEG, BMP, WebP | Image |
| GIF, TIFF | First frame |
| DOCX | Approximate first-page content |
| XLSX | First visible sheet, cells A1:H18 |
| PPTX | Approximate first-slide content |
| Markdown, HTML | Styled text and basic document structure |
| TXT, LOG | Initial text |
| CSV, TSV | Initial rows and columns |
| JSON, XML, YAML and source code | Initial source text |
| SVG | Restricted vector graphic |
| DOT, GV | Restricted Graphviz graph |
| Mermaid, MMD | Basic flowchart (Graphviz layout) |
| ODT, ODS, ODP | Initial text, first sheet or first slide text |
| RTF, EML | Initial text and mail headers |
| XLS | First visible sheet, cells A1:H18 |
| DOC, PPT | Initial text via installed legacy converters (acceptance pending) |
| MSG | Root plain-text properties (acceptance pending) |
| Other formats | Not available in this release |

The detector can identify some additional file types. Detection does not mean that an adapter is available. See the [user manual](docs/USER_MANUAL.md) for limits and errors.

## Tests and review

Run `python3 -B -m pytest -v -p no:cacheprovider tests` in the approved CI image. The tests also run with `python3 -B -m unittest discover -s tests -v`.

See [development](DEVELOPMENT.md), [design decisions](DID.md), [acceptance](docs/ACCEPTANCE.md), [security](docs/SECURITY.md), and [dependency licences](docs/LIBRARY_REGISTER.md). Do not distribute or deploy this package until the owner approves the applicable dependency licences.
