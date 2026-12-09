# Routing and quality reference

## Fast path

Use MarkItDown for DOCX and PDF Markdown conversion when available. Preserve page-level PDF text separately with Poppler so page-scoped reads remain possible. Fall back to direct OOXML parsing for DOCX and `pdftotext` for PDF.

## OCR gate

With `--ocr auto`, OCR a PDF page when its normalized native text is below `--min-page-chars` (default 80). Prefer `chi_sim+eng` when installed, then `eng`. OCR substantial extracted images to make screenshots and diagrams searchable. Do not describe images with a remote model.

Use `--ocr always` for known scans. Use `--ocr never` for clean digital files or when measuring pure extraction speed.

## Docling gate

Use `--engine docling` when any of these remain after the fast pass:

- multi-column reading order is wrong;
- a required complex table is flattened;
- formulas or footnotes are lost;
- OCR text is incomplete or scrambled;
- the user explicitly asks for high-accuracy structural parsing.

Docling must run locally with its standard pipeline, CPU/MPS device, local OCR, and referenced images. Do not enable remote conversion or external plugins.

## Image policy

- Deduplicate by SHA-256.
- Ignore tiny images and repeated decorations when presenting results, while retaining their metadata in the cache.
- Store page/paragraph proximity, dimensions, path, and OCR text in `images.jsonl`.
- Search OCR text before opening an image.
- View only selected diagrams, screenshots, photos, or charts relevant to the question.
- Render a page for SmartArt, shapes, vector diagrams, or layout-sensitive questions.

## Rendering backends

- Render PDF pages directly with Poppler (`pdftoppm`).
- Word/Excel/PPT native conversion, pagination and rendering use `wps-fast-delivery` and WPS QA copies only. Never use LibreOffice/soffice or OfficeCLI for native rendering.
- Convert old `.doc` to a new `.docx` with WPS before indexing. Never overwrite the original.
- Word caches support sections/lines, not native page numbers. Export a WPS QA copy to PDF when exact pages are needed.

## Cache policy

Build cache keys from the source hash, parser version, engine, OCR mode, language, and threshold. A cache hit must not re-run parsing or OCR. Use `--force` only when testing parser changes or recovering a damaged cache.

Default cache location is `.doc-cache` under the current working directory. Override with global `--cache-dir` or `DOCREAD_CACHE_DIR`.

## Context policy

Choose `outline`, `search`, or `show` as needed; these are alternatives, not mandatory sequential steps. Keep each read bounded. Prefer page or section reads over full Markdown. Image binary data and base64 must never be printed into model context.
