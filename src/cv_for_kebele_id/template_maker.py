"""Desktop app for creating a kebele ID template.

    uv run python -m src.cv_for_kebele_id.template_maker

Open an ID card image, drag a box around the holder's name, enter the kebele and
the script the name is written in, and save. The template appears in the API's
kebele list straight away.
"""

import sys
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
except ModuleNotFoundError:
    sys.exit("tkinter is not installed. On Ubuntu: sudo apt install python3-tk")

import cv2
from PIL import Image, ImageTk

from src.cv_for_kebele_id.templates import (
    KebeleTemplate,
    Script,
    list_kebeles,
    normalize_box,
    save_template,
    template_path,
)

MAX_VIEW = (1000, 700)
SCRIPTS = {"Ge'ez (Amharic)": Script.GEEZ, "Latin (Afaan Oromo)": Script.LATIN}


class TemplateMaker:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("Kebele ID template maker")
        self.image_size: tuple[int, int] | None = None  # original (width, height)
        self.scale = 1.0
        self.start: tuple[int, int] | None = None
        self.box: tuple[int, int, int, int] | None = None  # canvas pixels
        self.rect = None
        self.photo = None

        bar = ttk.Frame(root, padding=6)
        bar.pack(fill="x")
        ttk.Button(bar, text="Open image…", command=self.open_image).pack(side="left")
        self.file_label = ttk.Label(bar, text="No image open")
        self.file_label.pack(side="left", padx=8)

        body = ttk.Frame(root, padding=6)
        body.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(
            body, width=MAX_VIEW[0], height=MAX_VIEW[1], bg="#ddd", cursor="cross"
        )
        self.canvas.pack(side="left")
        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)

        form = ttk.Frame(body, padding=(12, 0))
        form.pack(side="left", fill="y")
        ttk.Label(form, text="1. Open an ID image\n2. Drag a box around the name").pack(
            anchor="w", pady=(0, 12)
        )
        ttk.Label(form, text="Kebele").pack(anchor="w")
        self.kebele = ttk.Entry(form, width=32)
        self.kebele.pack(anchor="w", pady=(0, 8))
        ttk.Label(form, text="Script of the name").pack(anchor="w")
        self.script = ttk.Combobox(
            form, values=list(SCRIPTS), state="readonly", width=29
        )
        self.script.current(0)
        self.script.pack(anchor="w", pady=(0, 12))
        ttk.Button(form, text="Save template", command=self.save).pack(anchor="w")
        self.status = ttk.Label(form, text="", wraplength=240, foreground="#063")
        self.status.pack(anchor="w", pady=8)
        ttk.Label(form, text="Kebeles with a template").pack(anchor="w", pady=(16, 0))
        self.existing = tk.Listbox(form, width=32, height=14)
        self.existing.pack(anchor="w")
        self.refresh_existing()

    def refresh_existing(self) -> None:
        self.existing.delete(0, "end")
        for name in list_kebeles():
            self.existing.insert("end", name)

    def open_image(self) -> None:
        path = filedialog.askopenfilename(
            title="Choose an ID card image",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.webp *.bmp"), ("All", "*")],
        )
        if not path:
            return
        bgr = cv2.imread(path)  # same loader as the pipeline, so boxes line up
        if bgr is None:
            messagebox.showerror("Can't open", f"Could not read {path}")
            return
        image = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
        self.image_size = image.size
        self.scale = min(MAX_VIEW[0] / image.width, MAX_VIEW[1] / image.height, 1.0)
        view = image.resize(
            (round(image.width * self.scale), round(image.height * self.scale))
        )
        self.photo = ImageTk.PhotoImage(view)
        self.canvas.delete("all")
        self.canvas.config(width=view.width, height=view.height)
        self.canvas.create_image(0, 0, image=self.photo, anchor="nw")
        self.box = self.rect = None
        self.file_label.config(text=Path(path).name)
        self.status.config(text="Drag a box around the name.")

    def on_press(self, event) -> None:
        if self.image_size is None:
            return
        self.start = (event.x, event.y)
        if self.rect:
            self.canvas.delete(self.rect)
        self.rect = self.canvas.create_rectangle(
            event.x, event.y, event.x, event.y, outline="red", width=2
        )

    def on_drag(self, event) -> None:
        if self.start and self.rect:
            self.canvas.coords(self.rect, *self.start, event.x, event.y)

    def on_release(self, event) -> None:
        if self.start:
            self.box = (*self.start, event.x, event.y)
            self.start = None

    def save(self) -> None:
        kebele = self.kebele.get().strip()
        if self.image_size is None or self.box is None:
            messagebox.showwarning(
                "Missing box", "Open an image and draw the name box."
            )
            return
        if not kebele:
            messagebox.showwarning("Missing kebele", "Enter the kebele name.")
            return
        x1, y1, x2, y2 = (v / self.scale for v in self.box)
        try:
            box = normalize_box(x1, y1, x2, y2, *self.image_size)
        except ValueError as err:
            messagebox.showwarning("Box too small", str(err))
            return
        path = template_path(kebele)
        if path.exists() and not messagebox.askyesno(
            "Replace template?", f"A template for '{kebele}' exists. Replace it?"
        ):
            return
        saved = save_template(
            KebeleTemplate(
                kebele=kebele, script=SCRIPTS[self.script.get()], name_box=box
            )
        )
        self.status.config(text=f"Saved {saved.name}")
        self.refresh_existing()


def main() -> None:
    root = tk.Tk()
    TemplateMaker(root)
    root.mainloop()


if __name__ == "__main__":
    main()
