# PaperOS V0.1 acceptance

The native shell and calibrated library launcher are installed on the PW1. All changes are local. The active shell is 284,652 bytes, SHA-256 `98ddc4871c866c2842aff105de92bdc85e044aa1623de8719b3a310b6278a23b`. The probe is 1,500 bytes. The library launcher is pinned to the shell hash and verified by readback.

| Gate | Status | Evidence |
| --- | --- | --- |
| 1. Native execution | PASS | Pinned SSH, stock ELF and ABI checks, verified probe transfer, exact version and kernel report, clean exit. |
| 2. Display | PASS after correction | The first image alone failed the panel check despite perfect framebuffer equality. Explicit GC16 cleared ghosting and clipping. The witness confirmed a clean home screen. Subsequent comparison matched all 987 rows below the reserved strip. |
| 3. Input | PASS | The first sampler failed on evdev 1.0.0. The revised adapter captured complete press/release reports and five witnessed positions. Portrait mapping uses MT axes 53 and 54. Stock touch also reacted. |
| 4. Shell | PASS with limitations | The library opened PaperOS. The witness confirmed Lock It and return to the library. The first run logged explicit exit, but the intermediate Home screen was unclear. The second trial confirmed Focus, 45 minutes, Home and System information, followed by expiry and stock Home around 65 seconds. The device logged expired, released the lock and had no remaining shell process. |
| 5. Recovery | PASS for reading and installation, partial for display and power | Stock library returned with top ghosting after expiry. The witness opened a temporary text document, turned a page and returned to a clean library. The document was removed after hash verification. Verified uninstall, rollback from backup-198d7ff8f8f6 and launcher reinstallation. That backup was consumed during restore. SSH remained available, root was read-only and the before/after digest of the Lock It tree matched. |

The live memory sample during the timed session showed 980 KiB resident and peak resident, 1,192 KiB virtual size and one thread. This excludes the separate FBInk process. No battery endurance or sleep retention measurements were taken.

The stock power button produced no visible response after exit. Powerd reported active and preventScreenSaver=1, matching the pre-existing Lock It baseline. PaperOS leaves power properties untouched. Stock registration controls responded to touch. A single GC16 refresh of the existing stock framebuffer did not clear the reported top ghosting. The stock status strip contained drawn pixels, so the capture alone cannot establish the cause.

Automated checks passed for identical rebuilds, ELF structure, emulated ARM probe and shell, PNG equality, rendering bounds, all orientation transforms, debounce, navigation, expiration, rejected concurrent launch, configuration, manifest integrity and dry runs. A scaled Tk preview accepted a synthetic mouse click and refreshed to Lock It. Physical evidence is summarized here and in [HARDWARE.md](HARDWARE.md). Raw diagnostics remain local.

The stock graphical framework can redraw the display and receive touches. A library session is the tested interactive path. Treat SSH sessions over active stock controls as diagnostic only. The app has no exclusive display ownership. A reversible stock window and clean panel restoration are the next engineering targets.
