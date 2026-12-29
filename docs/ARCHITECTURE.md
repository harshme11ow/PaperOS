# Architecture

PaperOS is a foreground application on Kindle Linux. A Windows command starts a bounded session over the existing SSH connection. The Kindle keeps its drivers, graphical framework, power policy and reader.

`src/ui.c` owns page state, layout, grayscale drawing, hit testing, calibration and tap debounce. Lock It uses three in-memory sample tasks. Focus selects a duration. The system page uses the verified device profile. The clock is a snapshot of the launch time, supplied by the Windows host. A page change or selection redraws the frame. A restart resets all state.

`tools/graphics.py` rasterizes the bundled DM Sans font into a C glyph atlas. `src/platform/png.c` writes one 8-bit grayscale PNG with stored DEFLATE blocks. The 776,192-byte frame and 65,535-byte block are static allocations. The backend uses the preinstalled FBInk CLI to avoid assuming an available shared library. A full GC16 refresh follows the first draw. Later transitions use a single non-flashing update.

`src/platform/start.S` bridges ARM EABI syscalls. The Kindle adapter owns the monotonic clock, process lock, timer, renderer subprocess and evdev polling. The host holds an additional directory lock around activation and execution. A 60-second kernel timer bounds the process and the normal loop reserves one second for teardown. The child requests a parent-death signal and has an eight-second render budget. Ordinary exit closes descriptors and removes the temporary PNG. A hard stop can leave a file or directory lock for manual recovery.

`simulator/run.py` loads the same C implementation as a Windows DLL. Tk maps scaled mouse positions to logical coordinates. The status line reports refreshes and time left. The simulator models a display and input session and uses fixture hardware information. It cannot model panel retention, stock redraws, power states or competing input consumers.

`tools/paper.py` stages one ELF and its manifest, checks both hashes before activation, retains the previous directory, then verifies the active installation. `tools/device.py` checks identity, root mount, native ABI and geometry. Evidence stays in the ignored local directory. The application owns no persistent productivity data.
