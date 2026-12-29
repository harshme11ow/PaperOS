# PaperOS contributor guide

Target only the Kindle PW1 EY21 B024 (Celeste/Yoshime), firmware 5.6.1.1, ARMv7 Linux 2.6.31-rt11-lab126. Read docs/HARDWARE.md and docs/PROJECT_STATE.md before device work. Keep full serials, credentials, diagnostics and local tools out of Git.

Use Python 3.11+ and Zig 0.13.0 on Windows. Build with tools/build.py and run tests/test.py. Check the ELF and reproducibility before transfer. Review the dry run, verify the target and recovery path, stage and hash files, then verify the installation. Use lockit-paper with strict host verification and the Windows agent. Keep the Lock It worktree and /mnt/us/lockit read-only. Never push or publish without approval.

Keep changes inside /mnt/us/paperos. Preserve firmware, read-only root, bootloader, kernel, jailbreak, SSH, stock framework, power settings and startup. No exclusive input, service interruption or automatic launch. Use only verified binaries. BusyBox 1.17.1 lacks od, head -c, grep -E and command -v. Treat a lost connection after a write as unknown state. See docs/RECOVERY.md.

Require physical probe success before graphics. Verify the framebuffer and witness the panel separately. Record input capabilities, witnessed calibration and stock input recovery before enabling taps. Test navigation, explicit exit, 60-second expiry, reading, SSH, root mount, Lock It hashes, rollback and uninstall. Keep hardware results separate from simulator and emulator results. Never extend sessions before recovery passes.
