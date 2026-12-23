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
    E --> G[PNG result]
    F --> G
    G --> H[Optional new output file]
```

Future adapters can register new format identifiers without changes to existing adapters. The caller can supply a registry. Adapter code is trusted Python code, not a plug-in sandbox.

The Office adapter validates ZIP limits, selects a format-specific parser and draws a bounded RGB canvas with Pillow. It returns `content_preview` fidelity. It does not use an Office engine.

The text adapter decodes a bounded prefix, creates text blocks from a limited semantic format, and draws the first canvas with Pillow. It does not use a browser or execute document content. It returns `content_preview` fidelity.
