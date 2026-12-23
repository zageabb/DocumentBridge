# User manual

## Make a thumbnail

1. Import `thumbnail` from `documentbridge`.
2. Give it the path to a local file.
3. Set `width` to the maximum width in pixels (1 to 2048).
4. Set `output` to a new file path, or omit it to get the PNG bytes.

The maximum height is 2048 pixels. The library keeps the aspect ratio. It does not make a raster image larger. It can make a PDF page larger. For a GIF or TIFF, it uses only the first frame. For a JPEG, it uses the EXIF orientation. It removes source image metadata from the PNG. Colour management parity is not guaranteed.

The source file must be a regular file, not larger than 32 MiB. The maximum raster image size is 16 million pixels. Use a private output directory. An output error during a write can leave an incomplete file; inspect and remove that file before a new attempt.

## Detection

The detector uses PDF and supported raster signatures before filename hints. It checks ZIP member names for Word, Excel and PowerPoint packages; this is not package validation and does not distinguish XLSM from XLSX. The detector checks the small OpenDocument mimetype member. Legacy compound files use DOC, XLS, PPT or MSG extension hints when the OLE signature is present. Other compound files are identified as OLE. A hint does not verify the subtype. Text and other known extensions are hints only. It does not open macros or execute document content.

## Errors

Catch `DocumentError` and inspect its `code`.

| Code | Action |
|---|---|
| input_unavailable / not_regular_file / empty_input | Select a readable, non-empty regular file. |
| input_too_large / image_too_large / container_too_large | Use a smaller file. |
| unsupported_format | Use a supported format from the format tables. |
| invalid_document / invalid_dimensions / empty_document | Check the file in a trusted viewer. |
| password_required | Use an authorised, unlocked copy. |
| invalid_width | Set an integer from 1 to 2048. |
| output_exists | Select a new output path. |
| output_unavailable / output_write_failed | Check the output directory and available space. |
| unsupported_diagram | Use the documented diagram syntax, or export a PNG or PDF from a trusted renderer. |
| diagram_too_large | Reduce the diagram size or number of elements. |
| render_timeout | Use a smaller document or simpler graph before a new attempt. |
| unsupported_encoding | Save RTF as Windows-1252 or Unicode RTF. |
| dependency_unavailable | Use an approved environment with the necessary adapter dependencies. |
| invalid_batch / batch_too_large | Supply an iterable of at most 1000 document paths. |
| invalid_source | Supply a non-empty string or Path for this item. |
| invalid_registry | Supply a Registry instance or omit the registry. |
| output_conflicts_source | Select a different output directory or source list. |
| render_failed | Check the file and adapter in an isolated environment. |
| duplicate_or_invalid_format | Use a unique registry format name. |

OCR, caches and a command-line interface are not implemented in this release.

## Office previews

Office results have `content_preview` fidelity. They do not show exact pages. The maximum preview canvas is 1100 by 1400 pixels. The library reduces the image to the requested maximum width if necessary.

| File | Preview | Limits |
|---|---|---|
| DOCX | Initial paragraphs, simple tables and embedded raster pictures | Stops at the first explicit page break or canvas limit. Does not reproduce Word pagination, headers, footers, complex layout or fonts. |
| XLSX | First visible worksheet, A1:H18 | Uses saved cell values and basic solid RGB fills. Does not calculate formulas, use print settings or show charts. Unsaved formula results can be blank. |
| PPTX | First slide | Uses position, simple text, solid RGB fills and raster pictures. Does not reproduce rotations, groups, themes, charts or all shapes. |

Legacy DOC, XLS and PPT have separate text-preview adapters; see the extended formats section. The detector can identify an XLSM package as XLSX; macro-specific support is not tested. No macros run. No external links are loaded. Use PDF for a more accurate preview of an Office page.

## Text previews

Text results have `content_preview` fidelity. The library draws one page on a canvas of 850 by 1100 pixels. It reduces the image to the requested maximum width. It does not make a browser screenshot.

| File | Preview |
|---|---|
| MD, MARKDOWN | Basic headings, lists, quotes, code fences and link labels. Tables and raw HTML are shown as text. |
| HTML, HTM | Text from basic HTML elements. No source CSS, images, active content or browser layout. |
| TXT, LOG | Initial plain text. |
| CSV, TSV | First 18 rows and up to 8 columns as delimited text. Cell text is limited to 120 characters. No formula evaluation. |
| JSON | Indented source for small valid files (up to 8192 characters); otherwise, literal source. |
| XML, YAML, YML | Literal source. No XML or YAML parsing. |
| PY, JS, SQL, SH, TEX | Literal source. No code execution or TeX compilation. |

Use UTF-8 (with or without a byte order mark) or UTF-16 with a byte order mark. Other encodings and binary control characters in the preview prefix return `invalid_document`. The renderer uses only the initial 128 KiB of input and limits line previews to 512 lines of 1024 characters. It stops at the first canvas limit. Content beyond these limits is not shown or validated. Complex layout, exact fonts, full Markdown syntax and exact browser appearance are not provided.

## Diagram previews

Diagram thumbnails have `content_preview` fidelity. The file limit for diagrams is 128 KiB. Use UTF-8 with or without a byte order mark. The graph limit is 64 nodes and 128 edges. The local `dot` program is necessary for DOT and Mermaid. Its render time limit is 10 seconds.

| Format | Supported subset |
|---|---|
| SVG | Basic shapes, paths, text, groups, named or hex colours, approved transforms and simple attributes. Requires the SVG namespace and positive width/height or viewBox. Maximum 512 elements and nesting depth 24. |
| DOT, GV, GRAPHVIZ | Graph or digraph, simple identifiers, individual edges, rankdir, plain labels and approved node shapes. No HTML labels, attributes other than those specified, chains or subgraphs. |
| MMD, MERMAID | Basic graph/flowchart with TD, TB, BT, LR or RL direction, one node or one directed edge per line, box/round/diamond nodes and optional edge labels. |

Example Mermaid input:

```mermaid
flowchart TD
    A[Start] --> B{Check}
    B -->|Yes| C[Done]
```

Example DOT input:

```dot
digraph Example {
    rankdir=LR;
    A [label="Start", shape=box];
    A -> B [label="Next"];
}
```

Mermaid uses Graphviz layout. It does not use the native Mermaid engine. Sequence, class and other diagram types, style directives, chained edges and subgraphs are not supported. SVG scripts, images, external resources, user CSS, filters, gradients, and unknown attributes are not supported. Export a PNG or PDF from a trusted application for these cases. The adapter returns an error for unsupported syntax instead of silently dropping it.

## Extended formats

All results have `content_preview` fidelity. The source size limit for these formats is 8 MiB. The OpenDocument XML member limit is 4 MiB. The rendered first canvas is 850 by 1100 pixels.

| Format | Preview and limits |
|---|---|
| ODT | Initial paragraphs and headings. No exact pagination, images or styles. |
| ODS | First sheet, up to 18 rows and 8 columns. Uses saved display text or values. Does not calculate formulas. |
| ODP | Text of the first slide. No position, images or slide theme. |
| RTF | Restricted Windows-1252 and Unicode text extraction. Stops at the first explicit page break. No embedded objects or formatting. |
| EML | Subject, sender, recipient, date and preferred plain-text body. HTML body uses controlled text extraction. No attachments or external fetches. |
| XLS | First visible sheet, up to 18 rows and 8 columns. Uses saved values. |
| DOC | Initial text from antiword. Requires the `antiword` executable and its UTF-8 mapping. |
| PPT | Initial text from catppt. Requires the `catppt` executable. This is not an exact slide render. |
| MSG | Subject, sender, recipient and root plain-text body properties. Requires olefile. Does not decode compressed RTF, HTML-only bodies or attachments. |

DOC and PPT conversion is limited to compound documents on a POSIX system with the appropriate installed converter. Output is limited to 128 KiB and the converter has a ten-second timeout. Real DOC/PPT samples and MSG support in the pinned image require acceptance. The parser does not verify all subtype details, and older non-compound DOC/PPT files are not supported. Use PDF export for more accurate page or slide images.

## Process a batch

1. Create a private output directory.
2. Import `thumbnail_batch` from `documentbridge`.
3. Give it a list or iterable of up to 1000 local paths, an existing `output_dir`, and a maximum `width`.
4. Check `result.succeeded`, `result.failed` and each item in `result.items`.

The batch processes one item at a time. The order matches the input order. The output name is a six-digit index, a hyphen, up to 96 safe ASCII characters from the source basename, and `.png`. For example, `report.pdf` at index one becomes `000001-report.pdf.png`. Duplicate source names or repeated inputs get separate output names. An existing file is not overwritten. On a second run in the same directory, existing outputs return `output_exists`. The cache is not included in this phase.

Each item has `index`, `source`, `output_path`, `state` (`passed` or `failed`), `format`, `width`, `height`, `fidelity`, `page` and `error_code`. Failed items can have a proposed output path; this does not mean that the file exists or is valid. If a write fails, a partial output can remain. Inspect it before a new attempt. Invalid source values have a null source and output path. Global errors raise `DocumentError`; individual errors appear in the result. Memory exhaustion and interrupts are not recovered. The batch does not retain image bytes. Call `result.as_dict()` to get JSON-compatible metadata. Store this metadata only in a private location because it contains local paths.
