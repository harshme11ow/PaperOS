# PaperOS V0.1

A native grayscale shell for the original Kindle Paperwhite. PaperOS runs on stock Kindle Linux from user storage. The home screen opens a sample Lock It checklist, a focus-duration selector and device information. See [physical results](docs/PROJECT_STATE.md) for the current acceptance status.

## Windows development

Use 64-bit Python 3.11+ with Tk and Zig 0.13.0. Extract the official Windows x86-64 Zig archive beside this README, or set `PAPEROS_ZIG` to the full executable path. The verified archive SHA-256 is `d859994725ef9402381e557c60bb57497215682e355204d754ee3df75ee3c158`. The repository bundles DM Sans under the [SIL Open Font License](assets/OFL.txt).

```powershell
python -m pip install -r tools/requirements.txt
python tools/build.py --probe-only
python tests/arm.py
python tools/build.py
python tests/test.py
python simulator/run.py --scale 0.72
```

The build emits `build/probe`, `build/paperos` and `build/paperos.dll`. Zig's C frontend targets ARMv7-A in ARM mode with soft float and NEON disabled. The static binaries use direct Linux EABI syscalls and no libc. The build checks ELF type, entry, flags and load segments. Tests rebuild both binaries, execute them in Unicorn with simulated syscalls and compare the native PNG with the Windows UI. Close the simulator before rebuilding the DLL. Use `python simulator/run.py --snapshot build/home.png` for an unscaled preview. The simulator models input, display and power.

## PW1 acceptance

Read [hardware](docs/HARDWARE.md) and [recovery](docs/RECOVERY.md) first. Use the existing `lockit-paper` SSH alias with its pinned key and agent. Work on an awake device with USB recovery available. The following commands are separate gates. Review each result before advancing.

```powershell
python tools/paper.py check
python tools/paper.py deploy probe --dry-run
python tools/paper.py deploy probe
python tools/paper.py probe
python tools/paper.py deploy paperos --dry-run
python tools/paper.py deploy paperos
python tools/paper.py display
python tools/paper.py capture
python tools/paper.py info
python tools/paper.py sample
```

Check the physical panel after display. Sample reads a maximum of 160 calibration events over 15 seconds. After witnessing the corners and center, save the confirmed orientation in `evidence/calibration.json`. For this tested PW1 the values are `{"swap":false,"invertX":false,"invertY":false}`. The shell and library launcher require this file. Stock input remains active. Use a supervised session and avoid activating underlying controls.

```powershell
python tools/paper.py shell
python tools/paper.py launcher --dry-run
python tools/paper.py launcher
python tools/paper.py library-log
python tools/paper.py logs
python tools/paper.py verify
```

The launcher is optional and pinned to the installed binary. Remove it before changing versions. Replace the example backup name with a verified point from your own installation.

```powershell
python tools/paper.py remove-launcher
python tools/paper.py rollback backup-d4831a77ec40 --dry-run
python tools/paper.py rollback backup-d4831a77ec40
python tools/paper.py uninstall --dry-run
python tools/paper.py uninstall
```

The active install is under `/mnt/us/paperos/current`. Uninstall deactivates the app and moves its launcher and binary into recoverable storage. The only library file is `/mnt/us/documents/PaperOS.sh`. Review [architecture](docs/ARCHITECTURE.md) and [roadmap](docs/ROADMAP.md) for implementation details.
