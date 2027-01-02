# A picture whose two ids the revised document renumbers

Focused runs of the two cases `redline-v74` adds ([contract](../../REDLINE.md)), on Docxodus `main` `a9e6fb95` (before the
fix) and `862d9ee0` (with the unmerged fix, <DOCXODUS_PR_URL>), with LibreOffice 24.2.7.2 and the Open XML SDK validator.
These are not suite scores, and no Word output was captured. There is no Docxodus issue, so the cases carry no `issue`.

`862d9ee0` is the fix on `main` `a9e6fb95`. The Docxodus pull request carries the same change as `20bb870c`, rebased
on `main` `924b48cb`, which changes only documentation, package descriptions and tests of them; the code diff of the two
commits is identical.

| Case | Kind | Revision records, authored | `a9e6fb95` (before) | `862d9ee0` (fixed) |
| --- | --- | --- | --- | --- |
| `redline-renumbered-picture` | reproducer | 2 | 0: 6 records | 100: 2 records |
| `redline-renumbered-picture-control` | control | 6 | 100: 6 records | 100: 6 records |

Before the fix the reproducer fails `assertion-revision-count`: besides the removed figure, the redline inserts the picture
again and deletes the unchanged copy. Accepting and rejecting were right on both builds, in the benchmark's engine and in
LibreOffice.

`Compose.py` drew the sheets and wrote `evidence.json` from the three run folders.
