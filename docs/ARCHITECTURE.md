# Architecture

The caller gives a path and maximum width. The core reads a bounded file, identifies its format, selects a registered adapter, and requests a thumbnail. Each adapter returns PNG bytes, dimensions, source format, fidelity and page number. On request, the core creates a new output file.

```mermaid
flowchart TD
    A[Local file] --> B[Bounded read]
    B --> C[Format detection]
    C --> D[Adapter registry]
    D --> E[PDF adapter]
    D --> F[Raster adapter]
    D --> I[Office content adapters]
    I --> G
    D --> J[Text content adapter]
    J --> G
    D --> K[Diagram adapter]
    K --> G
    D --> L[Extended content adapter]
    L --> G
    E --> G[PNG result]
    F --> G
    G --> H[Optional new output file]
```

Future adapters can register new format identifiers without changes to existing adapters. The caller can supply a registry. Adapter code is trusted Python code, not a plug-in sandbox.

The Office adapter validates ZIP limits, selects a format-specific parser and draws a bounded RGB canvas with Pillow. It returns `content_preview` fidelity. It does not use an Office engine.

The text adapter decodes a bounded prefix, creates text blocks from a limited semantic format, and draws the first canvas with Pillow. It does not use a browser or execute document content. It returns `content_preview` fidelity.

The diagram adapter checks SVG elements and attributes before PyMuPDF rendering. For DOT and Mermaid flowcharts, it builds a bounded graph model and emits controlled DOT to the installed Graphviz program. It does not forward the original source to Graphviz. All three return `content_preview` fidelity.

The extended adapter extracts text blocks from bounded packages, mail, RTF and legacy Office files. The legacy converters run with a private temporary input, capped output and time limit. The adapter reuses the controlled text canvas and returns `content_preview`.

## Batch orchestration

The batch interface accepts up to 1000 paths, checks the global arguments and uses one adapter registry. The index determines the output filename. The batch calls the existing `thumbnail` method for each source in order. On return, it discards the PNG bytes and keeps the output metadata. Individual document errors become failed items; memory exhaustion and interruptions propagate. No cache or persistent batch state is required.

```mermaid
flowchart TD
    A[Document list] --> B[Check arguments]
    B --> C[Next document]
    C --> D[Single document thumbnail]
    D --> E[Record result metadata]
    E --> F{More documents?}
    F -->|Yes| C
    F -->|No| G[Batch result]
```
