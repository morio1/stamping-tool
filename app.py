"""Cert Stamp Pro desktop application. Run with python app.py."""
import copy
import json
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import pymupdf as fitz
from PIL import Image, ImageTk

from stamper import (Placement, apply_stamp, batch_export, discover, inspect,
                     batch_preflight, check_area, page_bounds, selected_pages, stamp_bytes)
from archives import import_archives, package_results
from dataclasses import asdict


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Cert Stamp Pro 1.4 | Start · Review · Export")
        self.geometry("1380x900")
        self.minsize(1050, 740)
        self.configure(bg="#edf2f7")
        self.events = queue.Queue()
        self.cancel = threading.Event()
        self.busy = False
        self.certificates = []
        self.current = None
        self.page_index = 0
        self.source = tk.StringVar()
        self.source_display = tk.StringVar()
        self.import_session = None
        self.email_window = None
        self.last_audit = ""
        self.large_window = None
        self.large_viewer = None
        self.background_editor = None
        self.zip_output = tk.BooleanVar(value=True)
        self.output = tk.StringVar()
        self.stamp = tk.StringVar()
        self.signature = tk.StringVar()
        self.operation = tk.StringVar(value="stamp")
        self.field_label = tk.StringVar()
        self.require_approval = tk.BooleanVar(value=False)
        self.reuse_scope = tk.StringVar(value="Current subfolder + children")
        self.status = tk.StringVar(value="Start by choosing a module, then select a folder or ZIP batch.")
        self.batch_summary = tk.StringVar(value="Scan a batch to see ready and review totals.")
        self.mode = tk.StringVar(value="all")
        self.opacity = tk.DoubleVar(value=0.90)
        self.white = tk.BooleanVar(value=False)
        self.ocr = tk.BooleanVar(value=False)
        self.overlay = tk.BooleanVar(value=True)
        self.photo = None
        self.render_context = None
        self.start_point = None
        self.controls = []
        self.file_rows = []
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TButton", padding=(9, 6), font=("Segoe UI", 10))
        style.configure("TLabel", font=("Segoe UI", 10))
        style.configure("TNotebook.Tab", padding=(24, 10), font=("Segoe UI", 11, "bold"))
        style.configure("Treeview", rowheight=28, font=("Segoe UI", 10))
        style.configure("Primary.TButton", background="#176a77", foreground="white", padding=(18, 10))
        header = tk.Frame(self, bg="#102a43", padx=18, pady=10)
        header.pack(fill="x")
        tk.Label(header, text="CERT STAMP PRO", bg="#102a43", fg="white", font=("Segoe UI", 19, "bold")).pack(side="left")
        tk.Label(header, text="Developed by Willy Wanjau  |  github.com/morio1", bg="#102a43", fg="#c6dce9", font=("Segoe UI", 10)).pack(side="right")
        footer = ttk.Frame(self, padding=(14, 6))
        footer.pack(side="bottom", fill="x")
        ttk.Label(footer, textvariable=self.status, wraplength=1100).pack(fill="x")
        self.progress = ttk.Progressbar(footer, mode="determinate")
        self.progress.pack(fill="x", pady=(4, 0))
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=12, pady=8)
        self.start_tab, self.review_tab, self.export_tab = (ttk.Frame(self.notebook, padding=14) for _ in range(3))
        self.notebook.add(self.start_tab, text="1   Start & module")
        self.notebook.add(self.review_tab, text="2   Review & place")
        self.notebook.add(self.export_tab, text="3   Export & email")

        ttk.Label(self.start_tab, text="Choose what you want to do", font=("Segoe UI", 17, "bold")).pack(anchor="w", pady=(0, 8))
        modules = ttk.Frame(self.start_tab)
        modules.pack(fill="x")
        for column, (value, title, description) in enumerate([
            ("stamp", "Stamp a printed box", "For certificates with a labelled stamp or seal field."),
            ("blank-space", "Stamp in a clear space", "No printed stamp box? Find space away from text and signatures."),
            ("signature", "Add a signature", "Place a signature above the intended signatory line.")]):
            modules.columnconfigure(column, weight=1)
            card = ttk.LabelFrame(modules, padding=12)
            card.grid(row=0, column=column, sticky="nsew", padx=(0, 8))
            button = ttk.Radiobutton(card, text=title, variable=self.operation, value=value, command=self.reset_analysis)
            button.pack(anchor="w")
            ttk.Label(card, text=description, wraplength=300).pack(anchor="w", pady=(8, 0))
            self.controls.append(button)
        source_frame = ttk.LabelFrame(self.start_tab, text="Source and destination", padding=12)
        source_frame.pack(fill="x", pady=12)
        source_frame.columnconfigure(1, weight=1)
        for row, (label, variable, command) in enumerate([
            ("Certificate folder / ZIP", self.source_display, self.choose_source),
            ("Save processed PDFs to", self.output, self.choose_output)]):
            ttk.Label(source_frame, text=label, width=24).grid(row=row, column=0, sticky="w")
            ttk.Entry(source_frame, textvariable=variable, state="readonly").grid(row=row, column=1, sticky="ew", pady=4)
            button = ttk.Button(source_frame, text="Browse…", command=command)
            button.grid(row=row, column=2, padx=6)
            self.controls.append(button)
        button = ttk.Button(source_frame, text="Import ZIP files…", command=self.choose_zip)
        button.grid(row=0, column=3)
        self.controls.append(button)
        ttk.Label(source_frame, text="Subfolders, PDF names and empty folders are preserved. Originals are not changed.").grid(row=2, column=1, sticky="w", pady=(5, 0))
        image_frame = ttk.LabelFrame(self.start_tab, text="Select your image and placement settings", padding=12)
        image_frame.pack(fill="x")
        image_frame.columnconfigure(1, weight=1)
        for row, (label, variable, command) in enumerate([
            ("Stamp image (PNG / JPEG)", self.stamp, self.choose_stamp),
            ("Signature image (optional)", self.signature, self.choose_signature)]):
            ttk.Label(image_frame, text=label, width=24).grid(row=row, column=0, sticky="w")
            ttk.Entry(image_frame, textvariable=variable, state="readonly").grid(row=row, column=1, sticky="ew", pady=4)
            button = ttk.Button(image_frame, text="Browse…", command=command)
            button.grid(row=row, column=2, padx=6)
            self.controls.append(button)
            clean_button = ttk.Button(image_frame, text="Remove background…", command=lambda target=variable: self.clean_background(target))
            clean_button.grid(row=row, column=3, padx=4)
            self.controls.append(clean_button)
        ttk.Label(image_frame, text="Field label / signatory role", width=24).grid(row=2, column=0, sticky="w")
        entry = ttk.Entry(image_frame, textvariable=self.field_label)
        entry.grid(row=2, column=1, sticky="ew", pady=4)
        entry.bind("<KeyRelease>", lambda event: self.reset_analysis())
        self.controls.append(entry)
        ttk.Label(image_frame, text="Optional: Principal, Registrar, Official Seal. Not used in clear-space mode.").grid(row=3, column=1, sticky="w")
        options = ttk.Frame(image_frame)
        options.grid(row=4, column=0, columnspan=3, sticky="w", pady=(10, 0))
        ttk.Label(options, text="Target pages:").pack(side="left")
        combo = ttk.Combobox(options, textvariable=self.mode, values=("all", "first", "last"), state="readonly", width=7)
        combo.pack(side="left", padx=6)
        combo.bind("<<ComboboxSelected>>", lambda event: self.refresh_states())
        self.controls.append(combo)
        for label, variable in [("Remove white image background", self.white), ("OCR when available", self.ocr)]:
            check = ttk.Checkbutton(options, text=label, variable=variable, command=self.preview)
            check.pack(side="left", padx=10)
            self.controls.append(check)
        ttk.Label(options, text="Ink strength").pack(side="left", padx=(12, 4))
        scale = ttk.Scale(options, from_=.2, to=1, variable=self.opacity, command=lambda value: self.schedule_preview())
        scale.pack(side="left")
        self.controls.append(scale)
        ttk.Label(self.start_tab, text="Choose all pages when one PDF contains several students' certificates. A signature elsewhere is not proof of a stamp.", wraplength=1100).pack(anchor="w", pady=10)
        self.scan_button = ttk.Button(self.start_tab, text="Start: scan certificates →", style="Primary.TButton", command=self.scan)
        self.scan_button.pack(anchor="e")
        self.controls.append(self.scan_button)

        ttk.Label(self.review_tab, textvariable=self.batch_summary, wraplength=1200).pack(fill="x", pady=(0, 7))
        reuse_bar = ttk.Frame(self.review_tab)
        reuse_bar.pack(fill="x", pady=(0, 7))
        ttk.Label(reuse_bar, text="Reuse an approved stamp slot:").pack(side="left")
        scope = ttk.Combobox(reuse_bar, textvariable=self.reuse_scope,
                            values=("Current subfolder + children", "Entire uploaded batch"), state="readonly", width=29)
        scope.pack(side="left", padx=8)
        self.controls.append(scope)
        reuse = ttk.Button(reuse_bar, text="Apply slot to matching PDFs", command=self.reuse_slot)
        reuse.pack(side="left")
        self.controls.append(reuse)
        pane = ttk.Panedwindow(self.review_tab, orient="horizontal")
        pane.pack(fill="both", expand=True)
        left, right = ttk.Frame(pane), ttk.Frame(pane)
        pane.add(left, weight=1)
        pane.add(right, weight=4)
        self.tree = ttk.Treeview(left, columns=("state",), show="tree headings", selectmode="browse")
        self.tree.heading("#0", text="Input folders / certificates")
        self.tree.heading("state", text="Check")
        self.tree.column("#0", width=210, minwidth=140)
        self.tree.column("state", width=92, minwidth=85, stretch=False)
        scrollbar = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.select)
        self.tree.bind("<Double-1>", lambda event: self.open_large_preview())
        for tag, colour in [("review", "#a65a00"), ("occupied", "#a65a00"), ("ready", "#17785b"), ("stamped", "#536579"), ("signed", "#536579")]:
            self.tree.tag_configure(tag, foreground=colour)
        bar = ttk.Frame(right)
        bar.pack(fill="x")
        for label, command in [("◀ PDF", lambda: self.turn_certificate(-1)), ("PDF ▶", lambda: self.turn_certificate(1)),
                               ("◀ Page", lambda: self.turn(-1)), ("Page ▶", lambda: self.turn(1))]:
            ttk.Button(bar, text=label, command=command).pack(side="left", padx=2)
        ttk.Checkbutton(bar, text="Show image", variable=self.overlay, command=self.preview).pack(side="left", padx=8)
        ttk.Button(bar, text="Approve placement", command=self.approve).pack(side="right")
        self.detail = tk.StringVar(value="Select a certificate to inspect it.")
        ttk.Label(right, textvariable=self.detail, wraplength=1000).pack(fill="x", pady=5)
        from pdf_preview import PDFPreview
        self.viewer = PDFPreview(right, self.schedule_preview, self.apply_custom_area, self.open_large_preview)
        self.viewer.pack(fill="both", expand=True)
        self.canvas = self.viewer.canvas
        bottom = ttk.Frame(self.review_tab)
        bottom.pack(fill="x", pady=(6, 0))
        ttk.Button(bottom, text="← Back to setup", command=lambda: self.notebook.select(self.start_tab)).pack(side="left")
        ttk.Button(bottom, text="Find a clear area", command=self.suggest_clear_area).pack(side="left", padx=6)
        ttk.Button(bottom, text="Recheck page", command=self.recheck).pack(side="left")
        ttk.Button(bottom, text="Next: export →", command=lambda: self.notebook.select(self.export_tab)).pack(side="right")

        ttk.Label(self.export_tab, text="Save your reviewed batch", font=("Segoe UI", 17, "bold")).pack(anchor="w")
        ttk.Label(self.export_tab, textvariable=self.batch_summary, wraplength=1150).pack(fill="x", pady=14)
        destination = ttk.LabelFrame(self.export_tab, text="Output", padding=14)
        destination.pack(fill="x")
        ttk.Entry(destination, textvariable=self.output, state="readonly").pack(side="left", fill="x", expand=True)
        button = ttk.Button(destination, text="Choose folder…", command=self.choose_output)
        button.pack(side="right", padx=6)
        self.controls.append(button)
        for label, variable, command in [("Also create a ZIP with the same subfolders", self.zip_output, None),
                                         ("Require explicit approval for every selected page", self.require_approval, self.refresh_states)]:
            check = ttk.Checkbutton(self.export_tab, text=label, variable=variable, command=command)
            check.pack(anchor="w", pady=10)
            self.controls.append(check)
        ttk.Label(self.export_tab, text="You receive individual PDFs in the original folder hierarchy, a per-file audit, a folder map, and an optional ZIP.\nUnclear pages are reported, and existing output PDFs are never overwritten.", wraplength=1100).pack(anchor="w", pady=14)
        buttons = ttk.Frame(self.export_tab)
        buttons.pack(fill="x", pady=8)
        self.export_button = ttk.Button(buttons, text="Export processed copies", style="Primary.TButton", command=self.export)
        self.export_button.pack(side="left")
        self.controls.append(self.export_button)
        for label, command in [("Save review report", self.save_review), ("Cancel job", self.cancel.set)]:
            button = ttk.Button(buttons, text=label, command=command)
            button.pack(side="left", padx=7)
            if label != "Cancel job": self.controls.append(button)
        ttk.Separator(self.export_tab).pack(fill="x", pady=20)
        ttk.Label(self.export_tab, text="After export: review and email", font=("Segoe UI", 13, "bold")).pack(anchor="w")
        ttk.Label(self.export_tab, text="Match final PDFs to recipients, preview attachments and explicitly send through Gmail. Export never sends emails automatically.", wraplength=1100).pack(anchor="w", pady=8)
        button = ttk.Button(self.export_tab, text="Open Gmail delivery…", command=self.open_email)
        button.pack(anchor="w")
        self.controls.append(button)
        self.after(100, self.poll)
        self.protocol("WM_DELETE_WINDOW", self.close)

    def close(self):
        if self.email_window and self.email_window.winfo_exists() and self.email_window.busy:
            self.email_window.cancel.set()
            self.status.set("Stopping email delivery after the current message. Wait before closing.")
            return
        if self.busy:
            self.cancel.set()
            self.status.set("Cancelling… wait for the current file to finish before closing.")
        else:
            if self.import_session:
                self.import_session.cleanup()
            self.destroy()

    def choose_source(self):
        path = filedialog.askdirectory(title="Choose unstamped certificates")
        if path:
            if self.import_session:
                self.import_session.cleanup()
                self.import_session = None
            self.source.set(str(Path(path).resolve()))
            self.source_display.set(path)
            suffix = " - signed" if self.operation.get() == "signature" else " - stamped"
            self.output.set(str(Path(path).parent / (Path(path).name + suffix)))
            self.certificates = []
            self.current = None
            self.tree.delete(*self.tree.get_children())
            self.clear_previews()
            self.update_summary()

    def choose_zip(self):
        paths = filedialog.askopenfilenames(title="Choose certificate ZIP batches",
                                           filetypes=[("ZIP archives", "*.zip")])
        if not paths:
            return
        ocr = self.ocr.get()
        operation, label = self.operation.get(), self.field_label.get().strip()
        suffix = " - signed" if self.operation.get() == "signature" else " - stamped"
        output = str(Path(paths[0]).parent / (Path(paths[0]).stem + suffix))
        def run():
            session, root = import_archives(paths,
                lambda a, b, c: self.events.put(("progress", (a, b, c))), self.cancel.is_set)
            self.events.put(("import", (session, root, paths, output)))
            self.scan_files(str(root), output, ocr, operation, label)
        self.work(run)

    def scan_files(self, root, output, ocr, operation="stamp", label=None):
        files = discover(root, output)
        results = []
        for index, path in enumerate(files):
            if self.cancel.is_set():
                break
            results.append(inspect(path, ocr, operation, label))
            self.events.put(("progress", (index + 1, len(files), f"Checking {path.name}")))
        self.events.put(("scan", (results, len(files))))

    def save_review(self):
        if not self.certificates:
            messagebox.showinfo("Scan first", "Scan a folder or import certificate ZIP files first.")
            return
        path = filedialog.asksaveasfilename(title="Save certificate review", defaultextension=".json",
                                          initialfile="certificate-review.json", filetypes=[("JSON report", "*.json")])
        if path:
            try:
                rows = [{"file": str(c.path.resolve().relative_to(Path(self.source.get()).resolve())),
                         "operation": c.operation,
                         "source_sha256": c.digest, "error": c.error,
                         "pages": [asdict(p) for p in c.pages]} for c in self.certificates]
                Path(path).write_text(json.dumps(rows, indent=2), encoding="utf-8")
                self.status.set(f"Review saved: {path}")
            except OSError as exc:
                messagebox.showerror("Could not save review", str(exc))

    def choose_output(self):
        path = filedialog.askdirectory(title="Choose output folder")
        if path:
            self.output.set(path)
            self.update_summary()

    def choose_stamp(self):
        path = filedialog.askopenfilename(filetypes=[("Stamp images", "*.png *.jpg *.jpeg")])
        if path:
            self.stamp.set(path)
            self.preview()

    def choose_signature(self):
        path = filedialog.askopenfilename(title="Select signature image",
                                         filetypes=[("Signature images", "*.png *.jpg *.jpeg")])
        if path:
            self.signature.set(path)
            self.preview()

    def active_image(self):
        return self.signature.get() if self.operation.get() == "signature" else self.stamp.get()

    def clean_background(self, variable):
        if self.busy:
            return
        if not variable.get():
            messagebox.showinfo("Choose image", "Browse to a stamp or signature image first, then click Remove background.")
            return
        if self.background_editor and self.background_editor.winfo_exists():
            self.background_editor.lift()
            return
        from background_editor import BackgroundEditor
        def saved(path):
            variable.set(path)
            self.white.set(False)
            self.status.set("Cleaned transparent PNG selected. Check it on the certificate preview before export.")
            self.preview()
        try:
            self.background_editor = BackgroundEditor(self, variable.get(), saved)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Image cleanup", str(exc))

    def reset_analysis(self):
        if self.busy:
            return
        self.current = None
        self.certificates = []
        self.tree.delete(*self.tree.get_children())
        self.clear_previews()
        self.update_summary()
        self.detail.set("Field settings changed. Scan again to check this module's placement.")
        self.status.set("Choose the matching image and scan again. Blank-space mode searches for clear space; signature mode applies a visible image.")

    def turn_certificate(self, amount):
        items = tuple(i for i in self.file_rows if self.tree.exists(i)) or tuple(i for i in self.tree.get_children() if i.isdigit())
        if not items:
            return
        selected = self.tree.selection()
        index = items.index(selected[0]) if selected else 0
        item = items[max(0, min(len(items) - 1, index + amount))]
        self.tree.selection_set(item)
        self.tree.see(item)
        self.select()

    def set_busy(self, value):
        self.busy = value
        for control in self.controls:
            if isinstance(control, ttk.Combobox):
                control.configure(state="disabled" if value else "readonly")
            else:
                control.configure(state="disabled" if value else "normal")

    def work(self, function):
        if self.busy:
            return
        self.cancel.clear()
        self.set_busy(True)
        def run():
            try:
                function()
            except Exception as exc:
                self.events.put(("error", str(exc)))
            finally:
                self.events.put(("done", None))
        threading.Thread(target=run, daemon=True).start()

    def scan(self):
        if not self.source.get():
            messagebox.showinfo("Choose folder", "Choose the unstamped certificate folder first.")
            return
        root, output, ocr = self.source.get(), self.output.get(), self.ocr.get()
        operation, label = self.operation.get(), self.field_label.get().strip()
        def run():
            self.scan_files(root, output, ocr, operation, label)
        self.work(run)

    def poll(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == "done":
                    self.set_busy(False)
                elif kind == "error":
                    self.status.set(value)
                    messagebox.showerror("Job could not finish", value)
                elif kind == "progress":
                    current, total, message = value
                    self.progress.configure(maximum=max(1, total), value=current)
                    self.status.set(f"{current}/{total} · {message}")
                elif kind == "import":
                    session, root, paths, output = value
                    if self.import_session:
                        self.import_session.cleanup()
                    self.import_session = session
                    self.source.set(str(root))
                    self.source_display.set("; ".join(Path(p).name for p in paths))
                    self.output.set(output)
                    self.current = None
                elif kind == "scan":
                    value, total = value
                    self.certificates = value
                    self.current = None
                    self.clear_previews()
                    self.populate_tree(value)
                    counts = {state: sum(self.certificate_state(c) == state for c in value)
                              for state in ("ready", "review", "occupied", "stamped", "signed", "error")}
                    self.status.set(f"Checked {len(value)}/{total} PDFs · " + " · ".join(f"{k}: {v}" for k, v in counts.items())
                                    + (" · SCAN CANCELLED" if len(value) < total else ""))
                    if value:
                        self.notebook.select(self.review_tab)
                        self.tree.selection_set("0")
                    self.update_summary()
                elif kind == "export":
                    audit, report, archive = value
                    self.last_audit = str(audit)
                    count = sum(r["status"] in ("stamped", "signed") for r in report)
                    self.status.set(f"Exported {count}/{len(report)} PDFs. Report: {audit}")
                    self.update_summary()
                    messagebox.showinfo("Export complete", f"Processed: {count}\nSkipped / errors / cancelled: {len(report) - count}\n\nReport: {audit}"
                                        + (f"\n\nZIP: {archive}" if archive else ""))
                elif kind == "reuse":
                    certificates, report, reference_index, reference_page = value
                    self.certificates = certificates
                    self.populate_tree(certificates)
                    self.tree.selection_set(str(reference_index))
                    self.select()
                    self.page_index = reference_page
                    self.preview()
                    self.refresh_states()
                    approved = sum(row["status"] == "approved" for row in report)
                    review = sum(row["status"] in ("review", "skipped") for row in report)
                    self.status.set(f"Shared slot: approved {approved} additional pages; {review} need review or were skipped. PDFs have not been exported yet.")
                    messagebox.showinfo("Matching slot checked", f"Approved additional pages: {approved}\nReview / skipped: {review}\n\nInspect examples, then use Export. Different layouts and content in the slot are not approved automatically.")
        except queue.Empty:
            pass
        self.after(100, self.poll)

    def select(self, event=None):
        selected = self.tree.selection()
        if selected and selected[0].isdigit():
            self.current = self.certificates[int(selected[0])]
            self.page_index = 0
            self.preview()

    def populate_tree(self, certificates):
        from folder_structure import input_directories
        self.tree.delete(*self.tree.get_children())
        self.file_rows = []
        directories = input_directories(self.source.get(), self.output.get())
        self.folder_count = len(directories)
        for relative in sorted(directories, key=lambda path: (len(Path(path).parts), path.casefold())):
            parent = Path(relative).parent.as_posix()
            self.tree.insert("" if parent == "." else "folder:" + parent, "end",
                             iid="folder:" + relative, text=Path(relative).name, values=("",), open=True)
        root = Path(self.source.get()).resolve()
        for index, cert in enumerate(certificates):
            relative = cert.path.resolve().relative_to(root)
            parent = relative.parent.as_posix()
            state = self.certificate_state(cert)
            self.tree.insert("" if parent == "." else "folder:" + parent, "end", iid=str(index),
                             text=relative.name, values=("area review" if state == "occupied" else state,), tags=(state,))
            self.file_rows.append(str(index))

    def open_email(self):
        if self.busy:
            return
        if self.email_window and self.email_window.winfo_exists():
            self.email_window.lift()
            return
        from email_ui import EmailWindow
        self.email_window = EmailWindow(self, self.output.get(), self.last_audit)

    def certificate_state(self, cert):
        if cert.error:
            return "error"
        states = [cert.pages[i].status for i in selected_pages(cert, self.mode.get())]
        if all(s in ("ready", "approved") for s in states):
            if self.require_approval.get() and any(s == "ready" for s in states):
                return "review"
            return "ready"
        if all(s == "stamped" for s in states):
            return "signed" if cert.operation == "signature" else "stamped"
        if any(s == "occupied" for s in states):
            return "occupied"
        return "review"

    def refresh_states(self):
        for i, cert in enumerate(self.certificates):
            state = self.certificate_state(cert)
            if self.tree.exists(str(i)):
                self.tree.item(str(i), values=("area review" if state == "occupied" else state,), tags=(state,))
        self.update_summary()

    def update_summary(self):
        if not self.certificates:
            self.batch_summary.set("Scan a batch to see readiness totals before export.")
            return
        try:
            counts = batch_preflight(self.certificates, self.source.get(), self.output.get(),
                                     self.mode.get(), self.require_approval.get())
            pages = sum(len(c.pages) for c in self.certificates)
            self.batch_summary.set(f"Batch: {counts['total']} PDFs / {pages} pages · Ready: {counts['ready']} · Needs review: {counts['review']}"
                                   f" · Content review: {counts['occupied']} · Already applied: {counts['already_applied']}"
                                   f" · Errors: {counts['errors']} · Output exists: {counts['existing_output']}")
        except ValueError as exc:
            self.batch_summary.set(str(exc))

    def turn(self, amount):
        if self.current and self.current.pages:
            self.page_index = max(0, min(len(self.current.pages) - 1, self.page_index + amount))
            self.preview()

    def schedule_preview(self):
        if hasattr(self, "preview_timer"):
            self.after_cancel(self.preview_timer)
        self.preview_timer = self.after(200, self.preview)

    def preview(self):
        self.viewer.clear()
        self.render_context = None
        if not self.current:
            return
        if self.current.error or not self.current.pages:
            self.detail.set(self.current.error or "No readable pages.")
            return
        self.page_index = min(self.page_index, len(self.current.pages) - 1)
        placement = self.current.pages[self.page_index]
        try:
            with fitz.open(self.current.path) as doc:
                page = doc[self.page_index]
                if (self.overlay.get() and self.active_image() and placement.rect
                        and placement.status not in ("occupied", "stamped")):
                    apply_stamp(page, placement, stamp_bytes(self.active_image(), self.opacity.get(), self.white.get()))
                self.viewer.show_page(page, placement)
                self.photo, self.render_context = self.viewer.photo, self.viewer.context
                if self.large_window and self.large_window.winfo_exists():
                    self.large_viewer.show_page(page, placement)
                    self.large_window.title(f"Large preview | {self.current.path.name} | Page {self.page_index + 1}/{len(doc)}")
            display_status = "AREA NEEDS REVIEW" if placement.status == "occupied" else "ALREADY APPLIED BY THIS TOOL" if placement.status == "stamped" else placement.status.upper()
            self.detail.set(f"{self.current.path.name} · Page {self.page_index + 1}/{len(self.current.pages)} · {display_status} · {placement.reason}")
        except Exception as exc:
            self.detail.set(f"Preview unavailable: {exc}")

    def clear_previews(self):
        self.viewer.clear()
        self.photo, self.render_context = None, None
        if self.large_window and self.large_window.winfo_exists():
            self.large_viewer.clear()

    def open_large_preview(self):
        if not self.current or self.current.error:
            return
        if self.large_window and self.large_window.winfo_exists():
            self.large_window.lift()
            return
        from pdf_preview import PDFPreview
        self.large_window = tk.Toplevel(self)
        self.large_window.title("Large certificate preview")
        self.large_window.geometry("1200x900")
        try: self.large_window.state("zoomed")
        except tk.TclError: pass
        bar = ttk.Frame(self.large_window, padding=8)
        bar.pack(fill="x")
        for label, command in [("◀ PDF", lambda: self.turn_certificate(-1)), ("PDF ▶", lambda: self.turn_certificate(1)),
                               ("◀ Page", lambda: self.turn(-1)), ("Page ▶", lambda: self.turn(1)),
                               ("Approve placement", self.approve)]:
            ttk.Button(bar, text=label, command=command).pack(side="left", padx=4)
        ttk.Label(self.large_window, textvariable=self.detail, wraplength=1150, padding=8).pack(fill="x")
        self.large_viewer = PDFPreview(self.large_window, self.schedule_preview, self.apply_custom_area)
        self.large_viewer.pack(fill="both", expand=True, padx=10, pady=5)
        self.large_viewer.zoom.set("Fit page")
        self.large_window.update_idletasks()
        self.preview()

    def apply_custom_area(self, rect):
        if self.busy or not self.current or self.current.error:
            return
        existing = self.current.pages[self.page_index]
        if existing.status == "stamped":
            messagebox.showinfo("Already applied", "This tool has already applied an image for this module on this page.")
            return
        with fitz.open(self.current.path) as doc:
            checked = check_area(doc[self.page_index], rect, ignore_underline=self.current.operation == "signature")
        checked.kind = self.current.operation
        if checked.status == "ready":
            checked.status, checked.reason = "review", "Custom area selected. Inspect the image preview, then approve this placement."
        self.current.pages[self.page_index] = checked
        self.preview()
        self.refresh_states()

    def suggest_clear_area(self):
        if self.busy or not self.current or self.current.error:
            return
        if self.current.operation == "signature":
            messagebox.showinfo("Signature placement", "Use the signatory line or draw a reviewed area for the signature.")
            return
        from blank_space import detect_blank_space
        with fitz.open(self.current.path) as doc:
            placement = detect_blank_space(doc[self.page_index])
        placement.kind = self.current.operation
        self.current.pages[self.page_index] = placement
        self.preview()
        self.refresh_states()

    def approve(self):
        if self.busy or not self.current or not self.current.pages:
            return
        p = self.current.pages[self.page_index]
        if p.status == "occupied":
            accepted = messagebox.askyesno("Review artwork / content",
                "This area contains visible content or background artwork. That does not prove there is a stamp.\n\nInspect it in the large preview. Apply your image to this exact area anyway? Original content will remain underneath.")
            if not accepted:
                return
            p.overlap_approved = True
        if p.rect and p.status != "stamped":
            original_reason = p.reason
            p.status, p.reason = "approved", (("Operator explicitly approved content/artwork overlap. " if p.overlap_approved else "Placement approved in preview. ") + "Detection: " + original_reason)
            self.preview()
            self.refresh_states()

    def recheck(self):
        if not self.busy and self.current:
            updated = inspect(self.current.path, self.ocr.get(), self.operation.get(), self.field_label.get().strip())
            self.current.digest, self.current.pages, self.current.error = updated.digest, updated.pages, updated.error
            self.preview()
            self.refresh_states()

    def reuse_slot(self):
        if self.busy or not self.current or self.current.error:
            return
        if self.current.operation == "signature":
            messagebox.showinfo("Stamp slot reuse", "This option reuses stamp placements. Signature fields are checked separately for their signatory roles.")
            return
        if self.current.pages[self.page_index].status != "approved":
            messagebox.showinfo("Approve first", "Place the stamp on this certificate, inspect it and click Approve placement first.")
            return
        from shared_slot import reuse_approved_slot
        reference_index = self.certificates.index(self.current)
        reference_page = self.page_index
        certificates = copy.deepcopy(self.certificates)
        source, mode = self.source.get(), self.mode.get()
        scope = "batch" if self.reuse_scope.get() == "Entire uploaded batch" else "subfolder"
        def run():
            report = reuse_approved_slot(certificates, reference_index, reference_page, source, mode, scope,
                self.cancel.is_set, lambda a,b,c: self.events.put(("progress", (a,b,c))))
            self.events.put(("reuse", (certificates, report, reference_index, reference_page)))
        self.work(run)

    def export(self):
        if not self.certificates or not self.active_image() or not self.output.get():
            messagebox.showinfo("Complete setup", "Scan the folder, choose the image for the selected module, and choose an output folder.")
            return
        try:
            preflight = batch_preflight(self.certificates, self.source.get(), self.output.get(),
                                       self.mode.get(), self.require_approval.get())
        except ValueError as exc:
            messagebox.showerror("Output folder", str(exc))
            return
        if preflight["ready"] == 0:
            self.update_summary()
            messagebox.showinfo("No certificates ready", "Review the batch summary. Approve required pages, correct unclear fields, or choose a fresh output folder.")
            return
        try:
            image = stamp_bytes(self.active_image(), self.opacity.get(), self.white.get())
        except Exception as exc:
            messagebox.showerror("Stamp image", str(exc))
            return
        source, output, mode = self.source.get(), self.output.get(), self.mode.get()
        create_zip = self.zip_output.get()
        certificates = copy.deepcopy(self.certificates)
        if any(c.operation != self.operation.get() for c in certificates):
            messagebox.showinfo("Scan again", "The selected module changed. Scan again before exporting.")
            return
        if self.require_approval.get():
            for cert in certificates:
                for p in cert.pages:
                    if p.status == "ready":
                        p.status, p.reason = "review", "Preview approval is required for this page before export."
        def run():
            result = batch_export(certificates, source, output, image, mode,
                                  lambda a, b, c: self.events.put(("progress", (a, b, c))), self.cancel.is_set)
            audit, report = result
            archive = None
            if create_zip and not self.cancel.is_set():
                archive = package_results(output, report, audit,
                    progress=lambda a, b, c: self.events.put(("progress", (a, b, c))), cancelled=self.cancel.is_set)
            self.events.put(("export", (audit, report, archive)))
        self.work(run)


if __name__ == "__main__":
    App().mainloop()
