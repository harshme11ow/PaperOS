"""Strict read-only PW1 checks and bounded SSH transport."""
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PROFILE = json.loads((ROOT / "hardware/kindle-pw1/profile.json").read_text())
EVIDENCE = ROOT / "evidence"


def ssh(script, data=None, timeout=20):
    args = ["ssh.exe", "-T", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
            "-o", "HostKeyAlgorithms=ssh-ed25519", "-o", "ConnectTimeout=8",
            "lockit-paper", "set -e\n" + script]
    try:
        result = subprocess.run(args, input=data or b"", capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("SSH operation exceeded its deadline. Check state before retrying.") from exc
    if result.returncode:
        if result.returncode == 255:
            if b"Connection timed out" in result.stderr:
                raise RuntimeError("SSH connection timed out before command completion.")
            if b"Host key verification failed" in result.stderr:
                raise RuntimeError("Host key verification failed. Check the pinned host key.")
            raise RuntimeError("SSH transport or authentication failed. Check device state.")
        detail = result.stdout.decode("ascii", "replace")[:512] if script.endswith((" sample", " info")) else ""
        raise RuntimeError(f"SSH or remote command failed ({result.returncode}). {detail}")
    return result.stdout


def facts(script):
    return dict(line.split("=", 1) for line in ssh(script).decode("ascii").splitlines())


def verify():
    identity = facts("""
test "$(whoami)" = root
test -x /mnt/us/libkh/bin/fbink
awk '$1=="/dev/root" && $2=="/" && $4 ~ /^ro(,|$)/ {ok=1} END {exit !ok}' /proc/mounts
awk '$2=="/mnt/us" && $4 ~ /^rw(,|$)/ {ok=1} END {exit !ok}' /proc/mounts
printf 'machine=%s\\nkernel=%s\\n' "$(uname -m)" "$(uname -r)"
awk 'NR==1 {print "prefix=" substr($0,1,4)}' /proc/usid
awk '{for (i=1;i<=NF;i++) if ($i=="5.6.1.1") {print "firmware=" $i; exit}}' /etc/prettyversion.txt
""")
    expected = {"machine": PROFILE["machine"], "kernel": PROFILE["kernel"],
                "prefix": PROFILE["serialPrefix"], "firmware": PROFILE["firmware"]}
    if identity != expected:
        raise ValueError("Unexpected device identity")
    print("PW1 identity, firmware, kernel and mounts verified")


def userspace(data):
    if len(data) < 52 or data[:7] != b"\x7fELF\x01\x01\x01":
        raise ValueError("Unknown userspace format")
    kind, machine, _, _, offset, _, flags, _, step, count = struct.unpack_from("<HHIIIIIHHH", data, 16)
    if machine != 40 or kind not in (2, 3) or flags >> 24 != 5 or step != 32:
        raise ValueError("Unsupported userspace ABI")
    loader = "static"
    for index in range(count):
        tag, position, _, _, size = struct.unpack_from("<5I", data, offset + step * index)
        if tag == 3:
            loader = data[position:position+size].rstrip(b"\0").decode("ascii")
            if not re.fullmatch(r"/lib/[a-zA-Z0-9_.-]+", loader):
                raise ValueError("Unrecognized interpreter")
    return {"elf": "ARM32 LE EABI5", "flags": hex(flags), "loader": loader,
            "float": "hard" if flags & 0x400 else "soft" if flags & 0x200 else "unspecified"}


def abi():
    result = userspace(ssh("busybox dd if=/bin/busybox bs=4096 count=1 2>/dev/null"))
    result.update(facts(r"""
awk -F: '/^CPU architecture|^Features|^CPU part/ {print $1 "=" $2}' /proc/cpuinfo
printf 'libraries='
for f in /lib/libc* /lib/ld* /lib/libm* /usr/lib/libpng* /mnt/us/libkh/lib/*.so*; do
    if [ -f "$f" ]; then printf '%s ' "${f##*/}"; fi
done
printf '\n'
"""))
    if result.get("CPU architecture", "").strip() != "7":
        raise ValueError("ARMv7 CPU not confirmed")
    print(json.dumps(result, indent=2))
    return result


def geometry():
    actual = facts("""
cd /sys/class/graphics/fb0
for item in name bits_per_pixel stride rotate pan; do printf '%s=%s\\n' "$item" "$(cat "$item")"; done
busybox fbset -s | awk '$1=="geometry" {print "geometry=" $2 "," $3 "," $6}'
""")
    if actual != {"name": "mxc_epdc_fb", "bits_per_pixel": "8", "stride": "768",
                  "rotate": "3", "pan": "0,0", "geometry": "758,1024,8"}:
        raise ValueError("Unexpected framebuffer geometry")


def decode_frame(raw):
    from PIL import Image
    if len(raw) != 768 * 1024:
        raise ValueError("Incomplete framebuffer")
    return Image.frombytes("L", (758, 1024), raw, "raw", "L", 768, 1)


def capture():
    geometry()
    raw = ssh("""
dev=/dev/fb0
[ -c "$dev" ] || dev=/dev/graphics/fb0
test -c "$dev"
busybox dd if="$dev" bs=768 count=1024 2>/dev/null
""")
    geometry()
    EVIDENCE.mkdir(exist_ok=True)
    path = EVIDENCE / "frame.png"
    decode_frame(raw).save(path)
    print(path, "Framebuffer only. Check the panel separately.")


def lockit_digest():
    data = ssh("""
cd /mnt/us/lockit
busybox find . -type f -exec busybox sha256sum {} \\; | busybox sort | busybox sha256sum
""")
    if not re.fullmatch(rb"[a-f0-9]{64}  -\s*", data):
        raise ValueError("Lock It snapshot failed")
    return data[:64].decode("ascii")


def digest(data):
    return hashlib.sha256(data).hexdigest()
