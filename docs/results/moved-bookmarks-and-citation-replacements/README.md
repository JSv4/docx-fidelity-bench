# Bookmarks on other text than before, and text replaced beside a note citation (Docxodus #1957, #1958)

Focused runs of the six cases `redline-v67` adds for Docxodus [#1957](https://github.com/JSv4/Docxodus/issues/1957)
([contract](../../REDLINE.md)) and of the whole `editor-ui-v6` diagnostic, whose six new cases are for
[#1958](https://github.com/JSv4/Docxodus/issues/1958) ([contract](../../editor/README.md)). Measured on Docxodus `main`
`2600ce65` (before the fixes) and `5bec9f0b` (the head of the unmerged stack of fixes, JSv4/Docxodus#2002 and #2003), with
LibreOffice 24.2.7.2 and the Open XML SDK validator. These are not suite scores. No reference application output was
captured; the behaviour the cases pin is the issues' own.

- **Bookmarks on other text than before.** The revision has a clause's bookmark on other text than the original.
  Accept All must give the revised range and Reject All the original's. `2600ce65` kept one of the two for both views.
- **Text replaced beside a note citation.** A paragraph ends with a footnote's citation, and the user replaces a selection
  that starts right after it, or types where words after it were deleted. The citation must stay before the new text.

In the editor rows, `^` is the citation, as the `cited` check reads the saved document.

| Case | Track | Kind | `2600ce65` (before) | `5bec9f0b` (fixed) |
| --- | --- | --- | --- | --- |
| `redline-bookmark-moved-to-edited-clause` | redline | reproducer | 0: `markup-rejected`, the bookmark stays on the revised clause | 100 |
| `redline-bookmark-moved-to-edited-clause-control` | redline | control | 100 | 100 |
| `redline-bookmark-grown-into-next-clause` | redline | reproducer | 0: `markup-rejected`, the bookmark still ends a clause late | 100 |
| `redline-bookmark-grown-into-next-clause-control` | redline | control | 100 | 100 |
| `redline-consolidate-bookmark-moved` | redline | reproducer | 0: `markup-accepted` and `markup-reviewer-Reviewer2`, the bookmark stays on the original's clause | 100 |
| `redline-consolidate-bookmark-moved-control` | redline | control | 100 | 100 |
| `enter-over-text-after-citation` | editor | reproducer | fail `cited`: `Signal the pilot` / `^pennant at dawn.` | pass: `Signal the pilot^` / `pennant at dawn.` |
| `enter-over-text-after-citation-control` | editor | control | pass | pass |
| `type-over-text-after-citation` | editor | reproducer | fail `cited`: `Signal the pilotX^pennant at dawn.` | pass: `Signal the pilot^Xpennant at dawn.` |
| `type-over-text-after-citation-control` | editor | control | pass | pass |
| `type-after-deletion-after-citation` | editor | reproducer | fail `cited`: `Signal the pilotX^` | pass: `Signal the pilot^X` |
| `type-after-deletion-after-citation-control` | editor | control | pass | pass |

The authored redlines score 100 on all six comparison cases. The sixty-four earlier editor cases pass on both
builds, and no page error is recorded.

What a pass depends on:

- **The stored redline names a moved bookmark twice.** No one range serves both views in these cases, so the authored
  redlines and the fix insert the revised range and delete the original's, both under the same name. That is why
  only the controls declare `bookmark-names`, which allows a name once in the stored redline. LibreOffice does not track bookmarks:
  its own Accept All and Reject All keep both pairs and rename the second `_RefDeposit_Copy_1`, so the name stays on the
  original's clause. Its comparisons here read the text only.
- **Not a Word capture.** That a citation stays with the text in front of it when what follows is replaced is how the
  editor treats a plain Enter since #1958's first fix; no Word recording was made here.
- **The browser.** Both editor runs used the Chromium recorded in `evidence.json`, the one installed on the machine, not
  the revision Playwright pins for the harness.

Each redline sheet shows, per build, the redline as LibreOffice opens it and the documents its own Reject All and Accept
All saved, page 1 at 96 DPI, with the failed checks; a page does not show a bookmark, so the difference is in the checks.
Each editor sheet shows the shipped ribbon at the end of the keys, before and after, with the paragraphs as saved.
`evidence.json` records each build's outcome, failed checks, differences and output digests; `Compose.py` made both from the
five runs.
