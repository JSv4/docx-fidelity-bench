# Stored fields and bookmarks, list restarts and rewritten definitions (redline-v66)

Focused runs of the sixteen cases `redline-v66` adds for Docxodus
[#1941](https://github.com/JSv4/Docxodus/issues/1941), [#1949](https://github.com/JSv4/Docxodus/issues/1949),
[#1951](https://github.com/JSv4/Docxodus/issues/1951), [#1952](https://github.com/JSv4/Docxodus/issues/1952),
[#1953](https://github.com/JSv4/Docxodus/issues/1953) and [#1956](https://github.com/JSv4/Docxodus/issues/1956), with
LibreOffice 25.8.7.3 and the Open XML SDK validator, each case by `python3 -m bench redline run --case ...`: the
authored calibration, Docxodus `main` `99ed626e` (before the fixes) and `94150efa` (the head of the unmerged stack of
fixes for #1941 to #1953). These are not suite scores. No reference application output was captured; the behaviour the
cases pin is the issues' own and the OOXML rules cited in `docs/REDLINE.md`.

| Case | Issue | Kind | Authored | `99ed626e` | `94150efa` |
| --- | --- | --- | --- | --- | --- |
| `redline-rewritten-definitions` | #1941 | reproducer | 100 | 0: `revision-count` 7 of 2 | 100 |
| `redline-rewritten-definitions-control` | #1941 | control | 100 | 100 | 100 |
| `redline-consolidate-list-restart` | #1949 | reproducer | 100 | 0: `list-starts` accepted starts at 1 | 100 |
| `redline-consolidate-list-restart-second-alike` | #1949 | reproducer | 100 | 0: `list-starts` accepted starts at 1 | 100 |
| `redline-consolidate-list-item-edit-control` | #1949 | control | 100 | 100 | 100 |
| `redline-consolidate-lists-alike-edit-control` | #1949 | control | 100 | 100 | 100 |
| `redline-contents-opener-first-entry` | #1952 | reproducer | 100 | 0: `field-nesting`, a field never ends | 100 |
| `redline-contents-opener-own-paragraph` | #1952 | reproducer | 100 | 0: `field-nesting`, a field never ends | 100 |
| `redline-contents-opener-in-place-control` | #1952 | control | 100 | 100 | 100 |
| `redline-contents-both-ends-replaced-control` | #1952 | control | 100 | 100 | 100 |
| `redline-contents-closer-last-entry` | #1956 | reproducer | 100 | 0: `field-nesting`, an end closes no field; `libreoffice-rejected` | 0: the same |
| `redline-contents-closer-in-place-control` | #1956 | control | 100 | 100 | 100 |
| `redline-bookmarked-heading-reworded` | #1951 | reproducer | 100 | 0: `bookmark-names`, `_RefClause` named twice | 100 |
| `redline-bookmarked-heading-edited-control` | #1951 | control | 100 | 100 | 100 |
| `redline-contents-rebuilt-bookmark-names` | #1953 | reproducer | 100 | 0: `markup-rejected` (no `_Toc100`, `_Toc101`); `bookmark-names`, deleted PAGEREFs name them | 100 |
| `redline-contents-rebuilt-same-names-control` | #1953 | control | 100 | 100 | 100 |

What the failures are:

- **`redline-contents-closer-last-entry` on both builds (#1956).** Word's contents end in their last entry; rewording
  that entry alone, whole, gives its inserted and deleted copy an end each for the one begin: the stored field
  characters read the contents' begin and separate, the first two entries' PAGEREFs, the inserted last entry's PAGEREF
  and an end, then the deleted last entry's PAGEREF and a second end, which closes no field. The fix stack for #1941 to
  #1953 does not address it. Both builds also fail LibreOffice's Reject All there: LibreOffice ends its index before
  the restored last entry, leaves an empty paragraph in it and recomputes that entry's PAGEREF outside the index; the
  authored redline, which tracks the words in place, passes it.
- **`redline-contents-both-ends-replaced-control`.** Both builds replace the opening and the last entry whole, each
  version's copy of the field whole, and pass. Its authored redline does the same; LibreOffice's Reject All of that form
  shows the index fault above, so LibreOffice is not compared on Reject All for this case.

What a pass depends on:

- **`redline-contents-rebuilt-bookmark-names` on `94150efa`.** LibreOffice is not compared on this case: it reads no
  revision in the authored redline, whose changes are bookmarks and PAGEREF instruction text. Both builds replace each
  contents entry whole, as a deleted and an inserted copy, where the authored redline tracks only the PAGEREF name, and
  LibreOffice's Reject All of either build's redline leaves an extra empty paragraph after the contents (the sheet's
  Reject All column shows it). The fix's 100 rests on the markup round trips and `bookmark-names`, with that
  LibreOffice comparison not applied; `untracked-text` there does not declare the entry or heading text, so the whole
  replacement is not penalized either.
- **#1949.** `list-starts` reads each endpoint's numbering; which reviewer the restart's `w:pPrChange` names is not
  checked.

Each sheet shows, per build, the redline as LibreOffice opens it and the documents its own Reject All and Accept All
saved, page 1 at 96 DPI, with the failed checks and what the case's own assertion found; the stored-form checks are not
visible on a page. `evidence.json` records each build's score, failed checks, observations and output digests;
`Compose.py` made both from the three runs.

| Sheet | Case |
| --- | --- |
| [redline-rewritten-definitions.png](redline-rewritten-definitions.png) | reproducer, JSv4/Docxodus#1941 |
| [redline-rewritten-definitions-control.png](redline-rewritten-definitions-control.png) | control, JSv4/Docxodus#1941 |
| [redline-consolidate-list-restart.png](redline-consolidate-list-restart.png) | reproducer, JSv4/Docxodus#1949 |
| [redline-consolidate-list-restart-second-alike.png](redline-consolidate-list-restart-second-alike.png) | reproducer, JSv4/Docxodus#1949 |
| [redline-consolidate-list-item-edit-control.png](redline-consolidate-list-item-edit-control.png) | control, JSv4/Docxodus#1949 |
| [redline-consolidate-lists-alike-edit-control.png](redline-consolidate-lists-alike-edit-control.png) | control, JSv4/Docxodus#1949 |
| [redline-contents-opener-first-entry.png](redline-contents-opener-first-entry.png) | reproducer, JSv4/Docxodus#1952 |
| [redline-contents-opener-own-paragraph.png](redline-contents-opener-own-paragraph.png) | reproducer, JSv4/Docxodus#1952 |
| [redline-contents-closer-last-entry.png](redline-contents-closer-last-entry.png) | reproducer, JSv4/Docxodus#1956 |
| [redline-contents-closer-in-place-control.png](redline-contents-closer-in-place-control.png) | control, JSv4/Docxodus#1956 |
| [redline-contents-opener-in-place-control.png](redline-contents-opener-in-place-control.png) | control, JSv4/Docxodus#1952 |
| [redline-contents-both-ends-replaced-control.png](redline-contents-both-ends-replaced-control.png) | control, JSv4/Docxodus#1952 |
| [redline-bookmarked-heading-reworded.png](redline-bookmarked-heading-reworded.png) | reproducer, JSv4/Docxodus#1951 |
| [redline-bookmarked-heading-edited-control.png](redline-bookmarked-heading-edited-control.png) | control, JSv4/Docxodus#1951 |
| [redline-contents-rebuilt-bookmark-names.png](redline-contents-rebuilt-bookmark-names.png) | reproducer, JSv4/Docxodus#1953 |
| [redline-contents-rebuilt-same-names-control.png](redline-contents-rebuilt-same-names-control.png) | control, JSv4/Docxodus#1953 |
