import pymupdf as fitz
import pytest

from shared_slot import reuse_approved_slot
from stamper import batch_export, inspect
from test_stamper import certificate, stamp


def approved(path):
    result = inspect(path)
    result.pages[0].status = "approved"
    return result


def test_same_layout_different_names_reuses_slot_and_exports(tmp_path, stamp):
    source = tmp_path / "input"
    reference = approved(certificate(source / "Region" / "a.pdf"))
    target = inspect(certificate(source / "Region" / "b.pdf"))
    with fitz.open(target.path) as doc:
        doc[0].insert_text((70, 170), "A DIFFERENT STUDENT", fontsize=12)
        other = source / "Region" / "c.pdf"
        doc.save(other)
    certs = [reference, target, inspect(other)]
    report = reuse_approved_slot(certs, 0, 0, source)
    assert sum(r["status"] == "approved" for r in report) == 2
    assert all(c.pages[0].rect == reference.pages[0].rect for c in certs)
    assert certs[1].pages[0].shared_slot_reference == "Region/a.pdf#page=1"
    _, rows = batch_export(certs, source, tmp_path / "out", stamp)
    assert all(row["status"] == "stamped" for row in rows)


def test_subfolder_scope_excludes_other_regions(tmp_path):
    source = tmp_path / "input"
    certs = [approved(certificate(source / "A" / "a.pdf")),
             inspect(certificate(source / "A" / "Child" / "b.pdf")),
             inspect(certificate(source / "B" / "c.pdf"))]
    reuse_approved_slot(certs, 0, 0, source)
    assert certs[1].pages[0].status == "approved"
    assert certs[2].pages[0].status == "ready"
    reuse_approved_slot(certs, 0, 0, source, scope="batch")
    assert certs[2].pages[0].status == "approved"


def test_moved_field_and_existing_ink_are_not_reused(tmp_path):
    source = tmp_path / "input"
    certs = [approved(certificate(source / "a.pdf", ys=(350,))),
             inspect(certificate(source / "moved.pdf", ys=(500,))),
             inspect(certificate(source / "ink.pdf", ink=True))]
    reuse_approved_slot(certs, 0, 0, source)
    assert certs[1].pages[0].status == "review"
    assert certs[2].pages[0].status == "review"


def test_rotation_and_size_changes_are_not_reused(tmp_path):
    source = tmp_path / "input"
    certs = [approved(certificate(source / "a.pdf")),
             inspect(certificate(source / "rotated.pdf", rotation=90))]
    report = reuse_approved_slot(certs, 0, 0, source)
    assert report[0]["status"] == "review"
    assert "rotation" in report[0]["reason"]


def test_reference_must_be_approved_and_unchanged(tmp_path):
    source = tmp_path / "input"
    cert = inspect(certificate(source / "a.pdf"))
    with pytest.raises(ValueError, match="approve"):
        reuse_approved_slot([cert], 0, 0, source)
    cert.pages[0].status = "approved"
    cert.path.write_bytes(cert.path.read_bytes() + b"\n%changed")
    with pytest.raises(ValueError, match="changed"):
        reuse_approved_slot([cert], 0, 0, source)


def test_same_layout_multi_page_pdf_reuses_each_selected_page(tmp_path):
    source = tmp_path / "input"
    cert = approved(certificate(source / "a.pdf", ys=(350,350,350)))
    report = reuse_approved_slot([cert], 0, 0, source, mode="all")
    assert len(report) == 2
    assert all(p.status == "approved" for p in cert.pages)


def test_cancelled_reuse_leaves_unchecked_pages_for_review(tmp_path):
    source = tmp_path / "input"
    certs = [approved(certificate(source / "a.pdf")), inspect(certificate(source / "b.pdf"))]
    reuse_approved_slot(certs, 0, 0, source, cancelled=lambda: True)
    assert certs[0].pages[0].status == "approved"
    assert certs[1].pages[0].status == "review"
