# Recovery

The normal path is to wait for the bounded process to finish, then use stock controls to return to the library. E-ink can retain the last image after the process exits. The witnessed recovery was to open a local document, turn a page and return to the library. This cleared the top ghosting. The power button produced no visible response during this trial.

If SSH fails, wake the Kindle, confirm Wi-Fi and check the alias with `ssh -G lockit-paper`. Use the existing Start SSH launcher only if the daemon is stopped. An authenticated timeout leaves the outcome of a write unknown. Check the installation before retrying. Do not change host verification or power settings.

Run `python tools/paper.py verify` and inspect the names under /mnt/us/paperos. Backups contain a manifest and the exact executable. Use `rollback backup-ID --dry-run` before restoring. The probe backup from the first deployment is `backup-d4831a77ec40`. Reinstalling a different binary requires refreshing the pinned library launcher. Remove the old launcher while the matching build is still current. Uninstall moves owned files to recovery locations rather than destroying them.

For USB recovery first let the session end and verify the device is idle. Connect USB mass storage, copy the entire paperos directory and PaperOS.sh to a private backup, and compare each manifest with the executable's SHA-256. Move the PaperOS launcher out of documents. If current is missing after an interrupted activation, restore a verified backup directory as current. Keep mixed or partial directories separate. Remove a stale .busy directory or frame.png only after confirming no session or transfer is active. Eject normally. Preserve all Lock It files and other library entries.

A hard timeout may leave an incomplete frame or lock. A stale marker is a reason to inspect state before running another session. A sleeping device can delay userspace cleanup.
