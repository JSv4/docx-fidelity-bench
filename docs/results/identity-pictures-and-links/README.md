# Identical inputs, pictures, fields and links (Docxodus #1894, #1906, #1907, #1898, #1899)

Docxodus #1894 found that a comparison of two byte-identical packages that carry pending tracked changes returned the
input with those changes intact, where any other comparison resolves them as accepted first; Reject All of that
redline undid another author's changes. In the browser editor, Docxodus #1906 found that Backspace after an inline
picture removed it from the page but not from the saved document; #1907 that text typed just after a picture was
saved before it; #1898 that Shift+Enter before a field that ends the paragraph saved two breaks, a space typed after a
field was saved as a no-break space, text typed after a page field with an empty result was saved before the field,
and a copy that starts in the host page carried a field's hidden merged value in its HTML; and #1899 that a link whose
address is a merge field could not have its display text edited in place. Its fix left two defects in those links:
deleting all of the display text of a link to a merged script address kept the field and its address, and Backspace at
the start of a link's display text right after a link that shows only a note citation stepped past the citation and
deleted the space before it.

The fixes are pull requests: JSv4/Docxodus#1908 (#1894); the editor fixes JSv4/Docxodus#1910 (#1906), #1913 (#1898
and #1907), #1922 and #1915 (#1899), all since merged; and #1923, the follow-up to #1915. The #1894 cases were measured
at `c50c6938`, the head of #1908, before it merged as `b06f1855`. The first seven editor pairs were measured at
`206c73bf`, `main` after those merges, and the two follow-up pairs at `206c73bf` and at `03fb1b23`, the head of #1923,
not merged when measured. Re-measure if a head moves.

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

| Case | Issue | Baseline `85c0209c` | Main `206c73bf` |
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

| Case | Issue | Main `206c73bf` | Follow-up: #1923 head `03fb1b23` |
| --- | --- | --- | --- |
| `script-link-display-text` | #1899 | `text`, `fields`: `Check the javascript:void(0) tonight`, 2 fields (the field and its merged address stay) | pass |
| `script-link-display-text-control` | #1899 | pass | pass |
| `backspace-beside-citation` | #1899 | `text`, `shown`: `Moor at thetide table tonight` (the space before the cited link is deleted) | pass |
| `backspace-beside-citation-control` | #1899 | pass | pass |

In `sequence`, U+FFFC stands for a picture shown and U+27E6/U+27E7 bracket a field. The eighteen `editor-ui-v1` and
`-v2` cases pass on all three builds. On the baseline the merge-built link is a non-editable atom, so the `s` typed inside
its display text is saved nowhere (`text` is `Check the https://example.com/tidestide table tonight`, the hidden
address included); with the fix stack it lands in the link's shown text and the field keeps its merged address.
`break-before-field`'s control types Shift+Enter inside the text before the field: Shift+Enter just before a field
atom whose new line still shows something saves two breaks on the baseline; that is Docxodus #1914, not pinned here.
On the baseline the follow-up pairs fail alike, reproducer and control, as the merge-built link is still an atom there.
On `main` a merged `javascript:void(0)` loses its `href` when rendered and the editor did not take the link's hidden
address markers for a link's, so deleting the display text left the field. At `03fb1b23` Backspace beside the citation
does nothing, as beside a note's number, and the citation stays on the page; at the follow-up's first head, `5beb6dda`,
it took the citation's box from the page, which the session keeps.

## Measurement

Every build is a clean checkout at a full commit: `85c0209cdf1d5bbd2d9081dec608b0581ac3dc56` (baseline, `main` when the
fixes were written), `c50c69380bf9cd20e29fe28443ad762d06a789cd` (the head of #1908, for the #1894 cases),
`206c73bf4ec3081a0837f407e1cf046f1953afeb` (`main` with the editor fixes merged) and
`03fb1b2302d89419cd95bbcd208678a59be5bbfc` (the head of #1923), built with `bench redline build-docxodus` and, for the
editor, `bench build-docxodus`. `main` also holds changes merged after the baseline that these cases do not exercise,
among them Docxodus #1908 and #1909, which change comparison only, and #1893, which changes undo and redo. The redline
runs used every check the track defines (markup round trips, LibreOffice 24.2.7.2 text round trips, the Open XML SDK
validator and the declared assertions) on Linux; they are `--case` diagnostics, not suite scores. The editor runs used
Playwright's Chromium 158.0.8127.88 with the shipped ribbon bundle of each build, and the validator reported no finding for
any input or saved output. No reference application capture was made for these cases. `Compose.py` reads the six run
folders (authored calibration, baseline and #1908-head redline runs; baseline, `main` and #1923-head editor runs),
checks every package and screenshot against the run's own digests, and writes the sheets and `evidence.json`: each
run's failed checks and output and rendering digests.

## Screenshots

Each redline sheet has a row per renderer (authored calibration, baseline `85c0209c`, fixed `c50c6938`) and three
columns: the package as LibreOffice 24.2.7.2 opens it, and the documents LibreOffice's own Reject All and Accept All
saved during the run, exported to PDF, page 1 at 96 DPI. Each editor sheet puts the shipped ribbon's end-of-action
screenshots from the build before the fix and the build with it side by side (baseline and `main` for the first seven
pairs, `main` and the #1923 head for the follow-up pairs), with the checked facts under each.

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

### `script-link-display-text`

![script-link-display-text](script-link-display-text.png)

### `script-link-display-text-control`

![script-link-display-text-control](script-link-display-text-control.png)

### `backspace-beside-citation`

![backspace-beside-citation](backspace-beside-citation.png)

### `backspace-beside-citation-control`

![backspace-beside-citation-control](backspace-beside-citation-control.png)
