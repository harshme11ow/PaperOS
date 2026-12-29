"""PaperOS deployment over the configured Windows OpenSSH alias."""
import argparse
from datetime import datetime
import json
import re
import subprocess
import sys
import uuid

import device
from build import OUT, inspect_elf
from device import EVIDENCE, digest, ssh

VERSION = "0.1.0"
ROOT = "/mnt/us/paperos"
LAUNCHER = "/mnt/us/documents/PaperOS.sh"
PROBE = b"PaperOS probe 0.1.0\nLinux 2.6.31-rt11-lab126 armv7l\n"
POINT = re.compile(r"backup-[a-f0-9]{12}")
MANIFEST = re.compile(rb"PaperOS 0\.1\.0 (probe|paperos) ([a-f0-9]{64}) ([1-9][0-9]{0,7})\n")
GUARD = """
cd /mnt/us/paperos
mkdir .busy
trap 'rmdir .busy' EXIT
test ! -e frame.png
"""
HASH = r"""
hash_file() {
    value=$(busybox sha256sum < "$1") || return 1
    printf '%s' "${value%% *}"
}
"""


def package(name):
    if name not in ("probe", "paperos"):
        raise ValueError("Unexpected artifact")
    data = (OUT / name).read_bytes()
    inspect_elf(data)
    manifest = f"PaperOS {VERSION} {name} {digest(data)} {len(data)}\n".encode()
    return data, manifest


def parse_manifest(raw):
    match = MANIFEST.fullmatch(raw)
    if not match:
        raise ValueError("Unknown installation")
    return match[1].decode(), match[2].decode(), int(match[3])


def verify_script(folder, manifest):
    name, checksum, size = parse_manifest(manifest)
    if folder != "current" and not re.fullmatch(r"(stage|backup)-[a-f0-9]{12}", folder):
        raise ValueError("Invalid directory")
    return f"""
test -d {folder} && test ! -L {folder} || exit 1
test "$(ls -A {folder} | wc -l)" = 2
test -f {folder}/manifest && test ! -L {folder}/manifest || exit 1
test -f {folder}/{name} && test ! -L {folder}/{name} || exit 1
test "$(hash_file {folder}/manifest)" = {digest(manifest)}
test "$(wc -c < {folder}/{name})" -eq {size}
test "$(hash_file {folder}/{name})" = {checksum}
test -x {folder}/{name}
"""


def installed(folder="current"):
    if folder != "current" and not POINT.fullmatch(folder):
        raise ValueError("Invalid backup")
    raw = ssh(f"""
if [ -e {ROOT} ]; then
    test -d {ROOT} && test ! -L {ROOT} || exit 1
    cd {ROOT}
    if [ -e {folder} ]; then
        test -f {folder}/manifest
        busybox dd if={folder}/manifest bs=256 count=1 2>/dev/null
    fi
fi
""")
    if raw:
        ssh("cd " + ROOT + "\n" + HASH + verify_script(folder, raw))
    return raw


def switch(stage, new, old, backup):
    script = GUARD + HASH + verify_script(stage, new)
    script += f"test ! -e {backup}\n"
    if old:
        script += verify_script("current", old)
        script += f"mv current {backup}\n"
    else:
        script += "test ! -e current\n"
    script += f"if ! mv {stage} current; then\n"
    if old:
        script += f"    mv {backup} current\n"
    return script + "    exit 1\nfi\n" + verify_script("current", new)


def deploy(name, dry):
    data, manifest = package(name)
    if name == "paperos":
        if (EVIDENCE / "probe.log").read_bytes() != PROBE:
            raise ValueError("Physical probe gate required")
        device.geometry()
    old = installed()
    print("Install", manifest.decode().strip(), "over", old.decode().strip() or "empty")
    if old == manifest or dry:
        return
    if launcher_status():
        raise ValueError("Remove the pinned launcher before changing the active binary")
    token = uuid.uuid4().hex[:12]
    stage, backup = "stage-" + token, "backup-" + token
    ssh(f"""
if [ ! -e {ROOT} ]; then mkdir {ROOT}; fi
test -d {ROOT} && test ! -L {ROOT} || exit 1
""" + GUARD + f"""
mkdir {stage}
cat > {stage}/{name}
chmod 755 {stage}/{name}
printf '%s\\n' '{manifest.decode().strip()}' > {stage}/manifest
""" + HASH + verify_script(stage, manifest), data)
    ssh(switch(stage, manifest, old, backup))
    if installed() != manifest:
        raise ValueError("Post-install verification failed")
    print("Verified installation", "backup " + backup if old else "")


def restore(point, dry):
    old, new = installed(), installed(point)
    if not new:
        raise ValueError("Missing backup")
    backup = "backup-" + uuid.uuid4().hex[:12]
    print("Restore", point, "retaining active files as", backup)
    if not dry:
        if launcher_status():
            raise ValueError("Remove the pinned launcher before restoring a backup")
        ssh(switch(point, new, old, backup))
        if installed() != new:
            raise ValueError("Rollback verification failed")


def uninstall(dry):
    old = installed()
    if not old:
        raise ValueError("No active installation")
    backup = "backup-" + uuid.uuid4().hex[:12]
    print("Deactivate into", backup)
    if not dry:
        if launcher_status():
            launcher(False, remove=True)
        ssh(GUARD + HASH + verify_script("current", old) +
            f"test ! -e {backup}\nmv current {backup}\n")
        if installed():
            raise ValueError("Uninstall verification failed")


def calibration_flags():
    calibration = json.loads((EVIDENCE / "calibration.json").read_text())
    if set(calibration) != {"swap", "invertX", "invertY"} or any(
            type(v) != bool for v in calibration.values()):
        raise ValueError("Expected witnessed calibration flags")
    return " ".join(str(int(calibration[k])) for k in ("swap", "invertX", "invertY"))


def launcher_status():
    return ssh(f"""test ! -L {LAUNCHER}
if [ -e {LAUNCHER} ]; then
    test -f {LAUNCHER} && test -s {LAUNCHER} || exit 1
    busybox dd if={LAUNCHER} bs=4096 count=1 2>/dev/null
fi
""")


def launcher(dry, remove=False):
    _, manifest = package("paperos")
    if installed() != manifest:
        raise ValueError("Launcher requires the verified local shell")
    body = ("#!/bin/sh\nset -e\nexport LC_ALL=C\n" + GUARD + HASH +
            verify_script("current", manifest) +
            'test ! -L library.log\n'
            './current/paperos shell "$(date \'+%A, %d %B\')" "$(date +%H:%M)" ' +
            calibration_flags() + ' >library.log 2>&1\n').encode()
    old = launcher_status()
    if old and old != body:
        raise ValueError("Launcher conflict. Preserve the existing file.")
    print("Remove" if remove else "Install", LAUNCHER, digest(body))
    if dry or bool(old) != remove:
        return
    if remove:
        ssh(GUARD + HASH + f"test \"$(hash_file {LAUNCHER})\" = {digest(body)}\n"
            f"mv {LAUNCHER} launcher-{uuid.uuid4().hex[:12]}")
    else:
        stage = "launcher-" + uuid.uuid4().hex[:12]
        ssh(GUARD + HASH + f"test ! -e {LAUNCHER}\nset -C\ncat > {stage}\n"
            f"test \"$(hash_file {stage})\" = {digest(body)}\nchmod 755 {stage}\n"
            f"mv {stage} {LAUNCHER}\n", body)
    if launcher_status() != (b"" if remove else body):
        raise ValueError("Launcher readback failed")


def run(mode):
    name = "probe" if mode == "probe" else "paperos"
    _, manifest = package(name)
    if installed() != manifest:
        raise ValueError("Installed artifact differs from local build")
    if mode != "probe":
        device.geometry()
    command = "./current/" + name
    if mode in ("display", "shell"):
        stamp = datetime.now()
        date = stamp.strftime("%A, %d %B")
        if not re.fullmatch(r"[A-Za-z]+, [0-9]{2} [A-Za-z]+", date):
            raise ValueError("Use an English date locale")
        command += f" {mode} '{date}' '{stamp:%H:%M}'"
    if mode in ("sample", "info"):
        command += " " + mode
    if mode == "shell":
        command += " " + calibration_flags()
    output = ssh(GUARD + HASH + verify_script("current", manifest) + command, timeout=70)
    if mode == "probe" and output != PROBE:
        raise ValueError("Unexpected native probe response")
    EVIDENCE.mkdir(exist_ok=True)
    (EVIDENCE / (mode + ".log")).write_bytes(output)
    print(output.decode("ascii"), end="")
    print(mode, "exited successfully")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["check", "deploy", "verify", "rollback", "uninstall",
                                          "probe", "display", "sample", "info", "shell", "capture", "logs",
                                          "launcher", "remove-launcher", "library-log"])
    parser.add_argument("target", nargs="?")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.action == "logs":
        for file in sorted(EVIDENCE.glob("*.log")):
            print(file.name, file.read_text(encoding="ascii"))
        return
    if args.dry_run and args.action not in ("deploy", "rollback", "uninstall", "launcher", "remove-launcher"):
        parser.error("Dry run applies to installation changes only")
    device.verify()
    if args.action in ("check", "deploy"):
        device.abi()
    if args.action == "check":
        device.geometry()
        print("Lock It snapshot", device.lockit_digest())
    elif args.action == "deploy":
        deploy(args.target or "probe", args.dry_run)
    elif args.action == "verify":
        print(installed().decode().strip() or "No active installation")
    elif args.action == "rollback":
        restore(args.target or "", args.dry_run)
    elif args.action == "uninstall":
        uninstall(args.dry_run)
    elif args.action == "capture":
        device.capture()
    elif args.action in ("launcher", "remove-launcher"):
        launcher(args.dry_run, args.action == "remove-launcher")
    elif args.action == "library-log":
        print(ssh("cd /mnt/us/paperos; busybox dd if=library.log bs=4096 count=1 2>/dev/null").decode())
    else:
        run(args.action)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
