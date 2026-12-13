# Re-indented definitions, and keys in notes, beside deletions, atoms and citations (Docxodus #1924 to #1928, #1939)

Six Docxodus defects, each pinned by a reproducer and a control: one in comparison, in `redline-v60`
([contract](../../REDLINE.md)), and five in the shipped browser editor, in the unweighted `editor-ui-v4` diagnostic
([contract](../../editor/README.md)).

- **Re-indented numbering and styles parts** ([#1939](https://github.com/JSv4/Docxodus/issues/1939)): when the
  revision's numbering and styles parts are laid out one element to a line, as a pretty-printing writer saves them, the
  comparison copied every list definition again, moved each list paragraph to the copy with a `w:pPrChange`, and
  tracked a change that changes nothing in each style with properties.
- **Enter in a footnote** ([#1925](https://github.com/JSv4/Docxodus/issues/1925)): the split came one character before
  the caret, because the note's text starts with the space after its number.
- **Enter just before a tracked deletion** ([#1926](https://github.com/JSv4/Docxodus/issues/1926)): text typed next
  was saved after the deletion the new paragraph starts with.
- **Ctrl+B with a collapsed caret** ([#1927](https://github.com/JSv4/Docxodus/issues/1927)): the caret went to the
  paragraph's start, so the next character did too.
- **Tab before a field atom, and a click on a list number** ([#1928](https://github.com/JSv4/Docxodus/issues/1928)):
  the typed character was saved before the tab; after a click on an item's number, nothing typed was saved.
- **A word deletion that takes a note citation in a list item** ([#1924](https://github.com/JSv4/Docxodus/issues/1924)):
  the item stayed on the page without its citation, so every later citation showed the number of the note before it.

The fixes are the Docxodus pull requests JSv4/Docxodus#1942 to #1948, now merged: #1943 (#1939), #1944 (#1925), #1945
(#1926), #1946 (#1927), #1947 (#1928) and #1948 (#1924), on #1942 (#1938, see below). They were measured on Docxodus
`main` `5eda2130`, which holds all of them, and the comparison cases also at `718b19f9`, the head of #1943 before it
merged. While the pull requests were open, their stacked heads `7bc46d88` and `729a64e9` passed all fifteen cases too;
the review changes merged after those heads leave every saved-document fact and page observation of the twelve editor
cases as they were on `729a64e9`.

| Case | Track | Kind | `main` `be7ca737` (before) | `718b19f9` (#1943) | `main` `5eda2130` (fixed) |
| --- | --- | --- | --- | --- | --- |
| `redline-reindented-definitions` | redline | reproducer | 0: `revision-count` 13 (2 due): 3 list `w:pPrChange`, 4 style `w:pPrChange` and 4 `w:rPrChange` | 100 (2) | 100 (2) |
| `redline-reindented-definitions-control` | redline | control | 100 (2) | 100 (2) | 100 (2) |
| `redline-reindented-definitions-defaults-control` | redline | control | 100 | 100 | 100 |
| `note-enter` | editor | reproducer | fail `noteText`: ` Terns circle the boo` / `m at dusk.` | not measured | pass: ` Terns circle the boom` / ` at dusk.` |
| `note-enter-control` | editor | control | pass | not measured | pass |
| `enter-before-deletion` | editor | reproducer | fail `marked`, `flow`: `Flag raised` / `[- at the pier-]X` | not measured | pass: `Flag raised` / `X[- at the pier-]` |
| `enter-before-deletion-control` | editor | control | pass: `[- at the pier-]X` | not measured | pass |
| `bold-collapsed-caret` | editor | reproducer | fail `text`: `XHull painted green` | not measured | pass: `HullX painted green` |
| `bold-collapsed-caret-control` | editor | control | pass: `Hull X green`, `X` bold | not measured | pass |
| `tab-before-atom` | editor | reproducer | fail `text`, `shown`: `Halyard X\tready` | not measured | pass: `Halyard \tXready`, two fields, code kept |
| `tab-before-atom-control` | editor | control | pass | not measured | pass |
| `list-number-click` | editor | reproducer | fail `marked`: nothing saved | not measured | pass: `XCoil the line` (a click on the part of the number the handle leaves showing) |
| `list-number-click-control` | editor | control | pass | not measured | pass |
| `list-citation-delete` | editor | reproducer | fail `page-citations`: the page shows one citation, numbered `1` | not measured | pass: `1`, `2` |
| `list-citation-delete-control` | editor | control | pass | not measured | pass |

Each reproducer fails on `be7ca737` only on its own defect's checks. The redline counts are the declared
`revision-count` v2 bound's observations: on `be7ca737` the reproducer's redline moves the three list paragraphs from
numIds 1 and 2 to copies 3 and 4 of the same definitions, and its styles part holds a no-op `w:pPrChange` and
`w:rPrChange` in each of Normal, List Paragraph, Heading 1 and Strong. Both round trips, LibreOffice's included, pass it,
as they pass the fixed redline; LibreOffice's own Reject All of the `be7ca737` redline does draw the level-2 item as `2.`
rather than `a)` (its text view, which the comparison reads, holds no numbers). In the list citation reproducer, the
saved document is the same on both builds (both citations kept, `Hoist the  at dawn`); only the page differs.

Seventeen related redline cases (the indented-copy pair, the picture-bullet lists, the numbered entries, the style-id
pair and the default-spacing cases) score 100 on all three builds and in the authored calibration. The twenty-six
earlier editor cases pass on both builds. The `editor-ui-v3` runner of `1ad6d84`, run on both builds, observes the same
checks, saved-document facts (the v4 facts included) and observations for those twenty-six as this one
(`evidence.json`, `editor.v3Runner`). The Open XML SDK validator reports no finding for any editor input or saved
output, and no page error is recorded. `evidence.json` records every outcome of the runs `Compose.py` reads; the
scratch runs named below are not in it.

## Observations, not checked

The first two are Docxodus behaviour, the same on every build measured, and are filed in
[JSv4/Docxodus#1940](https://github.com/JSv4/Docxodus/issues/1940). None is a Word capture.

- **A list number under the block handle.** In the shipped ribbon the block handle, shown while the pointer is over a
  block, sits just left of the block's box, which is where a hanging list number is drawn: over a list item it covers
  the left 18 of the number's 24 pixels. A click on the number's centre lands on the handle and opens the block's move
  menu, and the character typed next is saved nowhere: a first run of this diagnostic, which clicked the centre,
  measured that on `be7ca737` and on `7bc46d88`, and scratch runs of the same click on `729a64e9` and `5eda2130` save
  nothing too (focus goes to the menu's `Move up`). The fix applies where the click reaches the number, which the diagnostic's click now
  ensures; each run records what the centre would have reached (`docx-block-handle`).
- **Text typed right after a note citation.** With the caret placed right after a citation (the start of the text that
  follows it), a typed character shows after the citation, but once focus leaves the paragraph is drawn again with the
  character before it, and it is saved there, on `be7ca737`, `7bc46d88`, `729a64e9` and `5eda2130` (scratch runs). Typed at the end of
  the paragraph, it is saved after the citation, so the citation pair types there.
- **Which paragraph keeps the deletion after End and Enter.** In `enter-before-deletion-control`, both builds move the
  deletion into the new paragraph (`Flag raised` / `[- at the pier-]X`); a word processor that inserts the paragraph
  mark at the caret leaves it in the first. Both put the typed character after it and split after `Flag raised`, which
  is all the control declares (`flow`, `shownParagraphs`, two paragraphs).
- **Ctrl+B with a collapsed caret bolds the whole paragraph** on both builds, as Docxodus documents; the issue reports
  that Word bolds the word under the caret. The reproducer declares only where the character goes, so it does not check
  that Ctrl+B did anything.

## Limits

- `note-enter`'s control presses Enter in a body paragraph, whose text starts with a word. The trigger is the leading
  space, in any paragraph, so a fix that moved every note offset by one would pass both cases.
- `list-citation-delete`'s saved document follows Chromium's word boundary across the citation and Docxodus's rule that
  a word deletion keeps the citation; `citations` reads the numbers shown, not where each one links.
- No #1939 case changes a list definition under the laid-out layout, and no assertion reads a paragraph's list or level.
  The issue's own reproducer ran from a laid-out original to a compact revision; these cases run the other way, and the
  fix compares both sides without their layout.
- Of #1928's reproduced items, Tab before a tracked deletion, Shift+Enter after text typed into an empty paragraph and
  ArrowUp/ArrowDown between paragraphs are not cased. `evidence.json` holds one run per build; the runs made while
  authoring the cases, three on `be7ca737`, gave the same outcomes for every case whose declaration had not changed.

## Not cased: shared pending changes under `PreserveInputRevisions` (#1938)

JSv4/Docxodus#1942 fixes a pending change both inputs carry being lost, under `PreserveInputRevisions`, when one input
is indented. The redline track cannot score it: its adapter cannot turn the setting on, and every case requires Reject
All of the redline to reproduce the original, which a correct preserving redline does not, since Reject All rejects the
kept change too. See `docs/REDLINE.md`.

## Measurement

Every build is a clean detached checkout at a full commit, `be7ca737a6347582fc7d1647275157388772f428` (Docxodus
`main` before the fixes), `718b19f9d4e49ed1e10670e2181c6dfe3f62c9b5` (head of #1943) and `5eda21309ea0f0a0c2b475255ede368875ad1c7c`
(Docxodus `main` with #1942 to #1948 merged), made with `bench redline build-docxodus` for the comparison cases and `bench
build-docxodus` for the editor; the editor runner builds each one's `build:editor-bundle` and drives it in Playwright's
Chromium 143.0.7499.4 on Linux. LibreOffice is 25.8.7.3. The validator was built with `bench redline build-validator`.
`Compose.py` reads the four `bench redline run --case` outputs and the two `bench.editor` outputs, checks every package
and screenshot against the run's own digests, and writes the sheets and `evidence.json`. Every run here is a focused
diagnostic, not a full-suite score. No reference application capture was made.

To re-measure a moved head, build it, run the diagnostics into new output directories as the contracts describe, and
recompose:

```sh
python3 docs/results/reindented-definitions-and-editor-keys/Compose.py AUTHORED BEFORE FIX_1943 FIXED EDITOR_BEFORE EDITOR_FIXED [V3_BEFORE V3_FIXED]
```

## Screenshots

Redline sheets have a row each for the authored calibration and the three builds, and columns for LibreOffice's PDF
of the redline as opened, after its Reject All and after its Accept All. Editor sheets put the shipped ribbon's
end-of-action screenshot from each build side by side, cropped alike, with the checked facts under it.

### `redline-reindented-definitions`

![redline-reindented-definitions](redline-reindented-definitions.png)

### `redline-reindented-definitions-control`

![redline-reindented-definitions-control](redline-reindented-definitions-control.png)

### `redline-reindented-definitions-defaults-control`

![redline-reindented-definitions-defaults-control](redline-reindented-definitions-defaults-control.png)

### `note-enter`

![note-enter](note-enter.png)

### `note-enter-control`

![note-enter-control](note-enter-control.png)

### `enter-before-deletion`

![enter-before-deletion](enter-before-deletion.png)

### `enter-before-deletion-control`

![enter-before-deletion-control](enter-before-deletion-control.png)

### `bold-collapsed-caret`

![bold-collapsed-caret](bold-collapsed-caret.png)

### `bold-collapsed-caret-control`

![bold-collapsed-caret-control](bold-collapsed-caret-control.png)

### `tab-before-atom`

![tab-before-atom](tab-before-atom.png)

### `tab-before-atom-control`

![tab-before-atom-control](tab-before-atom-control.png)

### `list-number-click`

![list-number-click](list-number-click.png)

### `list-number-click-control`

![list-number-click-control](list-number-click-control.png)

### `list-citation-delete`

![list-citation-delete](list-citation-delete.png)

### `list-citation-delete-control`

![list-citation-delete-control](list-citation-delete-control.png)
