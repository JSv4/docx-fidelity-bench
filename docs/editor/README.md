# Editor browser diagnostic v8

This unweighted diagnostic exercises the shipped `mountRibbon` and `DocxEditor` surface.
It is separate from the PDF and redline metrics. It does not claim Word layout parity or
satisfy the standalone PDF export's browser-sandbox eligibility contract.

Seventy-four original inputs form thirty-seven reproducer/control pairs: empty move/custom-XML review counts,
unanchored revision lookup, ArrowRight across a tab, actual plain/rich clipboard copy
with inline or class-based formatting, (v2, Docxodus #1886) four edits beside field atoms, (v3, Docxodus
#1911, #1912, #1914 and #1916) a line break before a deletion or an atom, a list item's tracked deletion on the page,
and a rich paste into a paragraph that holds text, (v4) thirteen gestures beside pictures, fields, links and note
citations, (v5, Docxodus #1924 to #1928) Enter in a footnote and before a tracked deletion, Ctrl+B with a collapsed
caret, Tab before an atom, a click on a list item's number, and a word deletion that takes a note citation in a list
item, (v6, Docxodus #1958) text replaced or typed right after a note citation, (v7, Docxodus #2004) Enter over a word
selected within one paragraph, and (v8, Docxodus #2037) the first of two equal words deleted. `bench/editor_fixtures.py` authors the complete OOXML, Cedar, lamp and harbour text, field instructions,
list numbering, footnotes, clipboard markup, an 8 by 8 solid-colour PNG, identities, expected text and native carrier counts. No
product fixtures, test
harness, private editor state, imported document, or generation helper is copied in.

A field whose code holds another field's result (an IF that tests a merge field, and, until Docxodus #1899, a
link whose address is a merge field) is one non-editable atom in the editor. The v2 pairs act beside one; their
expectations hold whether the merge-built link is an atom or, as v4's `link-display-text` requires, a link whose
display text is edited in place:

| Pair | Gesture | Control |
| --- | --- | --- |
| `atom-edits` | type before and after a merge-built link, then leave the paragraph | type after it only |
| `atom-delete` | ArrowRight over the first of three adjacent atoms, the last a merge-built link, then Delete | the same, three IF atoms |
| `tab-after-typing` | type at the end of a paragraph that shows only a field, ArrowLeft, Tab | the field shows a word |
| `clipboard-html` | select the paragraph and copy | the IF's code holds the same word literally, not as a nested result |

Version 2 adds three saved-document facts, checked only where a case declares them: `shown`, the
text a reader sees (each run's own `w:t`, `w:tab`, `w:br` and `w:cr`, outside deletions, outside
runs whose direct properties set `w:vanish` and outside every field's code, so a nested result stays
hidden; paragraph and run properties, such as tab stops, are never text, and hidden text set by a
style is not resolved); `fields`, the number of complex and simple fields outside deletions; and
`code`, every field instruction outside deletions, joined in order. A merge-built link rewritten as text keeps the saved `w:t` text but not what is
shown. The `clipboard-html` action grants the page clipboard access, reads the clipboard's own
`text/plain` and `text/html` after a real Ctrl+C, and requires the plain text shown and no hidden
merged value anywhere in the HTML, attributes included. The ten v1 inputs, gestures and checks are
unchanged.

The v3 pairs (version 3) edit beside content that holds no caret, in a list, and by pasting:

| Pair | Issue | Gesture | Control |
| --- | --- | --- | --- |
| `break-before-deletion` | [#1912](https://github.com/JSv4/Docxodus/issues/1912) | caret at the end of `Lamp lit`, just before a tracked deletion of ` at dusk` that ends the paragraph; Shift+Enter, type `X`, leave the paragraph | the paragraph has no deletion |
| `break-before-atom` | [#1914](https://github.com/JSv4/Docxodus/issues/1914) | the same just before an IF atom (its code holds a merge field's result) that shows `ready` | the field is a plain merge field, not an atom |
| `list-deletion-shown` | [#1916](https://github.com/JSv4/Docxodus/issues/1916) | tick the ribbon's own Track changes box; two Backspaces at the end of `Stow the oars`, the second item of a list continued past a plain paragraph (it shows `2.`); a real click on that plain paragraph | the edited paragraph is plain, not a list item |
| `paste-formatting` | [#1911](https://github.com/JSv4/Docxodus/issues/1911) | put `<b>Kestrel</b> at the <a href="https://example.com/berths">east quay</a>` (and its plain text) on the clipboard; caret after `Moor ` in `Moor , then signal.`; real Ctrl+V, leave the paragraph | the same paste into an empty paragraph |

Each control differs from its reproducer only in the defect's trigger. Version 3 adds three saved-document facts,
checked only where a case declares them: `marked`, one string per paragraph (`w:p`, in document order) holding what
`shown` reads plus deleted text (`w:delText`, deleted tabs and breaks), with inserted text in `[+…+]` and deleted text
in `[-…-]` (adjacent marks of one kind join; revision marks on a paragraph mark or run properties are not text), so a
second break or text typed past a deletion is visible; `bold`, each stretch of shown text whose runs set `w:b` in their
own properties (bold set by a style is not resolved); and `links`, each `w:hyperlink` outside deletions as its shown
text and target, read through the document's relationships part (or `#` and the bookmark). The `list-deletion-shown`
action also reads the page: the item's number (the text of its list marker, or none outside a list) before the edit and
again after the click, which must both be the declared number; the text of the deletion marks the public
`revisionElements()` finds in the item once focus has left (the item is found again by its text, as a redraw replaces
it); and that focus moved to the clicked paragraph, the move a redraw during the blur could cancel. The
`paste-formatting` action grants the page clipboard access and writes the declared `text/plain` and `text/html`
with the asynchronous clipboard API before the real Ctrl+V. The paste ends at a comma, so no whitespace at its edges
depends on how the browser pastes. The eighteen v1 and v2 inputs, gestures and checks are unchanged; their shared
caret helper now also looks past the first paragraph and places the caret after a given text (`at`), which a
one-paragraph input does not change. [Measured outcomes and labelled screenshots](../results/editor-breaks-lists-paste/README.md).

Version 4 adds thirteen pairs, each a declared `gesture`: its steps (a caret placed in the rendered text, real
key presses and typing, or a copy) run in order, then the caret leaves the paragraph and the document is saved.
The caret steps act in the first paragraph, except `note-end`, which puts the caret at the end of the first paragraph
the page view's note areas show; an input may hold more paragraphs.

| Pair | Issue | Gesture | Control |
| --- | --- | --- | --- |
| `picture-backspace` | #1906 | Backspace just after an inline picture | Backspace one character later |
| `picture-typing` | #1907 | type just after an inline picture | type just before it |
| `break-before-field` | #1898 | Shift+Enter just before a field that shows nothing and ends the paragraph | Shift+Enter inside the text before it |
| `space-after-field` | #1898 | type ` up` after a field that ends the paragraph | the paragraph ends in a word |
| `empty-field-typing` | #1898 | in the page view, type just after a page field with an empty result | type just before it |
| `host-copy` | #1898 | select from the page's own heading into the paragraph and copy | the field's word is literal code |
| `link-display-text` | #1899 | type inside a merge-built link's display text | the link's address is literal |
| `script-link-display-text` | #1899 | Backspace over all of the display text of a link to a merged `javascript:void(0)` | the merged address is a web address |
| `backspace-beside-citation` | #1899 | Backspace at the start of a link's display text, right after a link that shows only a footnote citation | a space between the two links |
| `delete-before-citation-tab` | #1923 | Delete just before a footnote citation followed by a tab | no citation: Delete takes the tab |
| `delete-before-citation-join` | #1923 | Delete just before a footnote citation that ends its paragraph | no citation: Delete joins the next paragraph |
| `backspace-over-deletion-to-citation` | #1923 | with revisions shown, Backspace just after a deleted word that follows a footnote citation | no citation: Backspace steps over the deletion and takes the `4` before it |
| `delete-end-of-split-note-part` | #1923 | in the page view, Delete at the end of the part of a long footnote paragraph that the page it starts on shows, the rest on a later page | a short note: Delete at the end of its first paragraph joins the second |

Version 4 adds five saved-document facts. `notes` counts the footnote and endnote citations
(`w:footnoteReference`, `w:endnoteReference`) outside deletions, `paragraphs` the
paragraphs directly in the body (not those in tables or text boxes), `noteParagraphs` the paragraphs of the footnotes,
their separators left out, and `noteText` those paragraphs' text, one line each, deletions left out. `sequence` is `shown`, with U+FFFC for each picture shown (a `w:drawing` or `w:pict`
outside every field's code and outside runs with direct `w:vanish`), and each outermost complex or simple
field outside deletions bracketed by U+27E6 where it begins and U+27E7 where it ends. Text typed beside a picture or
a field that adds no text saves the same `text` on either side of it; only the sequence tells them apart. `host-copy`
starts its selection outside the editor, so the browser, not the editor, writes the clipboard; it requires no hidden
merged value anywhere in the clipboard's `text/html`, attributes included. The host page takes `?paginated=1` for
the page view. The twenty-six v1, v2 and v3 inputs, gestures and checks are unchanged. Shift+Enter just before a field atom
whose new line still shows something (its text, or text after it) also saves two breaks, measured on Docxodus
`85c0209c`; that is Docxodus #1914, which v3's `break-before-atom` pins.

The citation pairs check the saved document only: that it keeps the citation, and the space, tab or paragraph
break beside it. What the page shows is not observed, so an editor that removed a citation's box from the page while
the document kept the citation would still pass them.

The v5 pairs (version 5) press keys and click where the caret has no plain text to stand in. Each case declares its
`keys`, run in order: `caret` places the caret as a click would (the existing helper: `before`, `after` or `at` some
text, in the first editable paragraph, body or note, that holds it), `select` selects the first occurrence of a text,
`press` and `type` are real key presses and typing, and `click` is a real mouse click, on a list item's number
(`number`) or at the left edge of a text's first letter (`start`). The caret then leaves the paragraph, and the page is
given two frames to draw. The click first rests the pointer on its target, as a hand would, and lands on the point of
the number nearest its centre that the page still shows once its hover chrome is drawn: the ribbon's block handle,
shown on hover, covers the left of a hanging list number, and a click there opens the block's menu instead (each run
records what the number's centre would have reached; it is not checked).

| Pair | Issue | Keys | Control |
| --- | --- | --- | --- |
| `note-enter` | [#1925](https://github.com/JSv4/Docxodus/issues/1925) | Enter after `the boom` in the footnote ` Terns circle the boom at dusk.`, whose text starts with the space after the note's number, as a word processor writes a note | the same Enter after `the quay` in the body paragraph that cites the note, whose text starts with a word (the same input) |
| `enter-before-deletion` | [#1926](https://github.com/JSv4/Docxodus/issues/1926) | caret at the end of `Flag raised`, just before a tracked deletion of ` at the pier` that ends the paragraph (shown inline); Enter, type `X` | End first, so the caret is after the deletion (the same input) |
| `bold-collapsed-caret` | [#1927](https://github.com/JSv4/Docxodus/issues/1927) | caret after `Hull` in `Hull painted green`; Ctrl+B, type `X` | select `painted` first, which `X` replaces (the same input) |
| `tab-before-atom` | [#1928](https://github.com/JSv4/Docxodus/issues/1928) | caret after `Halyard `, just before an IF atom (its code holds a merge field's result) that shows `ready`; Tab, type `X` | the paragraph holds `ready` as plain text |
| `list-number-click` | [#1928](https://github.com/JSv4/Docxodus/issues/1928) | caret at the end of the first item `Lower the sail`; a real click on the part of the second item's number the block handle leaves showing, type `X` | the click lands at the left edge of the second item's first letter (the same input) |
| `list-citation-delete` | [#1924](https://github.com/JSv4/Docxodus/issues/1924) | tracked changes hidden; caret after `pennant`, a list item's word that holds footnote citation 1 (`pen`, citation, `nant`); Ctrl+Backspace; caret at the end of the next paragraph, after its citation 2, type `X` | the first paragraph is not a list item |

The expectations: the note splits after the whole word (` Terns circle the boom` and ` at dusk.`); the typed `X` goes
before the deletion the new paragraph starts with, and after it once End has moved the caret past it; `X` goes where the
caret was after Ctrl+B, and replaces the selection in the control, bold; the tab goes before `X`, which goes before the
field; `X` goes at the start of the clicked item's text; and once focus has left after the word deletion, the page shows
both citations, numbered `1` and `2`.

Some expectations follow Docxodus's own rules, where a word processor may differ; none is a Word capture:

- Ctrl+B with a collapsed caret bolds the whole paragraph, as Docxodus's `format()` documents. The issue reports that
  Word bolds the word under the caret. So the reproducer declares no boldness, and does not check that Ctrl+B did
  anything; only where `X` goes.
- After End and Enter, Docxodus moves the deletion into the new paragraph. A word processor that inserts the paragraph
  mark at the caret leaves it in the first. The control declares what both keep: `X` after the deletion (`flow`) and
  each paragraph's text without it (`shownParagraphs`, `Flag raised` and `X`).
- The citation pair's saved document, `Hoist the  at dawn` with both citations kept, is Chromium's word boundary across
  the citation and Docxodus's rule that a word deletion keeps the citation; an editor that also deleted the note would
  fail both cases. `citations` reads the numbers shown, not where each one links.

`note-enter`'s control differs in where the caret is: a body paragraph, whose text starts with a word. The trigger is
the leading space, in any paragraph; a fix that moved every note offset by one would pass both cases. Of #1928's
reproduced items, only Tab before an atom and the click on a list number are cased: Tab before a tracked deletion,
Shift+Enter after text typed into an empty paragraph, and ArrowUp/ArrowDown between paragraphs are not.

The citation pair runs with tracked changes hidden (the host page's `revisions=hidden`), as the editor's default is: with
them shown, a list item is drawn again from the session after every commit, which puts the citation back, so the
defect does not show. Every other case keeps them shown.

Version 5 adds two saved-document facts and one page fact, checked only where a case declares them, and uses v4's
`notes`, `paragraphs`, `noteParagraphs` and `noteText`: `flow`, the body's `marked` strings run together, so the order
of typed text and a deletion reads the same whichever paragraph a split left the deletion in; and `shownParagraphs`,
one string per paragraph (`w:p`, in document order) of what `marked` reads outside deletions. The page fact,
`citations`, is the number each note citation in the body shows once focus has left, in order (the converter's
`a.footnote-ref` and `a.endnote-ref` marks, outside the notes). The fifty-two v1 to v4 inputs, gestures and checks are
unchanged.
[Measured outcomes and labelled screenshots](../results/reindented-definitions-and-editor-keys/README.md).

The v6 pairs (version 6, [#1958](https://github.com/JSv4/Docxodus/issues/1958)) replace or type text at the end of
`Signal the pilot`, where a footnote is cited. They use v5's `keys`, with one more step, `extend`: the selection goes on
from the caret to the end of the first occurrence of some text. In every control the paragraph cites the note after
`Signal`, two words earlier, and the keys are the same:

| Pair | Keys | Expected (`^` is the citation) |
| --- | --- | --- |
| `enter-over-text-after-citation` | End; extend over `Hoist the ` of the next paragraph; Enter | `Signal the pilot^` and `pennant at dawn.` |
| `type-over-text-after-citation` | the same selection; type `X` | `Signal the pilot^Xpennant at dawn.` |
| `type-after-deletion-after-citation` | delete ` at dusk.` after the citation; put the caret in the next paragraph and back at the end of the first; type `X` | `Signal the pilot^X` |

Tracked changes are off, as in the editor's default. The saved-document fact `cited`, checked only here, is each body
paragraph's own text with a `^` for each note citation, and `^( )` around other text formatted as superscript, which text
typed beside a citation must not become. A citation takes no room in the paragraph's text, so `text` and `paragraphs` read
the same wherever it goes. `marked` and `noteText` check that nothing else changed: no line break or tracked deletion left
behind, and the footnote's words kept. Enter over a selection inside one paragraph is the v7 pair.

An empty paragraph now has no text node in Docxodus's page, so the `caret` helper falls back to the paragraph's own start
for it. The sixty-four v1 to v5 inputs, keys and checks are unchanged.
[Measured outcomes and labelled screenshots](../results/moved-bookmarks-and-citation-replacements/README.md).

The v7 pair (version 7, [#2004](https://github.com/JSv4/Docxodus/issues/2004)), `enter-over-word`, selects `pennant` in
`Hoist the pennant at dawn.`, presses Enter and types `X`. The saved paragraphs must be `Hoist the ` and `X at dawn.`: Enter
deletes the word, then splits the paragraph there. The control presses Delete first, so Enter has no selection. Tracked
changes are off. The seventy v1 to v6 inputs, keys and checks are unchanged.
[Measured outcomes and labelled screenshots](../results/enter-over-selection/README.md).

The v8 pair (version 8, [#2037](https://github.com/JSv4/Docxodus/issues/2037)), `delete-first-equal-word`, selects the first
`red ` of `Hoist the red red pennant.`, which alone is bold, and presses Delete. The text saved is the same whichever of the
two words went, so `bold` carries the requirement: no bold text is left. In the control the bold word is `new `, which the
text does tell apart. Tracked changes are off. Not cased: tracked changes, Backspace, Ctrl+X and equal words beside a field,
which the tests in JSv4/Docxodus#2038 cover. The seventy-two v1 to v7 inputs, keys and checks are unchanged.
[Measured outcomes and labelled screenshots](../results/delete-equal-word/README.md).

The lookup case calls the public `revisionAt` on a detached copy of the actual rendered mark,
then accepts that entry through the public API. The saved OOXML must have accepted the real
insertion while preserving the unrelated empty markers. This deliberately tests the API's
no-anchor fallback rather than pretending the ordinary mounted paragraph has no anchor.

The copy cases use real Ctrl+C and Ctrl+V into independent textarea and editable rich-text
targets. The rich target lives in a neutral iframe document so source stylesheets cannot
make class-only clipboard HTML appear correctly formatted. They do not inject clipboard events or use a renderer text reader as the oracle.
The caret case types X after one ArrowRight, saves, and checks actual `w:t`/`w:tab` carriers.
A literal tab in text cannot satisfy the native-tab assertion. The external Open XML SDK
validator must report zero findings for all original inputs and saved outputs.

Every run binds exact clean renderer source, the production build receipt and runtime asset
hashes, the additional ribbon build command/bundle hash, browser version/executable hash,
input manifest, action scripts, saved DOCX and labeled screenshot hashes. All declarations
and input hashes are checked before and after the run. Unsupported browser/runtime actions
remain unmeasured; the summary is complete only when all seventy-four actions are observed and every
control passes. Individual failures remain visible. There is no weighted score.

Provision .NET 10, the WASM workload, Node and Chromium as described in the main README.
Build the external renderer and the independent validator, then run:

```sh
python3 -m bench build-docxodus --source /path/to/Docxodus --commit FULL_SHA
python3 -m bench redline build-validator --out runs/editor-validator
python3 -m bench.editor --source /path/to/Docxodus --commit FULL_SHA \
  --output runs/editor-ui/candidate --validator runs/editor-validator
```

Use a new output directory each time. Run outputs are ignored. The runner additionally builds
`npm run build:editor-bundle` from the same clean source; it does not load the product's test
harness or alter the renderer's implementation. Install that source's pinned Playwright
Chromium before running. The diagnostic uses Linux Ctrl+C/Ctrl+V chords. The runner serves the host page and
runtime on `127.0.0.1` at a port the operating system assigns (port 0), so it needs no fixed port.
