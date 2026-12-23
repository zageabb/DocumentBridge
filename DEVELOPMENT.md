# Development register

Current focus: DEV-006, Phase 2A. Status: AWAITING_ACCEPTANCE.
Phase 1A–1D remains open for owner approval. Its documentation revision `7387c9f044c68fe4856e8d97122b84e25995db90` has a successful ForgeBridge status.
Priority: high. Owner and acceptance owner: project maintainer.
Branch: feature/phase-2a-batch (based on feature/phase-1h-extended). No concurrent changes to other repositories.

| Work item | Implementation | Evidence |
|---|---|---|
| 1A Foundation | P5 library, project instructions, CI plan, manual and decisions | Source and documentation |
| 1B Reuse review | Prior extraction, document export, Office and diagram implementations and shared registry checked; no private source copied | See DID.md |
| 1C Format detection | Signature and archive/extension detection; registry | Regression tests |
| 1D Thumbnail | First PDF page and first raster frame | Regression tests |

Local evidence: Python 3.12.16, PyMuPDF 1.26.6, Pillow 13.0.0. Command: `python -B -m unittest discover -s tests -v`: 14 tests passed. AST parse of four source and test files passed. A separate read-only copy passed the same 14 tests. The approved plan digest was independently recalculated and matched. No pytest package in the development environment; the approved CI image contains it. Independent Ubuntu test: operator reported 14 tests passed after read access was set on the disposable acceptance checkout. Exact-head ForgeBridge status for the initial implementation changed from failure to success after the runtime user correction. The documentation revision subsequently passed ForgeBridge. No merge, deployment or production change.

Approved CI plan candidate for the corrected image: `f8e8a4d0df0488af96306fcf97d2dc3f36df4b13`. The plan identity was recalculated from the six approved fields. Retain historical plan `370c7728821865f776928c4675500ce94a37304a` and its results. No package download during CI. Tests write only to temporary directories. Manual impact: docs/USER_MANUAL.md provides usage, formats, limits and errors.

Next: thumbnail cache and change detection, CLI and integration. Extended-format independent acceptance gaps remain open. Full native Mermaid layout remains a future integration. See docs/ACCEPTANCE.md for acceptance gates.

## CI image correction (2026-12-23)

The initial image configured root as its runtime user. ForgeBridge uses a private workspace and a rootless container with keep-id. The first managed run failed before test output. The corrected image restores the non-root runtime user from the base image. The operator reports ForgeBridge passed. GitHub confirms success for implementation commit `b9bb4235274c2bf2efa097c975a3a57e1c709a77` at 16:55:34 UTC, after the earlier failure at 16:38:40 UTC. The status does not show the execution plan identity or test count. The new image digest and plan are recorded in the CI manifest. No separate private-workspace acceptance transcript for image 1.1 was supplied. Record that evidence and the current revision's CI status before merge. Source code and test cases are unchanged by this correction.

## DEV-002 — Phase 1E (2026-12-23)

Owner and acceptance owner: project maintainer. Add independent DOCX, XLSX and PPTX preview functions behind the adapter registry. Use the libraries already installed in the corrected CI image. Do not change the CI plan or other applications. No private source or fixtures are included.

Local tests: 28 passed with Python 3.12.16; AST checks passed for six Python files. The local environment does not have pytest. ForgeBridge confirms success for `02a5c31a407459fc1e8a12d05d7f4eacd2786013`. The operator reports independent acceptance passed. No separate transcript was supplied. No merge or deployment.

Use `content_preview` fidelity. Do not label these results as exact Office pages. Update the user manual, library register, architecture, security and acceptance instructions. Review the licences before distribution.

## DEV-003 — Phase 1F (2026-12-23)

Owner and acceptance owner: project maintainer. Add Markdown, HTML, plain text, delimited text, structured text and source-code previews. Use Python standard-library parsing and the existing Pillow dependency. No new dependency, CI plan, private source or external network access. Do not execute source content.

Local evidence: 43 tests passed, including 15 new tests. Eight Python files passed AST parse. A separate read-only copy passed 43 tests. The local environment does not have pytest. ForgeBridge confirms success for `ea57889abb218ebbb5a5b7befe5c58239b2c232d`. The operator reports independent acceptance passed. No separate transcript was supplied. No merge or deployment.

Manual impact: document supported types, encodings, prefix limits, and the difference between content previews and exact browser rendering. Phase 1G will add diagram rendering.

## DEV-004 — Phase 1G (2026-12-23)

Owner and acceptance owner: project maintainer. Add restricted SVG, Graphviz DOT and Mermaid flowchart thumbnails. Use the existing PyMuPDF and Pillow libraries and the Graphviz `dot` program already installed in the approved image. No new Python dependency or CI plan. No private source or test data. Do not pass original DOT source to the program.

Local evidence: 59 tests passed, including 16 new tests. A separate read-only copy passed 59 tests. AST parse of 10 Python files passed. Local Graphviz version: 2.42.4. The local environment does not have pytest. ForgeBridge confirms success for `db0c2c7a7fb6aa0dacf8ce9771b9bfcb02460f8c`. Separate independent acceptance was not reported. No merge or deployment.

Native Mermaid JavaScript renderer availability is not verified in the pinned image. Use a limited flowchart parser and Graphviz layout, not a claimed native Mermaid rendering. Reject diagrams outside the supported subset. Review a published shared DiagramBridge capability before adding full native rendering. Update the manual, acceptance, architecture and licence register.

## DEV-005 — Phase 1H (2026-12-23)

Owner and acceptance owner: project maintainer. Add ODT, ODS, ODP, RTF, EML, XLS, DOC, PPT and MSG content previews. Add bounded ODF mimetype detection and use filename hints for OLE subtypes. Use standard-library ODF, RTF and mail extraction, xlrd for XLS, olefile for root MSG streams, and antiword and catppt for legacy text. The corrected image has xlrd, extract_msg and antiword; verify olefile and catppt availability. No container or CI configuration changes. No private material.

Local evidence: 77 tests collected, 76 passed and one skipped because olefile is not installed locally. The synthetic MSG compound file was checked using xlrd's compound reader. DOC and PPT subprocess-boundary tests use controlled simulated converters; no real binary DOC/PPT rendering was verified locally. A read-only copy produced the same results. AST parse passed for 12 Python files. Require 77 passes without skips in the pinned image, check executables, and perform real DOC/PPT test fixture acceptance before merge. Record licence evidence for the actual image packages.

Manual impact: document size limits, text-only fidelity, OLE hint semantics and converter requirements. Keep full legacy pagination, slide layout and rich Outlook content out of scope. ForgeBridge confirms success for `2dca7f5e5a532a1143c0c755e40dc24642ab3a70`. No independent acceptance transcript was supplied. The published status does not identify individual tests or verify real DOC/PPT converters.

## DEV-006 — Phase 2A (2026-12-23)

Owner and acceptance owner: project maintainer. Add the `thumbnail_batch` API. Process at most 1000 inputs in order with one adapter registry and no parallel workers. Reuse the single-document API. Write only to an existing caller-selected directory, use unique indexed names and never overwrite files. Use immutable, JSON-compatible metadata results without retaining PNG bytes. Global argument errors stop before output; individual document errors do not stop the next document. Do not hide memory exhaustion or interrupts. No new dependencies, CI plan, private material or changes to other applications.

Local evidence: 95 tests collected, 94 passed and one skipped because olefile is absent locally (inherited Phase 1H test). A separate read-only copy had the same result. AST parse passed for 14 Python files. All 18 new batch tests passed. Require exact-head ForgeBridge and independent acceptance in the pinned image with 95 passes and no skips. Real DOC/PPT converter acceptance remains open. No merge or deployment.

Update the manual, architectural decision, security guidance and acceptance instructions. Phase 2B will add cache and change detection; this phase has no cache or persistent batch journal.
