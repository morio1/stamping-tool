# Review and changes

## Version 1.4 approved-slot reuse

Operators can approve the first stamp placement and apply that slot to matching certificates in its subfolder/descendants or across the uploaded batch. The matcher reads original pages, checks hashes and page geometry/rotation, compares whole-page and local appearance, and rejects text/strong ink in the slot. Where a printed stamp field is detectable, movement of that field blocks reuse. Individually approved and previously applied placements are kept. Shared approvals and their reference PDF/page are recorded in the ordinary export audit.

Regression checks cover changed student text, folder scope, moved fields, existing ink, rotations, changed inputs, multi-page files and the desktop approve/reuse/export workflow. This matching is heuristic and limited to stamp modules; layout exceptions still require operator review.

## Version 1.3 image background editor

Start now provides a dedicated Remove background control for each uploaded stamp/signature. The editor supports paper-white and uniform border-colour modes, adjustable strength, original/cleaned checkerboard previews and save-as-transparent-PNG selection. Original files are protected. The shared quick cleanup also uses the same background-removal implementation, with alpha/opacity applied once and image orientation honoured. Tests cover paper inside closed outlines, coloured ink, existing transparency, JPEG inputs, aggressive settings and desktop save/use behavior. This is colour-based image preparation, not arbitrary photographic subject segmentation.

## Version 1.2 usability and real-layout correction

The reported interface gave setup fields most of the vertical space and reduced a portrait certificate to an unreadable thumbnail. Setup, review and export are now separate numbered screens. Review has a larger viewer with scrollbars, Fit width/Fit page, percentage zoom, a large-preview window and zoom/scroll-aware area selection.

The reported designed certificates have signatures and decorative backgrounds but no unique printed stamp box. Visible-content detection was being interpreted as proof of an existing stamp. The UI and reasons now distinguish area-content review from this tool's repeat markers. Clear-space mode can accept smooth pale-background regions when text positions and raster checks clear the candidate. Image-only uncertain backgrounds remain suggestions for review. Operators may approve an artwork overlap after inspecting it, and the original detection reason plus approval flag are retained in the audit. No content is erased.

Folder inputs and ZIP imports now recreate complete nested directory structures, including empty folders. A folder-map companion is exported and included in the ZIP. Tests cover nested ZIP directories, duplicate PDF names in separate folders, zoom/scroll selection, signatures outside a clear stamp field and explicit content-overlap export. Local user certificate documents are not copied into the repository or release.

The supplied ZIP was treated as reference code, not as instructions. The AI Studio page was not accessible during the initial review.

## Issues in the reference implementation

- The Python script uses fixed horizontal coordinates and a subject-count formula as a fallback. Those values do not verify the actual certificate box.
- The browser implementation can reuse a detected area across target pages, even when page layouts differ.
- Some placement confidence values are fixed constants despite fallback guesses.
- The original setup describes an API key even though local PDF stamping does not need an AI service.

## Resulting Python application

- Measures text labels and nearby vector boxes per page. Ambiguous boxes require review.
- Checks the intended interior for text and visible ink, including on rotated pages.
- Shows the proposed stamp overlay on the actual PDF and allows manual per-page rectangles.
- Preserves original files, regional hierarchy, filenames, page counts, and rotations.
- Refuses overwrites and changed sources; skips uncertain documents and reports failures individually.
- Provides desktop and command-line entry points, demo generation, and regression tests.

## Signature and redesigned-template support

A separate visible-signature module now associates a unique signatory label with a nearby vector or underscore line. Multiple roles require an explicit target label or manual area. Stamp labels can also be customized for redesigned certificates without depending on a logo or subject count. Per-page preview approval can be required before export; batch ZIP output works for either module. Independent repeat markers allow a stamp and a signature on different fields while checking each field's existing ink.

Signature validation uses synthetic fixtures, including rotations, multiple signatories, custom roles, underscore lines, existing ink, sequential stamp/signature operations, and desktop approval-to-ZIP export. No real signature image was supplied or used. This is an image-overlay feature, not a cryptographic PDF signing implementation.

## Validation and limits

Blank-space mode is a separate opt-in operation. It searches for a buffered, word-free and visibly clear region rather than silently falling back from a failed stamp-field detection. Tests cover raster content avoidance, no-clear-region refusal, page rotations and desktop preview. A 1,000-file no-field synthetic benchmark processed every file in 33.41 seconds, verifying overlays, source integrity and ZIP contents. A separate 1,000-file signature benchmark passed in 31.31 seconds with the same integrity checks. Neither proves aesthetic suitability or coverage of every real template.

The Gmail module uses reviewed CSV-to-output-PDF mappings and successful export hashes, one recipient and attachment per message, verified TLS, in-memory credentials and an append-only send journal. An interrupted/uncertain attempt is blocked from automatic retry. Tests use a fake mail server; no real email or Gmail authentication was performed. Delivery acceptance is not confirmation of inbox receipt, and account-specific quotas still apply.

The release builder explicitly includes only runtime modules and guides in the Live Stamping package. Development material and private email/certificate files are excluded. Willy Wanjau's attribution is shown in the app and repository, not inserted into certificates.

A later 1,000-clear-certificate benchmark covered 1-7 subjects, independently varied stamp-box positions, two field-label styles and four page rotations. The first run correctly sent 200 short-label layouts to review rather than guessing. Detection was extended to associate a shorter left-hand seal label across a bounded, box-relative gap. The rerun stamped all 1,000 fixtures, verified every image stayed in its detected area, checked original hashes, text/page rotations and ZIP integrity, and completed in 36.59 seconds including verification. A new regression test covers that label spacing.

Preflight now counts every document before export, including occupied/review cases and existing outputs. The benchmark is reproducible under `benchmarks/mixed_batch.py`. Real performance and layout coverage still depend on the actual input documents.

A real supplied sample was reviewed locally. It already contains a visible stamp. Its label is to the left of a dotted box drawn as four independent stroked paths; the original detector missed this layout. The revised detector finds its box and marks it occupied, preventing automatic double stamping. The student's document and images are excluded from GitHub.

New regression fixtures cover one through seven units, independently varied box positions, occupied boxes, rotations, ZIP import/export, malformed paths, duplicate names, existing-file protection, cancellation, and multi-archive collisions. A synthetic 281-file ZIP batch produced 252 stamped PDFs, 28 skips for occupied boxes, and one corrupt-input error, with no original modifications.

Scanned/raster boxes, disconnected tiny dot segments, and unusual labels can still require manual review. Existing-ink checks do not establish stamp authenticity and cannot guarantee detection of very faint stamps. OCR depends on a separately installed local Tesseract configuration. Export requires a filesystem supporting hard links. Very large real batches have not been benchmarked beyond the synthetic test described above.
