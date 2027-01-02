# An empty inline content control, and a link holding an equation (Docxodus #2040)

Focused runs of the four cases `redline-v73` adds for [JSv4/Docxodus#2040](https://github.com/JSv4/Docxodus/issues/2040)
([contract](../../REDLINE.md)), on Docxodus `main` `d267e3cc` (before the fix) and `1efc835f` (with the unmerged fix,
[JSv4/Docxodus#2041](https://github.com/JSv4/Docxodus/pull/2041)), with LibreOffice 25.8.7.3 and the Open XML SDK validator.
These are not suite scores, and no Word output was captured.

| Case | Kind | `d267e3cc` (before) | `1efc835f` (fixed) |
| --- | --- | --- | --- |
| `redline-empty-control-between-edits` | reproducer | 0: accepting and rejecting each give two controls (which draw nothing, so the sheet does not show it) | 100 |
| `redline-empty-control-between-edits-control` | control | 100 | 100 |
| `redline-equation-link-beside-edit` | reproducer | 0: the redline lacks the link and its equation | 100 |
| `redline-equation-link-beside-edit-control` | control | 100 | 100 |

`Compose.py` drew the sheets and wrote `evidence.json` from the three run folders.
