"""Desktop integration smoke check (requires a display with Tcl/Tk)."""
import os
from pathlib import Path

import pytest

from stamper import inspect
from test_stamper import certificate, stamp


@pytest.fixture(scope="module")
def desktop_window():
    from app import App
    window = App()
    window.withdraw()
    yield window
    if window.import_session:
        window.import_session.cleanup()
    window.destroy()


@pytest.mark.skipif(os.name != "nt" and not os.environ.get("DISPLAY"), reason="Desktop display required")
def test_preview_and_page_navigation(tmp_path, stamp, desktop_window):

    source = tmp_path / "input"
    cert = inspect(certificate(source / "a.pdf", ys=(350, 500), rotation=90))
    stamp_path = tmp_path / "stamp-preview.png"
    stamp_path.write_bytes(stamp)
    window = desktop_window
    try:
        window.source.set(str(source))
        window.stamp.set(str(stamp_path))
        window.certificates = [cert]
        window.current = cert
        window.tree.insert("", "end", iid="0", text="a.pdf")
        window.update_idletasks()
        window.preview()
        assert window.render_context is not None, window.detail.get()
        assert window.photo is not None
        window.turn(1)
        assert window.page_index == 1
        assert "Page 2/2" in window.detail.get()
        window.approve()
        assert window.certificate_state(cert) == "ready"
        window.mode.set("all")
        window.refresh_states()
        assert window.tree.item("0", "values") == ("ready",)
    finally:
        window.current = None
        window.tree.delete(*window.tree.get_children())


@pytest.mark.skipif(os.name != "nt" and not os.environ.get("DISPLAY"), reason="Desktop display required")
def test_zip_import_populates_preview_and_states(tmp_path, monkeypatch, desktop_window):
    import zipfile
    from app import App, filedialog
    path = certificate(tmp_path / "input" / "a.pdf")
    archive = tmp_path / "regional.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.write(path, "Region/a.pdf")
    window = desktop_window
    try:
        monkeypatch.setattr(filedialog, "askopenfilenames", lambda **kwargs: (str(archive),))
        monkeypatch.setattr(window, "work", lambda fn: fn())
        window.choose_zip()
        window.poll()
        window.update_idletasks()
        assert len(window.certificates) == 1
        assert window.source_display.get() == "regional.zip"
        assert window.certificate_state(window.certificates[0]) == "ready"
        window.select()
        assert window.render_context is not None, window.detail.get()
    finally:
        if window.import_session:
            window.import_session.cleanup()
        window.import_session = None
        window.current = None


@pytest.mark.skipif(os.name != "nt" and not os.environ.get("DISPLAY"), reason="Desktop display required")
def test_signature_preview_approval_and_zip_export(tmp_path, stamp, desktop_window, monkeypatch):
    from app import messagebox
    from test_signatures import signature_certificate
    window = desktop_window
    window.operation.set("signature")
    window.field_label.set("Principal")
    window.reset_analysis()


    source = tmp_path / "input"
    path = signature_certificate(source / "a.pdf")
    image = tmp_path / "signature.png"
    image.write_bytes(stamp)
    window.source.set(str(source))
    window.output.set(str(tmp_path / "signed"))
    window.signature.set(str(image))
    window.require_approval.set(True)
    window.certificates = [inspect(path, operation="signature", label="Principal")]
    window.current = window.certificates[0]
    window.tree.insert("", "end", iid="0", text="a.pdf")
    window.preview()
    assert window.render_context is not None, window.detail.get()
    monkeypatch.setattr(window, "work", lambda fn: fn())
    monkeypatch.setattr(messagebox, "showinfo", lambda *a, **kw: None)
    window.export()
    window.poll()
    assert not (tmp_path / "signed" / "a.pdf").exists()
    window.approve()
    window.export()
    window.poll()
    assert inspect(tmp_path / "signed" / "a.pdf", operation="signature").pages[0].status == "stamped"
    import zipfile
    names = []
    for archive in tmp_path.glob("signed-*.zip"):
        with zipfile.ZipFile(archive) as zipped:
            names.extend(zipped.namelist())
    assert "a.pdf" in names
    window.operation.set("stamp")
    window.field_label.set("")
    window.require_approval.set(False)
    window.reset_analysis()


@pytest.mark.skipif(os.name != "nt" and not os.environ.get("DISPLAY"), reason="Desktop display required")
def test_blank_space_module_preview(tmp_path, stamp, desktop_window):
    import pymupdf as fitz
    window = desktop_window
    window.operation.set("blank-space")
    window.reset_analysis()


    path = tmp_path / "certificate.pdf"
    with fitz.open() as doc:
        page = doc.new_page()
        page.insert_text((60, 100), "CERTIFICATE WITHOUT A STAMP FIELD", fontsize=12)
        doc.save(path)
    image = tmp_path / "stamp.png"
    image.write_bytes(stamp)
    window.stamp.set(str(image))
    window.current = inspect(path, operation="blank-space")
    window.preview()
    assert window.current.pages[0].status == "ready"
    assert window.render_context is not None, window.detail.get()
    window.operation.set("stamp")
    window.reset_analysis()


@pytest.mark.skipif(os.name != "nt" and not os.environ.get("DISPLAY"), reason="Desktop display required")
def test_email_workspace_opens_without_connecting(desktop_window):
    window = desktop_window
    window.open_email()
    assert window.email_window.winfo_exists()
    assert not window.email_window.busy and window.email_window.plan == []
    assert window.email_window.password.get() == ""
    window.email_window.destroy()
    window.email_window = None


@pytest.mark.skipif(os.name != "nt" and not os.environ.get("DISPLAY"), reason="Desktop display required")
def test_segmented_zoom_preview_and_explicit_artwork_approval(tmp_path, stamp, desktop_window, monkeypatch):
    import pymupdf as fitz
    from app import messagebox
    from stamper import digest
    window = desktop_window
    window.operation.set("stamp")
    window.reset_analysis()


    source = tmp_path / "input"
    (source / "Region" / "Course").mkdir(parents=True)
    (source / "Empty").mkdir()
    path = source / "Region" / "Course" / "decorated.pdf"
    with fitz.open() as doc:
        page = doc.new_page(width=595, height=842)
        page.draw_rect(page.rect, fill=(1, 1, .75), color=None)
        page.insert_text((60, 120), "Certificate of Recognition", fontsize=18)
        page.draw_line((60, 700), (170, 680), color=(.1, .1, .7), width=3)
        doc.save(path)
    original = digest(path)
    image = tmp_path / "stamp.png"
    image.write_bytes(stamp)
    window.stamp.set(str(image))
    window.source.set(str(source))
    window.output.set(str(tmp_path / "output"))
    window.certificates = [inspect(path)]
    window.populate_tree(window.certificates)
    window.tree.selection_set("0")
    window.notebook.select(window.review_tab)
    window.select()
    assert len(window.notebook.tabs()) == 3
    assert window.tree.parent("0") == "folder:Region/Course"
    assert window.tree.exists("folder:Empty")
    window.viewer.zoom.set("200%")
    window.preview()
    assert window.render_context[0] == 2
    scale, ox, oy, _, _ = window.render_context
    chosen = fitz.Rect(320, 600, 490, 670)
    converted = window.viewer.page_rect((ox + chosen.x0*scale, oy + chosen.y0*scale),
                                       (ox + chosen.x1*scale, oy + chosen.y1*scale))
    assert tuple(converted) == pytest.approx(tuple(chosen))
    window.apply_custom_area(chosen)
    assert window.current.pages[0].status == "occupied"
    monkeypatch.setattr(messagebox, "askyesno", lambda *args, **kwargs: True)
    window.approve()
    assert window.current.pages[0].status == "approved"
    assert window.current.pages[0].overlap_approved
    from stamper import batch_export
    audit, rows = batch_export(window.certificates, source, tmp_path / "output", stamp)
    assert rows[0]["status"] == "stamped"
    assert rows[0]["placements"][0]["overlap_approved"] is True
    with fitz.open(tmp_path / "output" / "Region" / "Course" / "decorated.pdf") as result:
        assert "Certificate of Recognition" in result[0].get_text()
        assert any(drawing.get("color") and drawing["color"][2] > .6 for drawing in result[0].get_drawings())
    assert digest(path) == original
    window.viewer.zoom.set("Fit width")
    window.reset_analysis()


@pytest.mark.skipif(os.name != "nt" and not os.environ.get("DISPLAY"), reason="Desktop display required")
def test_zoomed_area_selection_accounts_for_scroll(tmp_path, desktop_window, monkeypatch):
    from types import SimpleNamespace
    window = desktop_window
    source = tmp_path / "input"
    path = certificate(source / "a.pdf")
    window.source.set(str(source))
    window.output.set(str(tmp_path / "output"))
    window.operation.set("stamp")
    window.current = inspect(path)
    window.viewer.zoom.set("200%")
    window.preview()
    canvas = window.viewer.canvas
    canvas.yview_moveto(.4)
    selected = []
    monkeypatch.setattr(window.viewer, "on_area", selected.append)
    window.viewer.drag_start(SimpleNamespace(x=60, y=20))
    window.viewer.drag_end(SimpleNamespace(x=180, y=100))
    assert len(selected) == 1
    assert selected[0].height == pytest.approx(40)
    assert selected[0].y0 > 200
    window.viewer.zoom.set("Fit width")
    window.current = None
    window.clear_previews()


@pytest.mark.skipif(os.name != "nt" and not os.environ.get("DISPLAY"), reason="Desktop display required")
def test_background_editor_saves_and_selects_transparent_png(tmp_path, desktop_window, monkeypatch):
    from PIL import Image, ImageDraw
    from background_editor import filedialog
    from stamper import digest
    window = desktop_window
    source = tmp_path / "original-stamp.png"
    image = Image.new("RGB", (120,80), (245,240,230))
    ImageDraw.Draw(image).rectangle((15,15,105,65), outline="blue", width=5)
    image.save(source)
    original_hash = digest(source)
    target = tmp_path / "cleaned.png"
    window.stamp.set(str(source))
    window.white.set(True)
    window.clean_background(window.stamp)
    editor = window.background_editor
    editor.refresh()
    assert editor.cleaned.getpixel((60,40))[3] == 0
    monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kwargs: str(target))
    editor.save()
    assert window.stamp.get() == str(target.resolve())
    assert window.white.get() is False
    assert digest(source) == original_hash
    with Image.open(target) as result:
        assert result.mode == "RGBA" and result.getpixel((60,40))[3] == 0
    window.background_editor = None


@pytest.mark.skipif(os.name != "nt" and not os.environ.get("DISPLAY"), reason="Desktop display required")
def test_approved_slot_reuse_button_updates_matching_pdf_batch(tmp_path, stamp, desktop_window, monkeypatch):
    from app import messagebox
    window = desktop_window
    window.operation.set("stamp")
    window.reset_analysis()
    source = tmp_path / "input"
    paths = [certificate(source / "Region" / f"{i}.pdf") for i in range(3)]
    image = tmp_path / "stamp.png"
    image.write_bytes(stamp)
    window.stamp.set(str(image))
    window.source.set(str(source))
    window.output.set(str(tmp_path / "out"))
    window.mode.set("all")
    window.require_approval.set(True)
    window.certificates = [inspect(p) for p in paths]
    window.populate_tree(window.certificates)
    window.tree.selection_set("0")
    window.select()
    window.approve()
    monkeypatch.setattr(window, "work", lambda fn: fn())
    monkeypatch.setattr(messagebox, "showinfo", lambda *a, **kw: None)
    window.reuse_slot()
    window.poll()
    assert all(c.pages[0].status == "approved" for c in window.certificates)
    assert window.certificates[2].pages[0].shared_slot_reference
    window.export()
    window.poll()
    assert len(list((tmp_path / "out" / "Region").glob("*.pdf"))) == 3
    window.require_approval.set(False)
    window.reset_analysis()
