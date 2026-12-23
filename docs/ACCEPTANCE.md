# Independent acceptance

Run these checks from a new checkout of the exact PR head. Use a separate acceptance directory. Do not run against production documents.

1. Check that the Git SHA matches the PR head.
2. Use the approved container image and run the tests with the same isolation as ForgeBridge. Do not install packages during the test.
3. Check that all test cases pass and that the test checkout remains unchanged.
4. Make a two-page PDF (different colours on each page), render it, and check the first-page PNG. Make a transparent image and check the resulting dimensions and transparency.
5. Check that an existing output file remains unchanged, and that a locked PDF and an unsupported file return errors.
6. For Phase 1E, check that a Word document with a page break, a workbook with a hidden first sheet, and a deck with two slides give the specified content previews. Check the `content_preview` fidelity, malformed packages and source preservation. Use the synthetic fixtures in `tests/test_office.py`. Expect 28 tests in total for this phase.
7. For Phase 1F, check that Markdown headings and lists, basic HTML, CSV/TSV, JSON and source text produce a PNG with `content_preview` fidelity. Check that HTML with scripts or external references gives the same preview as the equivalent safe content. Check encoding and first-page limits, source preservation and non-overwrite. Use `tests/test_textpreview.py`. Expect 43 tests in total.
8. For Phase 1G, check the installed Graphviz `dot` version. Run the SVG, DOT and basic Mermaid synthetic tests in `tests/test_diagrams.py`. Check PNG dimensions, source preservation, unsupported syntax, external references, graph limits and timeout error handling. Expect 59 tests in total.
9. For Phase 1H, verify `import xlrd, olefile` and the `antiword` and `catppt` executable paths in the approved image. Run `tests/test_extended.py` in the full suite. Expect 77 tests passed with no skips. Check real synthetic DOC and PPT files with known first content using the installed converters; the automated converter tests simulate the executable and do not verify real legacy formats. Check the MSG fixture, ODF packages, XLS, EML and RTF, and source preservation. Record results and any unavailable converter as an open gate.
10. For Phase 2A, run the full suite and check `tests/test_batch.py`. Use a mixed list with a valid image, missing file, text document and two sources with the same basename. Check ordered independent outcomes, dimensions, unique output names, source preservation, no overwrite, size limits and JSON-compatible metadata. Expect 95 tests passed with no skips. Retain Phase 1H real converter acceptance.
11. Record the exact SHA, command, version inventory and results. Confirm the ForgeBridge status for the current PR head separately.

The approved CI image must use the non-root runtime user that matches the ForgeBridge account. Keep the acceptance directory private (mode 700). Do not make it readable by other users to correct a container identity error.

Example independent execution from the acceptance checkout:

```bash
git rev-parse HEAD
podman run --rm --pull=never --network=none --read-only \
  --cap-drop=ALL --security-opt=no-new-privileges --userns=keep-id \
  --pids-limit=128 --memory=512m --memory-swap=512m --cpus=1 \
  --tmpfs /tmp:rw,nosuid,nodev,size=64m --workdir /workspace \
  --mount "type=bind,src=$(pwd -P),dst=/workspace,readonly=true" \
  localhost/documentbridge-ci@sha256:39e2e330f5a671722a21bd0d4920dfd05c5d42e32d9b4858ec45e83d08655071 \
  python3 -B -m pytest -v -p no:cacheprovider tests
git status --short
```

No merge or deployment before independent acceptance and owner approval.
