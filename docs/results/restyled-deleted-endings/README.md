# A deleted paragraph mark beside a restyled paragraph (Docxodus #2022)

Focused runs of the six cases `redline-v68` adds for [JSv4/Docxodus#2022](https://github.com/JSv4/Docxodus/pull/2022)
([contract](../../REDLINE.md)), on Docxodus `main` `88c348cf` (before the fix) and `3be87a0f` (the head of the unmerged fix),
with LibreOffice 24.2.7.2 and the Open XML SDK validator. These are not suite scores, and no Word output was captured.

- **One deletion listed as two changes.** A deletion runs from a paragraph mark through the next paragraph, which was also
  restyled. A reviewer made two changes; `88c348cf` listed three.
- **A restyling lost with the mark.** The paragraph whose mark is deleted was restyled. Accepting the deletion alone joins it
  to the next paragraph, and the restyling must still be there to reject.

| Case | Kind | `88c348cf` (before) | `3be87a0f` (fixed) |
| --- | --- | --- | --- |
| `redline-deleted-ending-restyled-accept` | reproducer | 0: `revision-resolution`, 3 changes listed instead of 2 | 100 |
| `redline-deleted-ending-restyled-accept-control` | control | 100 | 100 |
| `redline-deleted-ending-restyled-reject` | reproducer | 0: `revision-resolution`, 3 changes listed instead of 2 | 100 |
| `redline-deleted-ending-restyled-reject-control` | control | 100 | 100 |
| `redline-deleted-mark-restyled-paragraph` | reproducer | 0: `markup-output`, the text stays Clause instead of going back to Term | 100 |
| `redline-deleted-mark-restyled-paragraph-control` | control | 100 | 100 |

The authored outputs score 100 on all six. The thirty earlier session-resolution cases also score 100 on `3be87a0f` with the
adapter that reads version 2 of the declaration.

What a pass depends on: in the first two reproducers both builds save the same document, so their screenshots are alike
and only the number of listed changes, printed on the sheets, tells them apart. That number is the public
`DocxSession.ListRevisions` count, with the deletion's mark and text counted as one change.

`Compose.py` drew the sheets and wrote `evidence.json` from the three run folders.
