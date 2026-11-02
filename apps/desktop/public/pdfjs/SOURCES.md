# PDF preview resources

Source: the locked `pdfjs-dist` 6.4.299 npm distribution, published by Mozilla's PDF.js project.

`pnpm run prepare:knowledge-assets` copies the worker to `public/pdf.worker.min.mjs` and copies `cmaps/`, `standard_fonts/`, `wasm/` and the top-level Apache 2.0 license here. Resource bytes and worker must match the installed locked package. Runtime loads these local files; it does not fetch an online worker or execute document scripts.

Font and WASM component licenses in their respective directories are preserved verbatim. These are generated third-party resources, not application source or document fixtures.
