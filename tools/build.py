"""Build only local artifacts. A successful build never authorizes device execution."""
import argparse
import hashlib
import os
from pathlib import Path
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build"
ZIG = os.environ.get("PAPEROS_ZIG", str(ROOT / "zig-windows-x86_64-0.13.0/zig.exe"))


def inspect_elf(data):
    if len(data) < 52 or data[:7] != b"\x7fELF\x01\x01\x01":
        raise ValueError("Expected little-endian ELF32")
    kind, machine, version, entry, offset, _, flags, header, step, count = struct.unpack_from(
        "<HHIIIIIHHH", data, 16)
    if (kind, machine, version, header, step) != (2, 40, 1, 52, 32):
        raise ValueError("Expected ARM executable")
    if flags >> 24 != 5 or flags & 0x400 or entry % 4 or not 1 <= count <= 16:
        raise ValueError("Expected ARM EABI5, soft-float, ARM entry")
    if offset + count * step > len(data):
        raise ValueError("Truncated program headers")
    executable = False
    for index in range(count):
        tag, start, address, _, size, memory, permissions, _ = struct.unpack_from(
            "<8I", data, offset + step * index)
        if tag in (2, 3):
            raise ValueError("Dynamic linkage")
        if tag == 1:
            if size > memory or start + size > len(data) or permissions & 3 == 3:
                raise ValueError("Invalid load segment")
            executable |= bool(permissions & 1 and address <= entry < address + size)
    if not executable:
        raise ValueError("Entry outside executable segment")


def compile_c(args):
    subprocess.run([ZIG, "cc", "-Wall", "-Wextra", "-Werror", "-std=c11", "-Os",
                    "-g0", *args], cwd=ROOT, check=True,
                   env=dict(os.environ, ZIG_GLOBAL_CACHE_DIR=str(OUT / "zig-cache")))


def native(name, sources):
    output = OUT / name
    compile_c(["-target", "arm-linux-musleabi", "-mcpu=cortex_a8-neon", "-marm",
               "-mfloat-abi=soft", "-fno-vectorize", "-fno-slp-vectorize",
               "-ffreestanding", "-fno-stack-protector",
               "-fno-builtin", "-nostdlib", "-static", "-no-pie", "-Wl,--build-id=none",
               "-Wl,-s", "-Wl,-e,_start", "src/platform/start.S", *sources, "-o", str(output)])
    data = output.read_bytes()
    inspect_elf(data)
    print(name, len(data), "bytes", hashlib.sha256(data).hexdigest())


def build(probe_only=False):
    if subprocess.check_output([ZIG, "version"]).strip() != b"0.13.0":
        raise ValueError("Requires Zig 0.13.0")
    OUT.mkdir(exist_ok=True)
    native("probe", ["src/probe.c"])
    if not probe_only:
        from graphics import build_graphics
        build_graphics()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--probe-only", action="store_true")
    build(parser.parse_args().probe_only)
