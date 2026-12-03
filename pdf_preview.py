"""Scrollable, zoomable PDF canvas with accurate area selection after panning."""
import tkinter as tk
from tkinter import ttk

import pymupdf as fitz
from PIL import Image, ImageTk


class PDFPreview(ttk.Frame):
    def __init__(self, parent, on_change, on_area, on_expand=None):
        super().__init__(parent)
        self.on_change, self.on_area = on_change, on_area
        self.zoom = tk.StringVar(value="Fit width")
        self.context = None
        self.photo = None
        self.start = None
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(3, 5))
        ttk.Label(bar, text="Zoom").pack(side="left")
        combo = ttk.Combobox(bar, textvariable=self.zoom,
                             values=("Fit width", "Fit page", "100%", "150%", "200%", "300%"),
                             state="readonly", width=10)
        combo.pack(side="left", padx=5)
        combo.bind("<<ComboboxSelected>>", lambda event: self.on_change())
        ttk.Button(bar, text="−", width=3, command=lambda: self.change_zoom(.8)).pack(side="left")
        ttk.Button(bar, text="+", width=3, command=lambda: self.change_zoom(1.25)).pack(side="left", padx=3)
        if on_expand:
            ttk.Button(bar, text="Large preview", command=on_expand).pack(side="right")
        frame = ttk.Frame(self)
        frame.pack(fill="both", expand=True)
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        self.canvas = tk.Canvas(frame, bg="#cbd8e3", highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        ybar = ttk.Scrollbar(frame, orient="vertical", command=self.canvas.yview)
        xbar = ttk.Scrollbar(frame, orient="horizontal", command=self.canvas.xview)
        ybar.grid(row=0, column=1, sticky="ns")
        xbar.grid(row=1, column=0, sticky="ew")
        self.canvas.configure(yscrollcommand=ybar.set, xscrollcommand=xbar.set)
        self.canvas.bind("<Configure>", lambda event: self.on_change())
        self.canvas.bind("<MouseWheel>", self.wheel)
        self.canvas.bind("<ButtonPress-1>", self.drag_start)
        self.canvas.bind("<B1-Motion>", self.drag_move)
        self.canvas.bind("<ButtonRelease-1>", self.drag_end)
        self.canvas.bind("<ButtonPress-2>", lambda e: self.canvas.scan_mark(e.x, e.y))
        self.canvas.bind("<B2-Motion>", lambda e: self.canvas.scan_dragto(e.x, e.y, gain=1))
        ttk.Label(self, text="Scroll to move · Ctrl + wheel to zoom · Drag on the page to choose an area").pack(anchor="w", pady=3)

    def change_zoom(self, factor):
        scale = self.context[0] if self.context else 1
        self.zoom.set(f"{max(25, min(400, round(scale * factor * 100)))}%")
        self.on_change()

    def wheel(self, event):
        if event.state & 4:
            self.change_zoom(1.2 if event.delta > 0 else 1/1.2)
        elif event.state & 1:
            self.canvas.xview_scroll(-1 if event.delta > 0 else 1, "units")
        else:
            self.canvas.yview_scroll(-3 if event.delta > 0 else 3, "units")
        return "break"

    def clear(self):
        self.canvas.delete("all")
        self.context = None

    def show_page(self, page, placement):
        width, height = max(100, self.canvas.winfo_width()), max(100, self.canvas.winfo_height())
        if self.zoom.get() == "Fit page":
            scale = min((width - 24)/page.rect.width, (height - 24)/page.rect.height)
        elif self.zoom.get() == "Fit width":
            scale = (width - 24)/page.rect.width
        else:
            scale = float(self.zoom.get().rstrip("%"))/100
        scale = max(.1, min(4, scale))
        pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
        self.photo = ImageTk.PhotoImage(Image.frombytes("RGB", (pix.width, pix.height), pix.samples), master=self)
        ox, oy = max(12, (width-pix.width)/2), 12
        self.canvas.delete("all")
        self.canvas.create_image(ox, oy, image=self.photo, anchor="nw")
        self.canvas.configure(scrollregion=(0, 0, max(width, pix.width+24), max(height, pix.height+24)))
        self.context = (scale, ox, oy, page.derotation_matrix, page.rect * page.derotation_matrix)
        if placement.rect:
            rect = fitz.Rect(placement.rect) * page.rotation_matrix
            colour = "#b42318" if placement.status == "occupied" else "#118365" if placement.status in ("ready", "approved") else "#d88706"
            self.canvas.create_rectangle(ox+rect.x0*scale, oy+rect.y0*scale,
                                         ox+rect.x1*scale, oy+rect.y1*scale, outline=colour, width=2)

    def page_rect(self, start, end):
        if not self.context:
            return None
        scale, ox, oy, inverse, bounds = self.context
        x0, y0 = start
        x1, y1 = end
        rect = fitz.Rect((min(x0,x1)-ox)/scale, (min(y0,y1)-oy)/scale,
                         (max(x0,x1)-ox)/scale, (max(y0,y1)-oy)/scale) * inverse
        rect &= bounds
        return rect if rect.width >= 18 and rect.height >= 18 else None

    def drag_start(self, event):
        if self.context:
            self.start = (self.canvas.canvasx(event.x), self.canvas.canvasy(event.y))

    def drag_move(self, event):
        if self.start:
            self.canvas.delete("drag")
            self.canvas.create_rectangle(*self.start, self.canvas.canvasx(event.x), self.canvas.canvasy(event.y),
                                         outline="#d88706", width=2, tags="drag")

    def drag_end(self, event):
        if not self.start:
            return
        rect = self.page_rect(self.start, (self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)))
        self.start = None
        self.canvas.delete("drag")
        if rect:
            self.on_area(rect)
