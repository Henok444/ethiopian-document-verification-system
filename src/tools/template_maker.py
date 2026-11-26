"""Desktop app for drawing a document template with the mouse.

    uv run python -m src.tools.template_maker

Choose the document and page shape, open an image (it is rectified the same
way the pipeline does), pick a field and drag its box, repeat for each field,
name the template, and save. The same can be done in the Streamlit UI.
"""

import sys

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
except ModuleNotFoundError:
    sys.exit("tkinter is not installed. On Ubuntu: sudo apt install python3-tk")

import cv2
from PIL import Image, ImageTk

from src.cv.rectifier import rectify_document
from src.cv.templates import (
    PAGE_SIZES,
    Document,
    Template,
    list_templates,
    normalize_box,
    save_template,
    template_path,
)
from src.extraction.extract import FIELD_LABELS, FIELDS

MAX_VIEW = (1000, 700)
DEFAULT_PAGE = {Document.ID_CARD: "id_card", Document.LAND_CERTIFICATE: "a4_landscape"}


class TemplateMaker:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("Template maker")
        self.page = None  # rectified image (BGR)
        self.scale = 1.0
        self.start = None
        self.drag_rect = None
        self.boxes: dict[str, tuple[float, float, float, float]] = {}
        self.photo = None

        bar = ttk.Frame(root, padding=6)
        bar.pack(fill="x")
        ttk.Label(bar, text="Document").pack(side="left")
        self.document = ttk.Combobox(
            bar, values=[d.value for d in Document], state="readonly", width=16
        )
        self.document.current(0)
        self.document.bind("<<ComboboxSelected>>", self.on_document)
        self.document.pack(side="left", padx=4)
        ttk.Label(bar, text="Page shape").pack(side="left", padx=(12, 0))
        self.page_shape = ttk.Combobox(
            bar, values=list(PAGE_SIZES), state="readonly", width=14
        )
        self.page_shape.set("id_card")
        self.page_shape.pack(side="left", padx=4)
        ttk.Button(bar, text="Open image…", command=self.open_image).pack(
            side="left", padx=12
        )
        self.file_label = ttk.Label(bar, text="No image open")
        self.file_label.pack(side="left")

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
        ttk.Label(form, text="Field to draw").pack(anchor="w")
        self.field = ttk.Combobox(form, state="readonly", width=28)
        self.field.pack(anchor="w", pady=(0, 8))
        ttk.Label(form, text="Boxes drawn").pack(anchor="w")
        self.drawn = tk.Listbox(form, width=32, height=8)
        self.drawn.pack(anchor="w")
        ttk.Button(form, text="Remove selected box", command=self.remove_box).pack(
            anchor="w", pady=(4, 12)
        )
        ttk.Label(form, text="Template name").pack(anchor="w")
        self.name = ttk.Entry(form, width=32)
        self.name.pack(anchor="w", pady=(0, 8))
        ttk.Button(form, text="Save template", command=self.save).pack(anchor="w")
        self.status = ttk.Label(form, text="", wraplength=240, foreground="#063")
        self.status.pack(anchor="w", pady=8)
        ttk.Label(form, text="Existing templates").pack(anchor="w", pady=(12, 0))
        self.existing = tk.Listbox(form, width=32, height=10)
        self.existing.pack(anchor="w")
        self.on_document()

    def current_document(self) -> Document:
        return Document(self.document.get())

    def on_document(self, _event=None) -> None:
        document = self.current_document()
        self.field.config(values=[f"{f} — {FIELD_LABELS[f]}" for f in FIELDS[document]])
        self.field.current(0)
        self.page_shape.set(DEFAULT_PAGE[document])
        self.boxes.clear()
        self.refresh()

    def refresh(self) -> None:
        self.drawn.delete(0, "end")
        for field in self.boxes:
            self.drawn.insert("end", field)
        self.existing.delete(0, "end")
        for name in list_templates(self.current_document()):
            self.existing.insert("end", name)
        self.redraw()

    def redraw(self) -> None:
        if self.page is None:
            return
        self.canvas.delete("box")
        h, w = self.page.shape[:2]
        for field, (x1, y1, x2, y2) in self.boxes.items():
            coords = [x1 * w * self.scale, y1 * h * self.scale]
            coords += [x2 * w * self.scale, y2 * h * self.scale]
            self.canvas.create_rectangle(*coords, outline="red", width=2, tags="box")
            self.canvas.create_text(
                coords[0] + 3,
                coords[1] - 8,
                text=field,
                anchor="w",
                fill="red",
                tags="box",
            )

    def open_image(self) -> None:
        path = filedialog.askopenfilename(
            title="Choose a document image",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.webp *.bmp"), ("All", "*")],
        )
        if not path:
            return
        image = cv2.imread(path)
        if image is None:
            messagebox.showerror("Can't open", f"Could not read {path}")
            return
        rectified = rectify_document(image, *PAGE_SIZES[self.page_shape.get()])
        self.page = rectified.warped
        rgb = Image.fromarray(cv2.cvtColor(self.page, cv2.COLOR_BGR2RGB))
        self.scale = min(MAX_VIEW[0] / rgb.width, MAX_VIEW[1] / rgb.height, 1.0)
        view = rgb.resize(
            (round(rgb.width * self.scale), round(rgb.height * self.scale))
        )
        self.photo = ImageTk.PhotoImage(view)
        self.canvas.delete("all")
        self.canvas.config(width=view.width, height=view.height)
        self.canvas.create_image(0, 0, image=self.photo, anchor="nw")
        corners = "corners found" if rectified.corners_found else "NO corners: resized"
        self.file_label.config(text=f"{path.rsplit('/', 1)[-1]} ({corners})")
        self.boxes.clear()
        self.refresh()

    def on_press(self, event) -> None:
        if self.page is None:
            return
        self.start = (event.x, event.y)
        self.drag_rect = self.canvas.create_rectangle(
            event.x, event.y, event.x, event.y, outline="blue", width=2
        )

    def on_drag(self, event) -> None:
        if self.start and self.drag_rect:
            self.canvas.coords(self.drag_rect, *self.start, event.x, event.y)

    def on_release(self, event) -> None:
        if not self.start:
            return
        self.canvas.delete(self.drag_rect)
        h, w = self.page.shape[:2]
        x1, y1, x2, y2 = (v / self.scale for v in (*self.start, event.x, event.y))
        self.start = None
        try:
            box = normalize_box(x1, y1, x2, y2, w, h)
        except ValueError:
            return
        field = self.field.get().split(" — ")[0]
        self.boxes[field] = box
        self.status.config(text=f"Box set for {field}")
        self.refresh()

    def remove_box(self) -> None:
        for index in reversed(self.drawn.curselection()):
            self.boxes.pop(self.drawn.get(index), None)
        self.refresh()

    def save(self) -> None:
        name = self.name.get().strip()
        if self.page is None or not self.boxes:
            messagebox.showwarning("Nothing to save", "Open an image and draw boxes.")
            return
        if not name:
            messagebox.showwarning("Missing name", "Enter the template name.")
            return
        document = self.current_document()
        if template_path(document, name).exists() and not messagebox.askyesno(
            "Replace template?",
            f"A {document.value} template '{name}' exists. Replace?",
        ):
            return
        h, w = self.page.shape[:2]
        saved = save_template(Template(name, document, (w, h), dict(self.boxes)))
        self.status.config(text=f"Saved {saved.name}")
        self.refresh()


def main() -> None:
    root = tk.Tk()
    TemplateMaker(root)
    root.mainloop()


if __name__ == "__main__":
    main()
