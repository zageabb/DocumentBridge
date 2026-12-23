# DocumentBridge

DocumentBridge makes PNG thumbnails from local files. It does not use LibreOffice or a network connection. Phase 1A–2A provides a Python library. The library does not have a web interface.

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

## Process a list of documents

Create the output directory before the batch. Each document gets a result, including a stable error code if it fails.

```python
from pathlib import Path
from documentbridge import thumbnail_batch

Path("thumbnails").mkdir(exist_ok=True)
report = thumbnail_batch(["report.pdf", "budget.xlsx", "notes.md"],
                         output_dir="thumbnails", width=400)
print(report.succeeded, report.failed)
for item in report.items:
    print(item.source, item.output_path, item.state, item.error_code)
```

Output names use a six-digit item index and a sanitized source basename, with `.png` added. The batch has a maximum of 1000 documents and does not retain PNG bytes in its report. Use `report.as_dict()` for JSON-compatible metadata.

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
