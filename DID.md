# Design intent and decisions

## ADR-001 — Local library (2026-12-23)

Owner: project maintainer. Status: candidate.

Use Python adapters with a typed result and registry. Return a PNG in memory. Save only on request. Do not overwrite files. Do not use a document server or an Office rendering engine.

Use PyMuPDF for PDF page rendering and Pillow for raster images. These libraries are available in the approved CI image. Keep them behind adapters. A PDF page render is not a guarantee of identical results across viewers and fonts. An image render can change size, colour mode or orientation.

Prior application code and the shared registry were inspected as reference. The existing document extraction code returns text or reconstructs content; the diagram renderer uses a separate browser engine. No approved published shared thumbnail package was identified. No private source or data is included here. Reassess reuse when a reviewed package is available.

No cache, batch interface, HTTP service or exact Office layout in this increment. Reassess the library licences before release or commercial integration.

## ADR-002 — Modern Office content previews (2026-12-23)

Owner: project maintainer. Status: candidate.

Use python-docx for Word, openpyxl for Excel and python-pptx for PowerPoint. Use Pillow to draw a bounded preview. Do not use LibreOffice, calculate formulas, fetch external content or execute macros. Mark all three results as `content_preview`. Word pagination and Office theme rendering are not available. Excel uses a fixed preview range. Keep the basic PDF and raster adapters unchanged. Check package sizes and XML declarations before the Office parser reads a package.

## ADR-003 — Controlled semantic text previews (2026-12-23)

Owner: project maintainer. Status: candidate.

Use the Python standard library and Pillow. Do not run an HTML browser, load user CSS, or resolve links. Read HTML text from basic block elements. Omit active and embedded content. Recognise a limited Markdown subset. Render XML and YAML as source text without parsing or resolving entities or tags. Use saved literal text for CSV and TSV. For small valid JSON documents, format the text with indentation. Use a fixed first-page canvas and return `content_preview` fidelity. Full browser and Markdown layout is not available. This choice does not add dependencies to the CI image.

## ADR-004 — Restricted diagram previews (2026-12-23)

Owner: project maintainer. Status: candidate.

Use PyMuPDF for a restricted SVG subset. Check elements and attributes, dimensions, depth and size before rendering. Do not permit external resources, stylesheets, scripts or entity declarations. Parse a restricted DOT syntax and generate new DOT with internal node IDs and approved attributes. Use the local Graphviz executable with a time limit and no shell. Use Graphviz for a limited Mermaid flowchart syntax because native Mermaid availability in the pinned image is not verified. Do not claim exact layout parity. Return `content_preview` fidelity. Full native Mermaid and complex SVG support remain future work.

## ADR-005 — Extended document content previews (2026-12-23)

Owner: project maintainer. Status: candidate.

Use bounded ZIP/XML extraction for OpenDocument, a restricted RTF text parser, and the standard-library mail parser. Use xlrd for saved XLS cell values and olefile for root MSG subject, sender, recipient and plain body streams. Do not load attachments or execute source content. Use separate installed legacy converter programs for DOC and PPT. Use a private temporary file, capped subprocess output, a ten-second deadline and no shell. If an executable is absent, return `dependency_unavailable`. No exact legacy page layout is claimed. Use OLE filename hints only; they do not prove a subtype. Verify actual legacy converter and MSG support in the pinned image before acceptance.

## ADR-006 — Bounded sequential batches (2026-12-23)

Owner: project maintainer. Status: candidate.

Use the existing one-document interface in a sequential batch. Limit requests to 1000 items and check global arguments before rendering. Use one registry for the batch. Generate names from the item index and a sanitized basename to separate documents with equal names. Use exclusive output creation and refuse an output that is also a requested source. Do not retain PNG bytes in the batch result. Return immutable metadata and stable individual error codes. A batch continues after a document error, but does not recover from memory exhaustion or an interrupt. No cache, parallel processing or persistent journal yet.
