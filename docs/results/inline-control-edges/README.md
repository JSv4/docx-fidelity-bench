# Text beside an inline content control (Docxodus #2034)

Focused runs of the three cases `redline-v72` adds for [JSv4/Docxodus#2034](https://github.com/JSv4/Docxodus/issues/2034)
([contract](../../REDLINE.md)), on Docxodus `main` `fa616acd` (before the fix) and `ee72df03` (with the unmerged fix,
[JSv4/Docxodus#2039](https://github.com/JSv4/Docxodus/pull/2039)), with LibreOffice 25.8.7.3 and the Open XML SDK validator.
These are not suite scores, and no Word output was captured.

| Case | Kind | `fa616acd` (before) | `ee72df03` (fixed) |
| --- | --- | --- | --- |
| `redline-control-edge-insertion` | reproducer | 0: rejecting loses the control's text | 100 |
| `redline-control-edge-deletion` | reproducer | 0: rejecting writes the control's text twice, accepting leaves an empty control | 100 |
| `redline-control-edge-control` | control | 100 | 100 |

`Compose.py` drew the sheets and wrote `evidence.json` from the three run folders.
