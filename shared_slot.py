"""Reuse an explicitly approved stamp slot only on visually matching, clear pages."""
from dataclasses import replace

import pymupdf as fitz
from PIL import Image, ImageChops, ImageFilter, ImageStat

from stamper import Placement, detect, digest, page_bounds, selected_pages


def thumbnail(page, rect=None):
    clip = fitz.Rect(rect) * page.rotation_matrix if rect is not None else None
    pix = page.get_pixmap(matrix=fitz.Matrix(.7, .7), clip=clip, colorspace=fitz.csGRAY, alpha=False)
    image = Image.frombytes("L", (pix.width, pix.height), pix.samples)
    return image.resize((120, 160) if rect is None else (160, 80), Image.Resampling.LANCZOS)


def difference(a, b):
    delta = ImageChops.difference(a, b)
    histogram = delta.histogram()
    return ImageStat.Stat(delta).mean[0], sum(histogram[33:])/sum(histogram)


def clear_foreground(page, rect):
    if page.get_textbox(rect).strip():
        return False
    image = thumbnail(page, rect)
    edges = ImageChops.difference(image, image.filter(ImageFilter.GaussianBlur(3)))
    strong = ImageChops.lighter(image.point(lambda v: 255 if v < 175 else 0),
                               edges.point(lambda v: 255 if v > 12 else 0))
    return sum(strong.histogram()[1:])/(image.width*image.height) < .003


def reuse_approved_slot(certificates, reference_index, reference_page, source, mode="all",
                       scope="subfolder", cancelled=None, progress=None):
    """Mutates the caller's snapshot, never PDF files. Returns per-page decisions."""
    from pathlib import Path
    source = Path(source).resolve()
    reference = certificates[reference_index]
    approved = reference.pages[reference_page]
    if reference.operation not in ("stamp", "blank-space") or approved.status != "approved" or not approved.rect:
        raise ValueError("First place and approve a stamp on the reference certificate")
    if digest(reference.path) != reference.digest:
        raise ValueError("Reference file changed; scan again")
    if scope not in ("subfolder", "batch"):
        raise ValueError("Unknown reuse scope")
    reference_name = reference.path.resolve().relative_to(source).as_posix()
    report = []
    with fitz.open(reference.path) as doc:
        page = doc[reference_page]
        geometry = (page.rect.width, page.rect.height, page.rotation)
        reference_image = thumbnail(page)
        reference_region = thumbnail(page, approved.rect)
        source_clear = clear_foreground(page, fitz.Rect(approved.rect))
        reference_field = detect(page).rect if reference.operation == "stamp" else None
        anchored = reference_field and (fitz.Rect(reference_field) & fitz.Rect(approved.rect)).get_area() > fitz.Rect(approved.rect).get_area()*.5
    # If cancelled, pages not checked by this reuse request must not silently export
    # using their earlier automatic placement.
    for cert in certificates:
        in_scope = scope == "batch" or cert.path.resolve().is_relative_to(reference.path.resolve().parent)
        if in_scope and not cert.error and cert.operation == reference.operation:
            for number in selected_pages(cert, mode):
                if cert.pages[number].status not in ("approved", "stamped"):
                    cert.pages[number] = replace(cert.pages[number], status="review", reason="Shared-slot matching has not completed for this page")
    for index, cert in enumerate(certificates):
        if cancelled and cancelled():
            break
        if scope == "subfolder" and not cert.path.resolve().is_relative_to(reference.path.resolve().parent):
            continue
        if cert.error or cert.operation != reference.operation:
            report.append({"file": str(cert.path), "status": "skipped", "reason": cert.error or "Different module"})
            continue
        if digest(cert.path) != cert.digest:
            for n in selected_pages(cert, mode):
                cert.pages[n] = replace(cert.pages[n], status="review", reason="Source changed; scan again before slot reuse")
            report.append({"file": str(cert.path), "status": "skipped", "reason": "Source changed"})
            continue
        with fitz.open(cert.path) as target:
            for number in selected_pages(cert, mode):
                if cancelled and cancelled():
                    break
                existing = cert.pages[number]
                if index == reference_index and number == reference_page:
                    continue
                row = {"file": cert.path.resolve().relative_to(source).as_posix(), "page": number+1}
                if existing.status in ("stamped", "approved"):
                    report.append({**row, "status": "kept", "reason": "Already applied or individually approved"})
                    continue
                page = target[number]
                reason = None
                mean = 255
                if (abs(page.rect.width-geometry[0]) > 1 or abs(page.rect.height-geometry[1]) > 1 or page.rotation != geometry[2]):
                    reason = "Page dimensions or rotation differ"
                elif not page_bounds(page).contains(fitz.Rect(approved.rect)):
                    reason = "The slot is outside this page"
                else:
                    mean, changed = difference(reference_image, thumbnail(page))
                    local_mean, local_changed = difference(reference_region, thumbnail(page, approved.rect))
                    if mean > 9 or changed > .065 or local_mean > 7 or local_changed > .035:
                        reason = "Layout/background differs from the reference"
                    elif not source_clear or not clear_foreground(page, fitz.Rect(approved.rect)):
                        reason = "Text, signature or strong marks occupy the shared slot"
                    if reason is None and anchored:
                        target_field = detect(page).rect
                        if target_field is None or max(abs(a-b) for a,b in zip(reference_field, target_field)) > 3:
                            reason = "Printed stamp field moved or could not be matched"
                if reason:
                    cert.pages[number] = replace(existing, status="review", reason="Shared slot not applied: " + reason)
                    report.append({**row, "status": "review", "reason": reason})
                    continue
                cert.pages[number] = Placement(tuple(approved.rect), "approved",
                    f"Operator requested matching-layout slot reuse from {reference_name}, page {reference_page+1}; local text/ink checks passed.",
                    cert.operation, shared_slot_reference=f"{reference_name}#page={reference_page+1}")
                report.append({**row, "status": "approved", "mean_layout_difference": round(mean, 3)})
        if progress:
            progress(index+1, len(certificates), "Checking matching stamp slots")
    return report
