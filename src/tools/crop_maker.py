"""Desktop app for cutting named crops out of an image with the mouse.

    uv run python -m src.tools.crop_maker

Open an image, choose the output folder, and drag a box around each piece of
text. For every box a dialog asks for its name (and, optionally, the text it
contains); the crop is saved straight away as <name>.png, and the text goes
into the folder's labels.csv (file,text). "Make zip" packs the folder for the
crop experiments in Colab. The image is used as it is (not rectified).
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

from src.tools.crop_dataset import (
    make_zip,
    next_name,
    read_labels,
    remove_crop,
    safe_name,
    save_crop,
)

MAX_VIEW = (1000, 700)
DEFAULT_OUT = Path("data") / "crop_dataset"  # data/ is git-ignored


class CropDialog(tk.Toplevel):
    """Asks for the crop's name and optional text; result is None if cancelled."""

    def __init__(self, parent: tk.Tk, default_name: str):
        super().__init__(parent)
        self.title("Name this crop")
        self.transient(parent)
        self.resizable(False, False)
        self.result: tuple[str, str] | None = None

        frame = ttk.Frame(self, padding=10)
        frame.pack(fill="both")
        ttk.Label(frame, text="Name (file name)").grid(row=0, column=0, sticky="w")
        self.name = ttk.Entry(frame, width=40)
        self.name.insert(0, default_name)
        self.name.grid(row=1, column=0, sticky="we", pady=(0, 8))
        ttk.Label(frame, text="Text in the crop (optional, goes to labels.csv)").grid(
            row=2, column=0, sticky="w"
        )
        self.text = ttk.Entry(frame, width=40, font=("Noto Sans Ethiopic", 12))
        self.text.grid(row=3, column=0, sticky="we", pady=(0, 10))
        buttons = ttk.Frame(frame)
        buttons.grid(row=4, column=0, sticky="e")
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="right")
        ttk.Button(buttons, text="Save crop", command=self.ok).pack(
            side="right", padx=6
        )

        self.bind("<Return>", lambda _e: self.ok())
        self.bind("<Escape>", lambda _e: self.destroy())
        self.name.select_range(0, "end")
        self.name.focus_set()
        self.grab_set()
        self.wait_window()

    def ok(self) -> None:
        self.result = (self.name.get(), self.text.get())
        self.destroy()


class CropMaker:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("Crop maker")
        self.image = None  # original image (BGR), crops are cut from it
        self.image_name = ""
        self.scale = 1.0
        self.start = None
        self.drag_rect = None
        self.photo = None
        self.out_dir = DEFAULT_OUT
        self.drawn: dict[str, tuple[int, int, int, int]] = {}  # file -> pixel box

        bar = ttk.Frame(root, padding=6)
        bar.pack(fill="x")
        ttk.Button(bar, text="Open image…", command=self.open_image).pack(side="left")
        self.file_label = ttk.Label(bar, text="No image open")
        self.file_label.pack(side="left", padx=8)
        ttk.Button(bar, text="Output folder…", command=self.choose_folder).pack(
            side="left", padx=(16, 0)
        )
        self.folder_label = ttk.Label(bar, text=str(self.out_dir))
        self.folder_label.pack(side="left", padx=8)
        ttk.Label(bar, text="Padding (px)").pack(side="left", padx=(16, 0))
        self.pad = tk.Spinbox(bar, from_=0, to=50, width=4)
        self.pad.delete(0, "end")
        self.pad.insert(0, "4")
        self.pad.pack(side="left", padx=4)

        body = ttk.Frame(root, padding=6)
        body.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(
            body, width=MAX_VIEW[0], height=MAX_VIEW[1], bg="#ddd", cursor="cross"
        )
        self.canvas.pack(side="left")
        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)

        side = ttk.Frame(body, padding=(12, 0))
        side.pack(side="left", fill="y")
        ttk.Label(side, text="Crops in the folder (name — text)").pack(anchor="w")
        self.listing = tk.Listbox(side, width=44, height=22)
        self.listing.pack(anchor="w")
        ttk.Button(side, text="Delete selected crop", command=self.delete_crop).pack(
            anchor="w", pady=(4, 12)
        )
        ttk.Button(side, text="Make zip for Colab", command=self.zip_folder).pack(
            anchor="w"
        )
        self.status = ttk.Label(side, text="", wraplength=300, foreground="#063")
        self.status.pack(anchor="w", pady=8)
        self.refresh()

    # --- folder and listing ---------------------------------------------------------

    def choose_folder(self) -> None:
        folder = filedialog.askdirectory(
            title="Folder for the crops", initialdir=str(self.out_dir.parent)
        )
        if folder:
            self.out_dir = Path(folder)
            self.folder_label.config(text=str(self.out_dir))
            self.refresh()

    def refresh(self) -> None:
        self.listing.delete(0, "end")
        labels = read_labels(self.out_dir) if self.out_dir.exists() else {}
        for file, text in sorted(labels.items()):
            self.listing.insert("end", f"{file} — {text}" if text else file)
        self.redraw()

    # --- image ------------------------------------------------------------------------

    def open_image(self) -> None:
        path = filedialog.askopenfilename(
            title="Choose an image",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.webp *.bmp"), ("All", "*")],
        )
        if not path:
            return
        image = cv2.imread(path)
        if image is None:
            messagebox.showerror("Can't open", f"Could not read {path}")
            return
        self.image, self.image_name = image, Path(path).name
        rgb = Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
        self.scale = min(MAX_VIEW[0] / rgb.width, MAX_VIEW[1] / rgb.height, 1.0)
        view = rgb.resize(
            (round(rgb.width * self.scale), round(rgb.height * self.scale))
        )
        self.photo = ImageTk.PhotoImage(view)
        self.canvas.delete("all")
        self.canvas.config(width=view.width, height=view.height)
        self.canvas.create_image(0, 0, image=self.photo, anchor="nw")
        self.file_label.config(text=f"{self.image_name} ({rgb.width}×{rgb.height})")
        self.drawn.clear()
        self.refresh()

    def redraw(self) -> None:
        self.canvas.delete("box")
        for file, (x1, y1, x2, y2) in self.drawn.items():
            coords = [v * self.scale for v in (x1, y1, x2, y2)]
            self.canvas.create_rectangle(*coords, outline="red", width=2, tags="box")
            self.canvas.create_text(
                coords[0] + 3,
                coords[1] - 8,
                text=file.removesuffix(".png"),
                anchor="w",
                fill="red",
                tags="box",
            )

    # --- drawing ----------------------------------------------------------------------

    def on_press(self, event) -> None:
        if self.image is None:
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
        box = tuple(round(v / self.scale) for v in (*self.start, event.x, event.y))
        self.start = None
        if abs(box[2] - box[0]) < 3 or abs(box[3] - box[1]) < 3:
            self.canvas.delete(self.drag_rect)
            return  # a click, not a box
        self.save_box(box)
        self.canvas.delete(self.drag_rect)

    def save_box(self, box: tuple[int, int, int, int]) -> None:
        dialog = CropDialog(self.root, next_name(self.out_dir))
        if dialog.result is None:
            return
        name, text = dialog.result
        try:
            file = safe_name(name)
        except ValueError as err:
            messagebox.showwarning("Missing name", str(err))
            return
        if (self.out_dir / file).exists() and not messagebox.askyesno(
            "Replace crop?", f"{file} already exists in the folder. Replace it?"
        ):
            return
        try:
            pad = int(self.pad.get())
        except ValueError:
            pad = 0
        try:
            path = save_crop(self.image, box, self.out_dir, name, text, pad)
        except (ValueError, OSError) as err:
            messagebox.showerror("Not saved", str(err))
            return
        self.drawn[path.name] = box
        self.status.config(text=f"Saved {path}")
        self.refresh()

    # --- actions ----------------------------------------------------------------------

    def delete_crop(self) -> None:
        for index in reversed(self.listing.curselection()):
            file = self.listing.get(index).split(" — ")[0]
            if messagebox.askyesno("Delete crop?", f"Delete {file} and its label?"):
                remove_crop(self.out_dir, file)
                self.drawn.pop(file, None)
        self.refresh()

    def zip_folder(self) -> None:
        if not read_labels(self.out_dir):
            messagebox.showwarning("Nothing to zip", "Save some crops first.")
            return
        missing = [f for f, t in read_labels(self.out_dir).items() if not t]
        if missing and not messagebox.askyesno(
            "Crops without text",
            f"{len(missing)} crop(s) have no text in labels.csv; the experiments "
            "skip those. Make the zip anyway?",
        ):
            return
        target = make_zip(self.out_dir)
        self.status.config(text=f"Zip ready: {target}")


def main() -> None:
    root = tk.Tk()
    CropMaker(root)
    root.mainloop()


if __name__ == "__main__":
    main()
