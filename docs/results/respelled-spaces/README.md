# A space that became a no-break space (Docxodus #2033)

Focused runs of the three cases `redline-v71` adds for [JSv4/Docxodus#2033](https://github.com/JSv4/Docxodus/issues/2033)
([contract](../../REDLINE.md)), on Docxodus `main` `eb32fa82` (before the fix) and `ffccd244` (with the unmerged fix,
[JSv4/Docxodus#2035](https://github.com/JSv4/Docxodus/pull/2035)), with LibreOffice 25.8.7.3 and the Open XML SDK validator.
These are not suite scores, and no Word output was captured.

| Case | Kind | Characters tracked, authored | `eb32fa82` (before) | `ffccd244` (fixed) |
| --- | --- | --- | --- | --- |
| `redline-respelled-space` | reproducer | 2 | 0: 170 tracked | 100: 2 tracked |
| `redline-respelled-space-beside-edit` | reproducer | 10 | 0: 134 tracked | 100: 10 tracked |
| `redline-respelled-space-control` | control | 8 | 100: 8 tracked | 100: 8 tracked |

Each reproducer fails `assertion-untracked-text` before the fix. Accepting and rejecting were right on both builds.

`Compose.py` drew the sheets and wrote `evidence.json` from the three run folders.
