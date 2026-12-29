# PW1 hardware

The target is a 2012 Kindle Paperwhite EY21, B024 prefix, Celeste on Yoshime. The profile is in `hardware/kindle-pw1/profile.json`. The existing Lock It Paper research at revision 1eb4662 informed the profile, bounded FBInk invocation, read-only capture, BusyBox rules and recovery sequence. See its `paper/hardware/kindle-pw1/COMPATIBILITY.md`, `V031-RECOVERY.md` and `V032-DISPLAY-POWER.md`. PaperOS uses original implementation code.

## Live checks

Windows OpenSSH resolved `lockit-paper` to 192.168.1.98 during acceptance. DHCP can change. Use the alias, the Windows SSH agent and the pinned ED25519 key. The initial connection to the former address timed out before authentication. The corrected alias authenticated as root.

The device reports armv7l, kernel 2.6.31-rt11-lab126, Cortex-A8 part 0xc08, Thumb, VFPv3 and NEON. The stock BusyBox ELF is little-endian ARM32 EABI5, flags 0x05000002, ARM and Thumb-2 ISA attributes, with no VFP argument tag. The loader is /lib/ld-linux.so.3, linked to ld-2.12.1.so. The libc.so.6 link resolves to libc-2.12.1.so. The stock libraries include libm and libpng12. This evidence is consistent with the base ARM calling convention. The freestanding probe and shell use integer operations and no dynamic loader.

The root mount was read-only. User storage was writable FUSE with nosuid and nodev. The prior hardware survey recorded roughly 256 MiB RAM, no swap and 1.4 GB user storage. BusyBox 1.17.1 supports sha256sum, dd, fbset and timeout. Use portable shell features.

## Display

FBInk 1.25.0 is installed at /mnt/us/libkh/bin/fbink. The 758 × 1024 viewport has 768 bytes per row, Y8, rotation 3, pan 0,0 and 212 ppi. Capture reads 786,432 bytes and crops the ten padding bytes per row. The host verifies geometry before and after. A stock redraw can replace the entire framebuffer. The reserved 37-row strip keeps text away from the usual status overlay.

The first native frame matched all simulator pixels, yet the witness saw ghosting and clipping. A later capture differed across the screen. An explicit full-screen flashing GC16 refresh yielded a clean panel. The capture differed from the expected image in only 1,307 pixels within the reserved strip. This is panel evidence for the initial draw only.

## Input

The read-only event0 device identified itself as cyttsp, evdev 1.0.0. The native ioctl report showed EV_SYN, EV_KEY and EV_ABS. ABS 0 and 53 range from 0 to 758, ABS 1 and 54 from 0 to 1024. Slots 47 range from 0 to 15 and tracking IDs 57 from 0 to 16 with -1 on release. The observed events used ABS_MT_POSITION_X/Y (53/54), BTN_TOUCH (330) and SYN_REPORT. The ARM32 event records were 16 bytes.

Witnessed contacts gave top left (43,47), bottom left (58,984), bottom right (670,988), center (401,556) and top right (757,3). A separate sample included stock dialog dismissal and was excluded from calibration. The portrait transform scales each inclusive range to the last visible pixel without swapping or inverting axes. The profile records the observation. Its calibration field stays null so another device requires a fresh local witness record in ignored `evidence/calibration.json`. Stock touch remains active and the top taps triggered the stock screen. No exclusive grab is used.
