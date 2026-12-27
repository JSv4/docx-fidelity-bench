# A moved table whose copy was deleted (Docxodus #2025)

Focused runs of the four cases `redline-v70` adds for [JSv4/Docxodus#2025](https://github.com/JSv4/Docxodus/issues/2025)
([contract](../../REDLINE.md)), on Docxodus `main` `78a13854` (before the fix) and `f6da76a2` (with the unmerged fix,
[JSv4/Docxodus#2027](https://github.com/JSv4/Docxodus/pull/2027)), with LibreOffice 24.2.7.2 and the Open XML SDK validator.
These are not suite scores, and no Word output was captured.

A table was moved with tracking on and the moved copy was then deleted. Rejecting everything must give back the document the
changes were made to, with the table at its old place only.

| Case | Kind | `78a13854` (before) | `f6da76a2` (fixed) |
| --- | --- | --- | --- |
| `redline-reject-deleted-table-copy` | reproducer | 0: an empty two-row table stays | 100 |
| `redline-reject-deleted-table-copy-control` | control | 100 | 100 |
| `redline-reject-deleted-table-copy-above` | reproducer | 0: an empty three-row table stays | 100 |
| `redline-reject-deleted-table-copy-above-control` | control | 100 | 100 |

Each reproducer fails `markup-output`, `libreoffice-output` and `assertion-paragraph-count` before the fix. The authored outputs
score 100 on all four. The 36 earlier `revision-resolve` cases score 100 on both builds.

`Compose.py` drew the sheets and wrote `evidence.json` from the three run folders.
