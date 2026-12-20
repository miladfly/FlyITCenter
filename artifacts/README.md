# Fly IT Center artifacts

This directory contains the distributable Windows updates, checksums, import reports, and the split OVA download helper.

The complete `Fly-IT-Center-2.5.0.ova` and `Fly-IT-Center-2.5.0-OVF.zip` are published as assets on the `v2.5.0` GitHub Release because GitHub repositories reject individual files larger than 100 MB.

To reassemble the split OVA on Windows, run `ova-parts\\Join.cmd` from this directory. On Python-capable systems, `python ova-parts/Join.py` is equivalent.

The local runtime database and `vault.key` are intentionally excluded. They contain installation-specific data and encryption material and must never be committed to source control.
