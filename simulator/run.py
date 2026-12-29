"""Desktop preview using the production C UI. Power and refresh are simulated."""
import argparse
import ctypes as c
from datetime import datetime
from pathlib import Path
import time
import tkinter as tk
from PIL import Image, ImageTk

ROOT = Path(__file__).resolve().parents[1]
WIDTH, HEIGHT = 758, 1024
C = c.CDLL(str(ROOT / "build/paperos.dll"))


class Session(c.Structure):
    _fields_ = [(name, c.c_int) for name in ("page", "minutes", "checked", "down", "last_tap", "started")]


class Calibration(c.Structure):
    _fields_ = [(name, c.c_int) for name in ("xmin", "xmax", "ymin", "ymax", "swap", "invert_x", "invert_y")]


C.start.argtypes = [c.POINTER(Session), c.c_int]
C.start.restype = None
C.draw.argtypes = [c.POINTER(Session), c.c_void_p, c.c_char_p, c.c_char_p]
C.draw.restype = None
C.touch.argtypes = [c.POINTER(Session), c.c_int, c.c_int, c.c_int, c.c_int]
C.expired.argtypes = [c.POINTER(Session), c.c_int]


def frame(session, stamp):
    pixels = c.create_string_buffer(WIDTH * HEIGHT)
    C.draw(session, pixels, stamp.strftime("%A, %d %B").encode("ascii", "replace"),
           stamp.strftime("%H:%M").encode("ascii"))
    return Image.frombytes("L", (WIDTH, HEIGHT), pixels.raw)


class Preview:
    def __init__(self, root, scale):
        self.root = root
        self.size = (round(WIDTH * scale), round(HEIGHT * scale))
        self.panel = tk.Label(root, borderwidth=0, highlightthickness=0, padx=0, pady=0)
        self.panel.pack()
        self.status = tk.Label(root, font=("Segoe UI", 10))
        self.status.pack()
        self.session = Session()
        self.started = time.monotonic()
        self.refreshes = 0
        C.start(self.session, 0)
        for binding, pressed in [("<ButtonPress-1>", 1), ("<ButtonRelease-1>", 0)]:
            self.panel.bind(binding, lambda event, p=pressed: self.input(event, p))
        self.refresh()
        self.tick()

    def elapsed(self):
        return int((time.monotonic() - self.started) * 1000)

    def input(self, event, pressed):
        x = event.x * WIDTH // self.size[0]
        y = event.y * HEIGHT // self.size[1]
        if C.touch(self.session, x, y, pressed, self.elapsed()):
            if self.session.page == 4:
                self.root.destroy()
            else:
                self.refresh()

    def refresh(self):
        image = frame(self.session, datetime.now()).resize(self.size, Image.Resampling.LANCZOS)
        self.photo = ImageTk.PhotoImage(image)
        self.panel.configure(image=self.photo)
        self.refreshes += 1

    def tick(self):
        now = self.elapsed()
        if C.expired(self.session, now):
            self.root.destroy()
            return
        self.status.config(text=f"Simulated display, touch and power   |   Refresh {self.refreshes}   |   {60 - now // 1000}s")
        self.root.after(250, self.tick)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scale", type=float, default=0.72)
    parser.add_argument("--snapshot", type=Path)
    args = parser.parse_args()
    if not 0.4 <= args.scale <= 2:
        parser.error("Scale must be between 0.4 and 2")
    if args.snapshot:
        session = Session()
        C.start(session, 0)
        frame(session, datetime.now()).save(args.snapshot)
        return
    root = tk.Tk()
    root.title("PaperOS simulator")
    root.resizable(False, False)
    Preview(root, args.scale)
    root.mainloop()


if __name__ == "__main__":
    main()
