# Fly IT Center artifacts

Latest: 2.6.0 — `releases/Fly-IT-Center-v2.6.0-Windows.zip` (new install) and `releases/Fly-IT-Center-2.6.0-Update.zip` (upgrade from 2.5); checksums in `releases/Fly-IT-Center-2.6.0-SHA256.txt`. 2.6.0 ships no new VM image.

This directory contains the distributable Windows updates, checksums, import reports, and the split OVA download helper.

The complete `Fly-IT-Center-2.5.0.ova` and `Fly-IT-Center-2.5.0-OVF.zip` are published as assets on the `v2.5.0` GitHub Release because GitHub repositories reject individual files larger than 100 MB.

To reassemble the split OVA on Windows, run `ova-parts\\Join.cmd` from this directory. On Python-capable systems, `python ova-parts/Join.py` is equivalent.

The local runtime database and `vault.key` are intentionally excluded. They contain installation-specific data and encryption material and must never be committed to source control.
