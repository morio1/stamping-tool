# Cert Stamp Pro — Live Stamping

**Developed and maintained by [Willy Wanjau (@morio1)](https://github.com/morio1).**

This folder contains the runnable application and user guides. It excludes development tests, generated certificates, benchmark data, credentials and Git metadata.

## Start

Install Python 3.11+ with its launcher and Tcl/Tk, then double-click **start.bat**. The first start installs the two required libraries into this folder's `.venv`. Later starts use that local environment. Certificate processing is local; Gmail delivery needs internet access and an eligible Google account.

## Choose a module

The numbered sections are **1 Start & module**, **2 Review & place**, and **3 Export & email**. On Start, choose one of the three clearly labelled module cards and select your folder/ZIP and image. Scanning takes you to Review. On Review, zoom and approve placements. On Export, save copies, a folder map, the audit and the optional ZIP; Gmail is a separate explicit step.

- **stamp:** find the labelled stamp box on each certificate.
- **blank-space:** find a clear area when no stamp box is specified. Preview the visual suitability before exporting.
- **signature:** find the intended signatory role and line, then fit a visible signature image above it.
- **Email reviewed certificates:** after PDF export and review, match recipients to final PDFs and send through Gmail using the separate reviewed delivery screen.

Choose a source folder or import ZIP files, select the matching image and a fresh output folder, scan, review the summary and previews, then export. Enable per-page approval when every selected page must be checked. Output is individual PDFs, an audit JSON and an optional batch ZIP. Originals are preserved.

The default is all pages: a seven-page PDF remains a seven-page PDF, with each selected page checked independently. Fit width, Fit page, zoom percentages, scrollbars and Large preview make the certificate readable. Dragging to choose an area works at every zoom/scroll position.

To avoid placing the stamp manually on every matching PDF, approve the first placement in Review, choose the reuse scope, and click **Apply slot to matching PDFs**. Matching clear pages receive the approved slot; different layouts or conflicting content remain for review. Check the totals and samples, then export. This works with approval-required mode and preserves the original folder hierarchy.

Content/artwork warnings do not prove a certificate has a stamp. An existing signature elsewhere does not prohibit stamping a different area. Choose **Stamp in a clear space** when there is no printed field. Smooth pale backgrounds can be ready when text geometry and rendered marks both establish clear space; uncertain image-only backgrounds require review and approval. If a manually drawn area contains artwork, explicit content-overlap approval is available and recorded; avoid covering words or existing signatures.

Source subfolders and empty folders are recreated in the output folder and ZIP. Successful PDFs retain their original relative paths and filenames. A folder-map JSON records the hierarchy; skipped PDFs are accounted for in the separate per-file audit. Non-PDF file contents are left in the source.

For stamp and signature together, stamp first, then select the stamped output as the signature input and use a fresh final output folder. Email from that final output using its audit. No emails are sent automatically after export.

## Detailed guides

To clean a stamp JPEG inside the app, select it on Start and click **Remove background…**. Compare original/cleaned images, adjust the strength and paper-colour mode, then **Save transparent PNG & use**. The original stays unchanged. Use the same control for a signature image. Check the cleaned result on your certificate before export; high strength can remove faint ink.

- [Modules and exact exports](guides/MODULES_AND_EXPORTS.md)
- [Mixed batches of 1,000 certificates](guides/BATCH_GUIDE.md)
- [Gmail setup, recipient mapping and delivery review](guides/EMAIL_GUIDE.md)

Signatures are visible image overlays, not cryptographic digital signatures. Unknown layouts, busy backgrounds and ambiguous fields may need manual placement. Gmail limits are separate from PDF-processing capacity.
