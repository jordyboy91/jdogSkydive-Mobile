## Renfield SkyDive Storage Manager

Windows PowerShell helper for safe storage inventory, exact duplicate detection, Recycle Bin cleanup, and TeraBox sync-folder copying.

### Run
1. Download this repository branch to your Windows PC.
2. Double-click `Run-Renfield-Storage-Manager.bat`.
3. Choose `1` to inspect local drive capacity.
4. Choose `2` and enter specific personal folders such as Documents, Downloads, Desktop, Pictures, or Videos.
5. Review CSV reports in `%USERPROFILE%\Documents\Renfield-SkyDive-Reports`.

### Safety
- No administrator rights are required.
- Inventory only scans folders you explicitly select.
- Drive capacity reporting is read-only.
- Known Windows/system folders, AppData, credential folders, Git metadata, and known active project folders are excluded.
- Reparse points/junctions are skipped.
- Duplicate detection uses SHA-256 content hashes, not filenames.
- Duplicate extras are sent to the Windows Recycle Bin only after two typed confirmations.
- No permanent deletion, Recycle Bin emptying, system-file movement, or automatic local-original removal.
- TeraBox copies go to a user-specified local sync folder and are hash-verified. Cloud-side completion must be checked in TeraBox.

### TeraBox
Locate the actual local sync folder from TeraBox settings, then enter that exact path in menu option 4. A local copy alone does not prove cloud upload has completed.

### Limits
This tool does not remotely control Windows, sign in to TeraBox, or change cloud-sync settings. It runs locally under your Windows account and only acts on folders you explicitly select.
