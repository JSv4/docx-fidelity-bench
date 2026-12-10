# Editor browser diagnostic v3

This unweighted diagnostic exercises the shipped `mountRibbon` and `DocxEditor` surface.
It is separate from the PDF and redline metrics. It does not claim Word layout parity or
satisfy the standalone PDF export's browser-sandbox eligibility contract.

Twenty-six original inputs form thirteen reproducer/control pairs: empty move/custom-XML review counts,
unanchored revision lookup, ArrowRight across a tab, actual plain/rich clipboard copy
with inline or class-based formatting, (v2, Docxodus #1886) four edits beside field atoms, and (v3, Docxodus
#1911, #1912, #1914 and #1916) a line break before a deletion or an atom, a list item's tracked deletion on the page,
and a rich paste into a paragraph that holds text.
`bench/editor_fixtures.py` authors the complete OOXML, Cedar and harbour text, field instructions, list numbering,
clipboard markup, identities, expected text and native carrier counts. No product fixtures, test
harness, private editor state, imported document, or generation helper is copied in.

A field whose code holds another field's result (an IF that tests a merge field, a link whose
address is a merge field) is one non-editable atom in the editor. The v2 pairs act beside one:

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
remain unmeasured; the summary is complete only when all twenty-six actions are observed and every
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
