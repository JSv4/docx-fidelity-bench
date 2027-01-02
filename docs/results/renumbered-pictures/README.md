# A picture whose two ids the revised document renumbers

Focused runs of the two cases `redline-v74` adds ([contract](../../REDLINE.md)), on Docxodus `main` `a9e6fb95` (before the
fix) and `862d9ee0` (with the unmerged fix, https://github.com/JSv4/Docxodus/pull/2047), with LibreOffice 24.2.7.2 and the Open XML SDK validator.
These are not suite scores, and no Word output was captured. There is no Docxodus issue, so the cases carry no `issue`.

`862d9ee0` is the fix on `main` `a9e6fb95`, on the branch `fix/picture-nonvisual-id-on-a9e6fb95` of `steketo/Docxodus`.
The Docxodus pull request is commit `5cf0a32f`: the same fix, rebased on `main` `924b48cb`, whose only changes since
`a9e6fb95` are documentation, package descriptions and tests of them. The two commits change the same code; only
their comments and documentation differ, and those of `862d9ee0` still state the renumbering as Word's general
behaviour, which was observed in one document only.

| Case | Kind | Revision records, authored | `a9e6fb95` (before) | `862d9ee0` (fixed) |
| --- | --- | --- | --- | --- |
| `redline-renumbered-picture` | reproducer | 2 | 0: 6 records | 100: 2 records |
| `redline-renumbered-picture-control` | control | 6 | 100: 6 records | 100: 6 records |

Before the fix the reproducer fails `assertion-revision-count`: besides the removed figure, the redline inserts the picture
again and deletes the unchanged copy. Accepting and rejecting were right on both builds, in the benchmark's engine and in
LibreOffice.

`Compose.py` drew the sheets and wrote `evidence.json` from the three run folders.
