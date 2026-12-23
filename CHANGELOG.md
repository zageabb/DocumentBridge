# Change log

## 0.1.0 — candidate
- Add format detection, adapter registration, PDF and raster thumbnail creation.
- Add source limits, non-overwrite output and synthetic regression tests.
- Add developer and user instructions. CI and owner acceptance pending.

## Phase 1E — candidate
- Add approximate DOCX, XLSX and PPTX thumbnails with `content_preview` fidelity.
- Add bounded Office package checks and 14 synthetic regression tests.
- Update the manual, architecture and acceptance instructions.

## Phase 1F — candidate
- Add Markdown, HTML, TXT, LOG, CSV, TSV, JSON, XML, YAML and source-code thumbnails.
- Add bounded decoding, controlled text rendering and 15 synthetic tests.
- Update the manual and acceptance instructions. No new dependencies.

## Phase 1G — candidate
- Add restricted SVG, DOT and Mermaid flowchart previews.
- Add bounded parsing, safe graph generation, a render timeout and 16 synthetic tests.
- Update format support, licence evidence, manual and acceptance instructions.

## Phase 1H — candidate
- Add OpenDocument, RTF, EML, XLS, DOC, PPT and MSG content preview adapters.
- Add bounded ODF detection and OLE subtype extension hints.
- Add 18 synthetic and converter-boundary tests. Real DOC/PPT converter and MSG image acceptance remain open.

## Phase 2A — candidate
- Add bounded sequential batch rendering and immutable per-item results.
- Add repeatable indexed names, no-overwrite behavior and JSON-compatible metadata.
- Add 18 batch regression tests and update documentation.
