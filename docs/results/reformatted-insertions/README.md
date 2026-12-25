# An insertion whose mark also has a formatting change (Docxodus #2024)

Focused runs of the six cases `redline-v69` adds for [JSv4/Docxodus#2024](https://github.com/JSv4/Docxodus/pull/2024)
([contract](../../REDLINE.md)), on Docxodus `main` `88c348cf` (before the fix) and `b4332f53` (with the unmerged fix),
with LibreOffice 24.2.7.2 and the Open XML SDK validator. These are not suite scores, and no Word output was captured.

A paragraph or table row was inserted or moved with tracking on, and the formatting of its mark or row was then changed too.
Rejecting everything must give back the document the changes were made to.

| Case | Kind | `88c348cf` (before) | `b4332f53` (fixed) |
| --- | --- | --- | --- |
| `redline-reject-inserted-paragraph-reformatted` | reproducer | 0: an empty paragraph stays, 3 paragraphs instead of 2 | 100 |
| `redline-reject-inserted-paragraph-reformatted-control` | control | 100 | 100 |
| `redline-reject-moved-paragraph-reformatted` | reproducer | 0: an empty paragraph stays at the new place, 4 instead of 3 | 100 |
| `redline-reject-moved-paragraph-reformatted-control` | control | 100 | 100 |
| `redline-reject-inserted-row-reformatted` | reproducer | 0: an empty row stays, 3 paragraphs instead of 2 | 100 |
| `redline-reject-inserted-row-reformatted-control` | control | 100 | 100 |

Each reproducer fails `markup-output`, `libreoffice-output` and `assertion-paragraph-count` before the fix. The authored
outputs score 100 on all six. The twenty-five earlier `accept` and `reject` cases score 100 on both builds.

`Compose.py` drew the sheets and wrote `evidence.json` from the three run folders.
