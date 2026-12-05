# Labelled entries and field atoms (Docxodus #1892, #1886)

Docxodus #1892 found that, with `minimumAnchorWordCount` set, a comparison that adds or removes a labelled entry and
also edits a later entry's sentence showed renumbered labels as moved and the edited sentence as a deleted and an
inserted (or moved) paragraph. Docxodus #1886 found edge cases when editing beside a field: in the session API, text
inserted where a field begins or ends went to the wrong side when the field character shared a run with the
neighbouring text, and deleting all of a field's text left an empty field; in the browser editor, edits on both sides
of a field atom rewrote it as text, Delete beside one of several adjacent atoms took more than that atom, Tab right
after typing in a paragraph that shows only a field landed one character late, and a copy wrote hidden merged values
into the clipboard's HTML.

The fixes are stacked pull requests: fix JSv4/Docxodus#1900 (#1892), fix JSv4/Docxodus#1901 (the session edits) and
fix JSv4/Docxodus#1902, #1903 and #1904 (the editor), each on the one before. All were unmerged when measured. The
#1892 cases were measured at `75beac45`, the head of #1900. The #1886 cases were measured at `6b85c6da`, the head of
#1904; it holds #1900 only up to an earlier head (`6cfafb0f`), so it predates `75beac45`. Re-measure if a head moves.

## Redline track (`redline-v59`)

| Case | Kind | Baseline `a0e37584` | Fixed: #1900 head `75beac45` (#1892), #1904 head `6b85c6da` (#1886) |
| --- | --- | --- | --- |
| `redline-labelled-entry-removed-edit` | reproducer | `assertion-renumbered-labels`, `assertion-untracked-text` | none |
| `redline-labelled-entry-added-edit` | reproducer | `assertion-renumbered-labels`, `assertion-untracked-text` | none |
| `redline-labelled-entry-pair-removed-edit` | reproducer | `assertion-renumbered-labels`, `assertion-untracked-text` | none |
| `redline-labelled-entry-edit-control` | control | none | none |
| `redline-field-edge-insert-before-shared` | reproducer | `markup-accepted`, `markup-rejected`, `libreoffice-accepted`, `libreoffice-rejected` | none |
| `redline-field-edge-insert-before-control` | control | none | none |
| `redline-field-edge-insert-after-shared` | reproducer | `markup-accepted`, `libreoffice-accepted` | none |
| `redline-field-edge-insert-after-control` | control | none | none |
| `redline-field-whole-delete` | reproducer | `markup-accepted`, `markup-rejected` | none |
| `redline-field-part-delete-control` | control | none | none |
| `redline-field-whole-delete-tracked` | reproducer | `markup-accepted`, `libreoffice-accepted` | none |
| `redline-field-part-delete-tracked-control` | control | none | none |

Each cell lists the failed checks. On the baseline every #1892 redline still accepts to the revision and rejects to
the original; it fails only the declared assertions, because it marks renumbered labels and the edited sentence as
moves, so the sentence's unchanged words are not untracked text. The existing `redline-numbered-entry-*` cases,
which share the aligner, score 100 on the baseline, on `75beac45` and on `6b85c6da`. On the baseline the
inserted text lands after the field (`before-shared`) or after ` before dusk.` (`after-shared`), and the deletions
leave the REF field's characters and instruction around an empty result. The authored redlines score 100 on all
twelve cases.

## Editor diagnostic (`editor-ui-v2`)

| Case | Kind | Baseline `a0e37584` | Fix stack `6b85c6da` |
| --- | --- | --- | --- |
| `atom-edits` | reproducer | `shown`: `Check the harbour https://example.com/tidestide table, tonight` | pass |
| `atom-edits-control` | control | pass | pass |
| `atom-delete` | reproducer | `text`, `shown`: `Signal moored` (the link and ` ends` are gone) | pass |
| `atom-delete-control` | control | pass | pass |
| `tab-after-typing` | reproducer | `text`, `shown`: `Aye` then the tab | pass |
| `tab-after-typing-control` | control | pass | pass |
| `clipboard-html` | reproducer | `clipboard-html-hidden-text`: `data-field-cached="Kestrelmoored"` | pass |
| `clipboard-html-control` | control | pass | pass |

The ten `editor-ui-v1` cases pass on both builds. On the baseline, `atom-edits` keeps both field pairs and their code but empties their results and writes
the hidden address and the link text before them as plain text, so only the shown text tells it apart. The baseline's
`atom-delete-control` leaves an empty field where the deleted atom was. It shows nothing and saves the same `w:t`
text, so the pair's `text` and `shown` facts pass on both builds; the editor pairs do not count fields after a
deletion. The redline whole-delete cases cover the same residue for `ReplaceTextAtSpan` on a REF field, not for the
editor's Delete on an atom.

## Measurement

Every build is a clean clone at a full commit: `a0e37584870e42b4e231689a9cbcfda0aaaa3779` (baseline),
`75beac45230c031766343826c4ba8ec80a1c48e8` (the head of #1900, for the #1892 cases and the numbered-entry
neighbours) and `6b85c6daa77c316b32ff575338f9da2fbbba4830` (the head of #1904, for the #1886 cases and the editor
diagnostic), built with `bench redline build-docxodus` and, for the editor, `bench build-docxodus`.
The redline runs used every check the track defines (markup round trips, LibreOffice 25.8.7.3 text round trips, the
Open XML SDK validator and the declared assertions) on Linux; they are `--case` diagnostics, not suite scores. The
editor runs used Playwright's Chromium 143.0.7499.4 with the shipped ribbon bundle of each build, and the validator
reported no finding for any input or saved output. No reference application capture was made for these cases.
`Compose.py` reads the six run folders (authored calibration, baseline, #1904-head and #1900-head redline runs,
baseline and fixed editor runs), checks every package and screenshot against the run's own digests, and writes the sheets and
`evidence.json`: each run's failed checks, output and rendering digests, and, for the #1892 reproducers, the label
pairs the baseline left in place and whether it wrote move markup.

## Screenshots

Each redline sheet has a row per renderer (authored calibration, baseline `a0e37584`, and fixed: `75beac45` for the
#1892 cases, `6b85c6da` for the #1886 cases) and three
columns: the package as LibreOffice 25.8.7.3 opens it, and the documents LibreOffice's own Reject All and Accept All
saved during the run, exported to PDF, page 1 at 96 DPI. LibreOffice draws a moved paragraph in green with a double
underline or strike. It also shows a live REF field's result from its bookmark, so the baseline's emptied field
still reads `Pier Nine` there; the markup round trip and the semantic view, which keep the field's characters, are
what fail. Each editor sheet puts the shipped ribbon's end-of-action screenshot from each build side by side, with
the checked facts under it.

### `redline-labelled-entry-removed-edit`

![redline-labelled-entry-removed-edit](redline-labelled-entry-removed-edit.png)

### `redline-labelled-entry-added-edit`

![redline-labelled-entry-added-edit](redline-labelled-entry-added-edit.png)

### `redline-labelled-entry-pair-removed-edit`

![redline-labelled-entry-pair-removed-edit](redline-labelled-entry-pair-removed-edit.png)

### `redline-labelled-entry-edit-control`

![redline-labelled-entry-edit-control](redline-labelled-entry-edit-control.png)

### `redline-field-edge-insert-before-shared`

![redline-field-edge-insert-before-shared](redline-field-edge-insert-before-shared.png)

### `redline-field-edge-insert-before-control`

![redline-field-edge-insert-before-control](redline-field-edge-insert-before-control.png)

### `redline-field-edge-insert-after-shared`

![redline-field-edge-insert-after-shared](redline-field-edge-insert-after-shared.png)

### `redline-field-edge-insert-after-control`

![redline-field-edge-insert-after-control](redline-field-edge-insert-after-control.png)

### `redline-field-whole-delete`

![redline-field-whole-delete](redline-field-whole-delete.png)

### `redline-field-part-delete-control`

![redline-field-part-delete-control](redline-field-part-delete-control.png)

### `redline-field-whole-delete-tracked`

![redline-field-whole-delete-tracked](redline-field-whole-delete-tracked.png)

### `redline-field-part-delete-tracked-control`

![redline-field-part-delete-tracked-control](redline-field-part-delete-tracked-control.png)

### `atom-edits`

![atom-edits](atom-edits.png)

### `atom-edits-control`

![atom-edits-control](atom-edits-control.png)

### `atom-delete`

![atom-delete](atom-delete.png)

### `atom-delete-control`

![atom-delete-control](atom-delete-control.png)

### `tab-after-typing`

![tab-after-typing](tab-after-typing.png)

### `tab-after-typing-control`

![tab-after-typing-control](tab-after-typing-control.png)

### `clipboard-html`

![clipboard-html](clipboard-html.png)

### `clipboard-html-control`

![clipboard-html-control](clipboard-html-control.png)
