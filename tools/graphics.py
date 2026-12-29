"""Rasterize the bundled font at build time. No font library is needed on the PW1."""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build"


def profile():
    data = json.loads((ROOT / "hardware/kindle-pw1/profile.json").read_text())
    display = data["display"]
    if (display["width"], display["height"], display["stride"], display["rotation"],
        display["format"], display["pan"]) != (758, 1024, 768, 3, "Y8", [0, 0]):
        raise ValueError("Unsupported framebuffer")
    if type(display["reserveTop"]) is not int or not 0 <= display["reserveTop"] <= 48:
        raise ValueError("Invalid reserved area")
    if data["sessionSeconds"] != 60 or data["touch"]["calibration"] is not None:
        raise ValueError("Only the initial safety profile is supported")
    return data


def font_header():
    lines = []
    for name, size, weight in [("small", 26, 450), ("body", 37, 550), ("title", 76, 700)]:
        font = ImageFont.truetype(str(ROOT / "assets/DMSans.ttf"), size)
        font.set_variation_by_axes([min(size, 40), weight])
        pixels = bytearray()
        glyphs = []
        for n in range(32, 127):
            char = chr(n)
            left, top, right, bottom = font.getbbox(char, anchor="ls")
            width, height = right - left, bottom - top
            glyphs.append((len(pixels), left, top, width, height, round(font.getlength(char))))
            if width and height:
                image = Image.new("L", (width, height))
                ImageDraw.Draw(image).text((-left, -top), char, font=font, anchor="ls", fill=255)
                pixels.extend(image.tobytes())
        lines.append(f"static const unsigned char {name}_pixels[] = {{")
        for start in range(0, len(pixels), 32):
            lines.append(",".join(map(str, pixels[start:start+32])) + ",")
        lines.append("};")
        lines.append(f"static const Glyph {name}_glyphs[] = {{")
        lines.extend("{" + ",".join(map(str, glyph)) + "}," for glyph in glyphs)
        lines.append("};")
        lines.append(f"static const Font {name} = {{{name}_pixels, {name}_glyphs}};")
    (OUT / "font.h").write_text("\n".join(lines), encoding="ascii")


def build_graphics():
    from build import compile_c, native
    data = profile()
    (OUT / "profile.h").write_text(
        f'#define RESERVED {data["display"]["reserveTop"]}\n'
        f'#define SESSION {data["sessionSeconds"]}\n', encoding="ascii")
    font_header()
    compile_c(["-target", "x86_64-windows-gnu", "-shared", "-Ibuild", "src/ui.c",
               "-o", str(OUT / "paperos.dll")])
    native("paperos", ["-Ibuild", "src/ui.c", "src/platform/kindle.c", "src/platform/png.c"])
