"""Before/after stamp cleanup workspace; original image is never overwritten."""
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageDraw, ImageTk
from image_background import read_image, remove_background


class BackgroundEditor(tk.Toplevel):
    def __init__(self, parent, path, on_saved):
        original = read_image(path)
        super().__init__(parent)
        self.title("Remove image background | Cert Stamp Pro")
        self.geometry("1050x650")
        self.minsize(850, 550)
        self.original_path = Path(path).resolve()
        self.original = original
        self.cleaned = None
        self.on_saved = on_saved
        self.mode = tk.StringVar(value="white")
        self.strength = tk.DoubleVar(value=35)
        self.message = tk.StringVar()
        self.photos = []
        ttk.Label(self, text="Remove the paper background", font=("Segoe UI", 16, "bold"), padding=12).pack(anchor="w")
        ttk.Label(self, text="Compare the original with the cleaned image. Checkerboard squares show transparency. Your original stays unchanged.", padding=(12,0)).pack(anchor="w")
        bar = ttk.Frame(self, padding=12)
        bar.pack(fill="x")
        for text, value in [("White / off-white paper", "white"), ("Detect uniform border colour", "border")]:
            ttk.Radiobutton(bar, text=text, variable=self.mode, value=value, command=self.schedule).pack(side="left", padx=8)
        ttk.Label(bar, text="Removal strength").pack(side="left", padx=(20,5))
        ttk.Scale(bar, from_=0, to=120, variable=self.strength, command=lambda v: self.schedule()).pack(side="left", fill="x", expand=True)
        previews = ttk.Frame(self, padding=12)
        previews.pack(fill="both", expand=True)
        previews.columnconfigure(0, weight=1)
        previews.columnconfigure(1, weight=1)
        previews.rowconfigure(1, weight=1)
        ttk.Label(previews, text="Original").grid(row=0, column=0)
        ttk.Label(previews, text="Cleaned — transparent background").grid(row=0, column=1)
        self.canvases = [tk.Canvas(previews, bg="#e4e9ed", highlightthickness=1) for _ in range(2)]
        for index, canvas in enumerate(self.canvases):
            canvas.grid(row=1, column=index, sticky="nsew", padx=5, pady=5)
            canvas.bind("<Configure>", lambda event: self.schedule())
        ttk.Label(self, text="High strength can remove pale ink. Uniform backgrounds work best; busy photographs may need separate editing.", padding=(12,4)).pack(anchor="w")
        ttk.Label(self, textvariable=self.message, padding=(12,4)).pack(anchor="w")
        bar = ttk.Frame(self, padding=12)
        bar.pack(fill="x")
        ttk.Button(bar, text="Cancel", command=self.destroy).pack(side="right")
        self.save_button = ttk.Button(bar, text="Save transparent PNG & use", command=self.save)
        self.save_button.pack(side="right", padx=8)
        self.timer = self.after(150, self.refresh)

    def destroy(self):
        if hasattr(self, "timer"):
            try: self.after_cancel(self.timer)
            except tk.TclError: pass
        super().destroy()

    def schedule(self):
        if hasattr(self, "timer"):
            self.after_cancel(self.timer)
        self.timer = self.after(180, self.refresh)

    def refresh(self):
        try:
            self.cleaned = remove_background(self.original, round(self.strength.get()), self.mode.get())
            self.message.set("Preview ready. Save as PNG to retain transparency, then inspect the stamp on a certificate.")
            self.save_button.configure(state="normal")
        except ValueError as exc:
            self.cleaned = None
            self.message.set(str(exc))
            self.save_button.configure(state="disabled")
        self.photos = []
        for canvas, image in zip(self.canvases, (self.original, self.cleaned)):
            canvas.delete("all")
            if image is None:
                continue
            width, height = max(100, canvas.winfo_width()-16), max(100, canvas.winfo_height()-16)
            thumb = image.copy()
            thumb.thumbnail((width, height), Image.Resampling.LANCZOS)
            board = Image.new("RGBA", thumb.size, "#ffffff")
            draw = ImageDraw.Draw(board)
            for y in range(0, thumb.height, 14):
                for x in range(0, thumb.width, 14):
                    if (x//14 + y//14) % 2:
                        draw.rectangle((x,y,x+13,y+13), fill="#c9d1da")
            board.alpha_composite(thumb)
            photo = ImageTk.PhotoImage(board, master=self)
            self.photos.append(photo)
            canvas.create_image(max(100,canvas.winfo_width())/2, max(100,canvas.winfo_height())/2, image=photo)

    def save(self):
        if self.cleaned is None:
            return
        path = filedialog.asksaveasfilename(parent=self, title="Save cleaned stamp",
            initialfile=self.original_path.stem + "-cleaned.png", defaultextension=".png", filetypes=[("Transparent PNG", "*.png")])
        if not path:
            return
        target = Path(path).resolve()
        if target == self.original_path:
            messagebox.showerror("Keep original", "Choose a new PNG filename so the original is preserved.", parent=self)
            return
        if target.suffix.lower() != ".png":
            messagebox.showerror("PNG required", "Save as .png to preserve the transparent background.", parent=self)
            return
        try:
            self.cleaned.save(target, format="PNG")
            self.on_saved(str(target))
            self.destroy()
        except OSError as exc:
            messagebox.showerror("Could not save", str(exc), parent=self)
