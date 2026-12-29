"""Run with python tests/test.py after installing the test dependencies."""
from datetime import datetime
import ctypes as c
import io
import struct
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

from PIL import Image
import arm

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "simulator")]
import build
import device
import graphics
import paper


def expect_error(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("Expected validation failure")


def ui():
    s = Session()
    C.start(s, 0)
    assert not C.expired(s, 59999) and C.expired(s, 60000)
    assert C.expired(s, -1)
    now = 0

    def tap(x, y, changed=True):
        nonlocal now
        now += 300
        assert not C.touch(s, x, y, 1, now)
        assert bool(C.touch(s, x, y, 0, now + 30)) == changed

    tap(53, 342, False)
    tap(54, 478, False)
    tap(704, 342, False)
    tap(54, 342)
    assert s.page == 1
    assert not C.touch(s, 100, 400, 1, now + 60)
    assert not C.touch(s, 100, 400, 0, now + 100)
    assert not s.checked
    tap(100, 400)
    assert s.checked == 1
    assert not C.touch(s, 100, 400, 1, now + 300)
    assert not C.touch(s, 100, 550, 0, now + 320)
    tap(100, 920)
    tap(100, 550)
    tap(100, 710)
    assert s.page == 2 and s.minutes == 45
    tap(100, 920)
    tap(100, 710)
    assert s.page == 3
    tap(100, 400, False)
    tap(100, 920)
    tap(100, 920)
    assert s.page == 4
    tap(100, 400, False)
    C.start(s, 0)
    assert s.page == s.checked == 0 and s.minutes == 25
    for page in range(4):
        s.page = page
        image = frame(s, datetime(2026, 12, 28, 8, 31))
        assert image.mode == "L" and image.size == (WIDTH, HEIGHT)
        assert image.crop((0, 0, WIDTH, 37)).getextrema() == (255, 255)
        assert image.getextrema() == (0, 255)
        pixels = c.create_string_buffer(WIDTH * HEIGHT + 2)
        pixels[0] = pixels[-1] = b"Z"
        C.draw(s, c.byref(pixels, 1), b"Monday, 28 December", b"08:31")
        assert pixels.raw == b"Z" + image.tobytes() + b"Z"
    for swap in range(2):
        for ix in range(2):
            for iy in range(2):
                cal = Calibration(5, 1005, 10, 2010, swap, ix, iy)
                x, y = c.c_int(), c.c_int()
                for rx, ry in [(5, 10), (1005, 2010), (5, 2010), (1005, 10)]:
                    assert C.map_point(c.byref(cal), rx, ry, c.byref(x), c.byref(y))
                    a, b = rx == 1005, ry == 2010
                    assert x.value == ((b if swap else a) ^ ix) * 757
                    assert y.value == ((a if swap else b) ^ iy) * 1023
                assert not C.map_point(c.byref(cal), -1, 10, c.byref(x), c.byref(y))
                cal.xmax = 5
                assert not C.map_point(c.byref(cal), 5, 10, c.byref(x), c.byref(y))
    print("UI bounds, navigation, lifecycle, debounce and calibration passed")


def native_display():
    data = bytearray()
    called = []
    def linux(cpu, code, a, b, c):
        called.append(code)
        if code == 5:
            return 8
        if code == 263:
            cpu.mem_write(b, bytes(8))
        elif code == 4:
            data.extend(cpu.mem_read(b, c))
            return c
        elif code == 2:
            return 42
        elif code == 114:
            cpu.mem_write(b, bytes(4))
            return 42
        else:
            assert code in (143, 6, 10, 20, 104)
        return 0

    args = ("display", "Monday, 28 December", "08:31")
    assert arm.execute("paperos", linux, args) == 0
    assert called.count(2) == 2 and called.count(10) == 1
    image = Image.open(io.BytesIO(data))
    s = Session()
    C.start(s, 0)
    assert image.tobytes() == frame(s, datetime(2026, 12, 28, 8, 31)).tobytes()
    assert arm.execute("paperos", lambda *_: -1, args) == 3
    assert arm.execute("paperos", linux, ("unknown",)) == 2
    print("ARM native PNG matches desktop pixels. Lock rejection passed.")


def transactions():
    for name in ("probe", "paperos"):
        data, manifest = paper.package(name)
        assert paper.parse_manifest(manifest) == (name, device.digest(data), len(data))
        expect_error(lambda: build.inspect_elf(data[:60]))
        expect_error(lambda: paper.parse_manifest(manifest + b"extra"))
    expect_error(lambda: paper.verify_script("../other", manifest))
    expect_error(lambda: device.decode_frame(bytes(768 * 1024 - 1)))
    assert device.decode_frame(bytes(768 * 1024)).size == (758, 1024)
    profile = graphics.profile()
    profile["sessionSeconds"] = 61
    with patch("graphics.json.loads", return_value=profile):
        expect_error(graphics.profile)
    probe = paper.package("probe")[1]
    shell = paper.package("paperos")[1]
    stage = "stage-123456789abc"
    backup = "backup-123456789abc"
    script = paper.switch(stage, shell, probe, backup)
    assert script.index("hash_file " + stage + "/paperos") < script.index("mv current")
    assert "mv " + backup + " current" in script
    with patch("paper.installed", return_value=probe), patch("paper.ssh") as transport:
        paper.deploy("probe", True)
        paper.uninstall(True)
        paper.restore(backup, True)
        transport.assert_not_called()
    print("Integrity, rollback plan, dry runs, capture and profile checks passed")


def native_input():
    events = []
    for x, y in [(100, 400), (100, 920), (100, 920)]:
        events.extend([(3, 57, 0), (3, 53, x), (3, 54, y), (1, 330, 1), (0, 0, 0),
                       (3, 57, -1), (1, 330, 0), (0, 0, 0)])
    log = bytearray()
    time_ms = 0
    def linux(cpu, code, a, b, c):
        nonlocal time_ms
        if code == 5:
            return 8
        if code == 54:
            request = b & 255
            if request == 6:
                cpu.mem_write(c, b"cyttsp\0")
            elif request >= 64:
                limit = {0: 758, 1: 1024, 47: 15, 53: 758, 54: 1024, 57: 16}[request - 64]
                cpu.mem_write(c, struct.pack("<5i", 0, 0, limit, 0, 0))
            else:
                values = {1: (65536,), 32: (11,), 33: (0,) * 10 + (0x6420, 0), 35: (3, 0x2608000)}
                cpu.mem_write(c, struct.pack("<" + "I" * len(values[request]), *values[request]))
        elif code == 263:
            cpu.mem_write(b, struct.pack("<ii", time_ms // 1000, time_ms % 1000 * 1000000))
        elif code == 168:
            if not events:
                time_ms += c
                return 0
            time_ms += 50
            return 1
        elif code == 3:
            cpu.mem_write(b, struct.pack("<iiHHi", 0, 0, *events.pop(0)))
            return 16
        elif code == 4:
            if a == 1:
                log.extend(cpu.mem_read(b, c))
            return c
        elif code == 2:
            return 42
        elif code == 114:
            cpu.mem_write(b, bytes(4))
            return 42
        else:
            assert code in (143, 6, 10, 20, 104)
        return 0

    args = ("shell", "Monday, 28 December", "08:31", "0", "0", "0")
    assert arm.execute("paperos", linux, args) == 0
    assert not events and log.endswith(b"exit\n")
    time_ms = 0
    assert arm.execute("paperos", linux, args) == 0
    assert log.endswith(b"expired\n") and time_ms == 59000
    print("Native evdev replay, explicit exit and timeout passed")


if __name__ == "__main__":
    before = [paper.package(name)[0] for name in ("probe", "paperos")]
    subprocess.run([sys.executable, "tools/build.py"], cwd=ROOT, check=True)
    assert before == [paper.package(name)[0] for name in ("probe", "paperos")]
    print("Rebuild identical")
    from run import C, Session, Calibration, frame, WIDTH, HEIGHT
    arm.probe()
    ui()
    native_display()
    native_input()
    transactions()
