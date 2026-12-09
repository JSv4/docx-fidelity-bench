# Line breaks, list deletions and rich paste in the editor (Docxodus #1911, #1912, #1914, #1916)

Four defects in the shipped Docxodus browser editor, each pinned by a reproducer and a control in the unweighted
`editor-ui-v3` diagnostic ([contract](../../editor/README.md)):

- **Shift+Enter just before a tracked deletion** ([#1912](https://github.com/JSv4/Docxodus/issues/1912)): with
  revisions shown inline, Shift+Enter at the end of a paragraph's live text, just before the tracked deletion that ends
  it, and one typed character saved two `w:br`, the character between them.
- **Shift+Enter just before a field atom** ([#1914](https://github.com/JSv4/Docxodus/issues/1914)): the same before an
  IF field whose code holds a merge field's result (one non-editable unit, an "atom") that shows a word.
- **A list item's tracked deletion on the page** ([#1916](https://github.com/JSv4/Docxodus/issues/1916)): with tracking
  on, letters deleted at the end of a list item were saved as a `w:del`, but once focus left the item the page showed
  no deletion there; the letters were simply gone.
- **Rich paste into a paragraph that holds text** ([#1911](https://github.com/JSv4/Docxodus/issues/1911)): a bold word
  and an `https` link pasted with Ctrl+V were saved as plain text.

The fixes are three Docxodus pull requests, now merged: JSv4/Docxodus#1929 (#1912 and #1914), JSv4/Docxodus#1930
(#1916) and JSv4/Docxodus#1931 (#1911). They were measured on Docxodus `main` `a912982b`, which holds all three.

| Case | Kind | Baseline `8d41e492` | Fixed `a912982b` |
| --- | --- | --- | --- |
| `break-before-deletion` | reproducer | `text`, `shown`: `Lamp lit\nX\n`; `marked`: `Lamp lit\nX\n[- at dusk-]` | pass: `Lamp lit\nX[- at dusk-]` |
| `break-before-deletion-control` | control | pass: `Lamp lit\nX` | pass |
| `break-before-atom` | reproducer | `text`, `shown`: `Pilot boat \nX\nready` | pass: `Pilot boat \nXready`, two fields, code kept |
| `break-before-atom-control` | control | pass: `Pilot boat \nXready` | pass |
| `list-deletion-shown` | reproducer | `page-deletion`: the item shows `2. Stow the oa` and no deletion | pass: `rs` shown as a deletion under `2.` |
| `list-deletion-shown-control` | control | pass | pass |
| `paste-formatting` | reproducer | `bold`: none, `links`: none (text `Moor Kestrel at the east quay, then signal.` kept) | pass: `Kestrel` bold, `east quay` linked to `https://example.com/berths` |
| `paste-formatting-control` | control | pass | pass |

On both builds the list reproducer saves `Stow the oa[-rs-]` in a `w:del`, shows `2.` before the edit and after the
click, and moves focus to the clicked paragraph; only the page's deletion differs. On both builds the controls and the
eighteen `editor-ui-v1`/`v2` cases pass with no failed check (recorded in `evidence.json`). The `editor-ui-v2` runner
of `805d672`, run on both builds, observes the same checks, saved-document facts and clipboard and badge observations for
those eighteen as this one, whose shared caret helper changed. The external Open XML SDK
validator reports no finding for any of the twenty-six inputs or saved outputs, and no page error is recorded. After the
list cases' tracked Backspaces, the ribbon's change count still reads `No tracked changes` on both builds while the
saved document holds the deletion; it is recorded, not checked.

## Measurement

Every build is a clean `git worktree add --detach` checkout at a full commit,
`8d41e492faf23c3bde4dcf4012126ab29e76ccc3` (baseline, Docxodus `main`) and `a912982bc498f2e35e909133906a867f533a852c`
(the fix stack), built with `bench build-docxodus`; the runner builds each one's `build:editor-bundle` and drives it in
Playwright's Chromium 143.0.7499.4 on Linux. The validator was built with `bench redline build-validator`. `Compose.py`
reads the two `bench.editor` outputs, checks every screenshot and saved package against the run's own digests, and
writes the sheets and `evidence.json` (each build's outcome and checked facts per case, and every earlier case's
outcome). No reference application capture was made for these cases.

## Screenshots

Each sheet puts the shipped ribbon's end-of-action screenshot from each build side by side, cropped alike, with the
checked facts under it. The list sheets show the page after the click on the plain paragraph.

### `break-before-deletion`

![break-before-deletion](break-before-deletion.png)

### `break-before-deletion-control`

![break-before-deletion-control](break-before-deletion-control.png)

### `break-before-atom`

![break-before-atom](break-before-atom.png)

### `break-before-atom-control`

![break-before-atom-control](break-before-atom-control.png)

### `list-deletion-shown`

![list-deletion-shown](list-deletion-shown.png)

### `list-deletion-shown-control`

![list-deletion-shown-control](list-deletion-shown-control.png)

### `paste-formatting`

![paste-formatting](paste-formatting.png)

### `paste-formatting-control`

![paste-formatting-control](paste-formatting-control.png)
