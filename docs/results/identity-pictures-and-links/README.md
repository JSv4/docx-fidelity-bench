# Identical inputs, pictures, fields and links (Docxodus #1894, #1906, #1907, #1898, #1899)

Docxodus #1894 found that a comparison of two byte-identical packages that carry pending tracked changes returned the
input with those changes intact, where any other comparison resolves them as accepted first; Reject All of that
redline undid another author's changes. In the browser editor, Docxodus #1906 found that Backspace after an inline
picture removed it from the page but not from the saved document; #1907 that text typed just after a picture was
saved before it; #1898 that Shift+Enter before a field that ends the paragraph saved two breaks, a space typed after a
field was saved as a no-break space, text typed after a page field with an empty result was saved before the field,
and a copy that starts in the host page carried a field's hidden merged value in its HTML; and #1899 that a link whose
address is a merge field could not have its display text edited in place.

The fixes are pull requests: JSv4/Docxodus#1908 (#1894), and the stacked editor fixes JSv4/Docxodus#1910 (#1906),
#1913 (#1898 and #1907) and #1915 (#1899), each on the one before. The #1894 cases were measured at `c50c6938`, the
head of #1908, before it merged as `b06f1855`. The editor cases were measured at `b70e6b12`, the head of #1915, which
holds `main` through `4fbc15b9`, the merge of #1913, and so #1910 too, and #1922, a follow-up to #1913 that #1915 is
stacked on; neither was merged when measured. Re-measure
if a head moves.

## Redline track (`redline-v60`)

| Case | Kind | Baseline `85c0209c` | Fixed: #1908 head `c50c6938` |
| --- | --- | --- | --- |
| `redline-identity-pending` | reproducer | `markup-rejected`, `libreoffice-rejected`, `assertion-revision-count`, `assertion-untracked-text` (body and header) | none |
| `redline-identity-pending-control` | control | none | none |

Each cell lists the failed checks. On the baseline the reproducer's redline is the input itself: it accepts to the
accepted document, but rejects to the inputs with Counsel's changes undone (`first ` and `seven` removed, `closed `
restored), and it holds those three changes as revisions where none is expected. The control, whose right input
changes one unrelated word, already resolves the inputs first and passes on both builds. The authored redlines score
100 on both cases.

## Editor diagnostic (`editor-ui-v3`)

| Case | Issue | Baseline `85c0209c` | Fix stack `b70e6b12` |
| --- | --- | --- | --- |
| `picture-backspace` | #1906 | `sequence`: `Lamp ￼ post` (the picture is still saved) | pass |
| `picture-backspace-control` | #1906 | pass | pass |
| `picture-typing` | #1907 | `sequence`: `Lamp X￼ post` (the text is saved before the picture) | pass |
| `picture-typing-control` | #1907 | pass | pass |
| `break-before-field` | #1898 | `text`: `Pennant \n\nblue` (two breaks) | pass |
| `break-before-field-control` | #1898 | pass | pass |
| `space-after-field` | #1898 | `text`, `shown`, `sequence`: `Flag flag up` with a no-break space (U+00A0) before `up` | pass |
| `space-after-field-control` | #1898 | pass | pass |
| `empty-field-typing` | #1898 | `sequence`: `Page X⟦⟧` (the text is saved before the field) | pass |
| `empty-field-typing-control` | #1898 | pass | pass |
| `host-copy` | #1898 | `clipboard-html-hidden-text`: the clipboard's HTML holds `Kestrel` | pass |
| `host-copy-control` | #1898 | pass | pass |
| `link-display-text` | #1899 | `text`, `shown`: `Check the tide table tonight` (the typed `s` is not saved) | pass |
| `link-display-text-control` | #1899 | pass | pass |

In `sequence`, U+FFFC stands for a picture shown and U+27E6/U+27E7 bracket a field. The eighteen `editor-ui-v1` and
`-v2` cases pass on both builds. On the baseline the merge-built link is a non-editable atom, so the `s` typed inside
its display text is saved nowhere (`text` is `Check the https://example.com/tidestide table tonight`, the hidden
address included); with the fix stack it lands in the link's shown text and the field keeps its merged address.
`break-before-field`'s control types Shift+Enter inside the text before the field: Shift+Enter just before a field
atom whose new line still shows something saves two breaks on the baseline; that is Docxodus #1914, not pinned here.

## Measurement

Every build is a clean checkout at a full commit: `85c0209cdf1d5bbd2d9081dec608b0581ac3dc56` (baseline, `main` when the
fixes were written), `c50c69380bf9cd20e29fe28443ad762d06a789cd` (the head of #1908, for the #1894 cases) and
`b70e6b1270538b63873bccd2f2f2615459539b5d` (the head of #1915, for the editor diagnostic), built with
`bench redline build-docxodus` and, for the editor, `bench build-docxodus`. The fix stack's head also holds Docxodus
#1908 and #1909, merged to `main` after the baseline, which change comparison only, and #1893, which changes undo and
redo: they commit the paragraph's pending typing first, repaint a table cell or note, and keep the caret and ribbon on
their paragraph. The redline
runs used every check the track defines (markup round trips, LibreOffice 24.2.7.2 text round trips, the Open XML SDK
validator and the declared assertions) on Linux; they are `--case` diagnostics, not suite scores. The editor runs used
Playwright's Chromium 158.0.8127.88 with the shipped ribbon bundle of each build, and the validator reported no finding for
any input or saved output. No reference application capture was made for these cases. `Compose.py` reads the five run
folders (authored calibration, baseline and #1908-head redline runs, baseline and fixed editor runs), checks every
package and screenshot against the run's own digests, and writes the sheets and `evidence.json`: each run's failed
checks and output and rendering digests.

## Screenshots

Each redline sheet has a row per renderer (authored calibration, baseline `85c0209c`, fixed `c50c6938`) and three
columns: the package as LibreOffice 24.2.7.2 opens it, and the documents LibreOffice's own Reject All and Accept All
saved during the run, exported to PDF, page 1 at 96 DPI. Each editor sheet puts the shipped ribbon's end-of-action
screenshot from each build side by side, with the checked facts under it.

### `redline-identity-pending`

![redline-identity-pending](redline-identity-pending.png)

### `redline-identity-pending-control`

![redline-identity-pending-control](redline-identity-pending-control.png)

### `picture-backspace`

![picture-backspace](picture-backspace.png)

### `picture-backspace-control`

![picture-backspace-control](picture-backspace-control.png)

### `picture-typing`

![picture-typing](picture-typing.png)

### `picture-typing-control`

![picture-typing-control](picture-typing-control.png)

### `break-before-field`

![break-before-field](break-before-field.png)

### `break-before-field-control`

![break-before-field-control](break-before-field-control.png)

### `space-after-field`

![space-after-field](space-after-field.png)

### `space-after-field-control`

![space-after-field-control](space-after-field-control.png)

### `empty-field-typing`

![empty-field-typing](empty-field-typing.png)

### `empty-field-typing-control`

![empty-field-typing-control](empty-field-typing-control.png)

### `host-copy`

![host-copy](host-copy.png)

### `host-copy-control`

![host-copy-control](host-copy-control.png)

### `link-display-text`

![link-display-text](link-display-text.png)

### `link-display-text-control`

![link-display-text-control](link-display-text-control.png)
