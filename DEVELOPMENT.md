# Development register

Current focus: DEV-001, Phase 1A–1D. Status: AWAITING_ACCEPTANCE.
Priority: high. Owner and acceptance owner: project maintainer.
Branch: feature/phase-1a-1d. No concurrent changes to other repositories.

| Work item | Implementation | Evidence |
|---|---|---|
| 1A Foundation | P5 library, project instructions, CI plan, manual and decisions | Source and documentation |
| 1B Reuse review | Prior extraction, document export, Office and diagram implementations and shared registry checked; no private source copied | See DID.md |
| 1C Format detection | Signature and archive/extension detection; registry | Regression tests |
| 1D Thumbnail | First PDF page and first raster frame | Regression tests |

Local evidence: Python 3.12.16, PyMuPDF 1.26.6, Pillow 13.0.0. Command: `python -B -m unittest discover -s tests -v`: 14 tests passed. AST parse of four source and test files passed. A separate read-only copy passed the same 14 tests. The approved plan digest was independently recalculated and matched. No pytest package in the development environment; the approved CI image contains it. Exact-head ForgeBridge and independent Ubuntu acceptance pending. No merge, deployment or production change.

Approved CI plan digest: `370c7728821865f776928c4675500ce94a37304a`. Use the same plan. No package download during CI. Tests write only to temporary directories. Manual impact: docs/USER_MANUAL.md provides usage, formats, limits and errors.

Next: Office, Markdown, HTML, text and diagram adapters, then batch, cache, CLI and integration. Legacy and extended formats remain planned. See docs/ACCEPTANCE.md for acceptance gates.
