`redline-v74` adds two comparison-track cases, a reproducer and a control, for a picture that the revised document numbers
one lower in both its ids after a figure before it was removed. `redline-renumbered-picture` keeps the picture's image and name, and the
redline deleted and inserted it again (control: the image changes too, and the redline must mark it). There is no Docxodus
issue, so the cases carry no `issue`. No check is new. Docxodus `main` a9e6fb95 fails the reproducer and passes the control;
862d9ee0, which has the unmerged fix (https://github.com/JSv4/Docxodus/pull/2047), passes both. All earlier inputs and case assertions are unchanged.
See [the measured outcomes and labelled screenshots](docs/results/renumbered-pictures/README.md).

`redline-v73` adds four comparison-track cases, two reproducers and two controls, for
[JSv4/Docxodus#2040](https://github.com/JSv4/Docxodus/issues/2040):
- `redline-empty-control-between-edits` replaces the words on both sides of an empty inline content control, which was written twice
  (control: only one side changes).
- `redline-equation-link-beside-edit` replaces a word beside a link that holds only an equation, and the redline lacked the link
  (control: the link holds a word too).

No check is new. Docxodus `main` d267e3cc fails both reproducers and passes the controls; 1efc835f, which has the unmerged fix
([JSv4/Docxodus#2041](https://github.com/JSv4/Docxodus/pull/2041)), passes all four. All earlier inputs and case assertions are
unchanged. See [the measured outcomes and labelled screenshots](docs/results/empty-control-equation-link/README.md).

`redline-v72` adds three comparison-track cases for [JSv4/Docxodus#2034](https://github.com/JSv4/Docxodus/issues/2034). Words
were added or removed just before an inline content control that starts with a space. The redline must keep the control and
its text, and give back both documents:
- `redline-control-edge-insertion` lost the control's text on reject.
- `redline-control-edge-deletion` left an empty control on accept and wrote the control's text twice on reject.

In the control case the space stands outside the content control. No check is new. Docxodus `main` fa616acd fails both
reproducers and passes the control; ee72df03, which has the unmerged fix
([JSv4/Docxodus#2039](https://github.com/JSv4/Docxodus/pull/2039)), passes all three. All earlier inputs and case assertions are
unchanged. See [the measured outcomes and labelled screenshots](docs/results/inline-control-edges/README.md).

`editor-ui-v8` adds two browser cases for [JSv4/Docxodus#2037](https://github.com/JSv4/Docxodus/issues/2037):
`delete-first-equal-word` deletes the first of two equal words beside each other, which alone is bold; no bold may be left
(control: the two words differ). `main` fa616acd fails the reproducer and passes the control; 79fb073b, which has the unmerged fix
([JSv4/Docxodus#2038](https://github.com/JSv4/Docxodus/pull/2038)), passes both. The seventy-two earlier editor cases are
unchanged. See [the measured outcomes and labelled screenshots](docs/results/delete-equal-word/README.md).

`redline-v71` adds three comparison-track cases for [JSv4/Docxodus#2033](https://github.com/JSv4/Docxodus/issues/2033). A
space between two words became a no-break space. The redline must track that space and leave the words around it alone:
- `redline-respelled-space` and `redline-respelled-space-beside-edit` (where a word further on changed too) had the matched
  text deleted and inserted whole.

The control changes only the word. No check is new. Docxodus `main` eb32fa82 fails both reproducers and passes the control;
ffccd244, which has the unmerged fix ([JSv4/Docxodus#2035](https://github.com/JSv4/Docxodus/pull/2035)), passes all three. All
earlier inputs and case assertions are unchanged. See
[the measured outcomes and labelled screenshots](docs/results/respelled-spaces/README.md).

`editor-ui-v7` adds two browser cases for [JSv4/Docxodus#2004](https://github.com/JSv4/Docxodus/issues/2004):
`enter-over-word` selects a word within a paragraph and presses Enter, which must delete the word and split the paragraph
there (control: Delete first, then Enter). `main` eb32fa82 fails the reproducer and passes the control; 87fdf024, which has the
unmerged fix ([JSv4/Docxodus#2036](https://github.com/JSv4/Docxodus/pull/2036)), passes both. The seventy earlier editor
cases are unchanged. See [the measured outcomes and labelled screenshots](docs/results/enter-over-selection/README.md).

`redline-v70` adds four comparison-track cases, resolved in the session, for
[JSv4/Docxodus#2025](https://github.com/JSv4/Docxodus/issues/2025). A table was moved with tracking on and the moved copy
was then deleted. Rejecting everything must leave the table at its old place only:
- `redline-reject-deleted-table-copy` (moved down) and `redline-reject-deleted-table-copy-above` (moved up, with an empty
  row) left an empty table where the copy was.

The controls are a copy that was not deleted, and text moved into the empty rows of a table that was there, which must stay.
No check is new. Docxodus `main` 78a13854 fails both reproducers and passes both controls; f6da76a2, which has the unmerged
fix ([JSv4/Docxodus#2027](https://github.com/JSv4/Docxodus/pull/2027)), passes all four. All earlier inputs and case
assertions are unchanged. See [the measured outcomes and labelled screenshots](docs/results/deleted-table-copies/README.md).

`redline-v69` adds six comparison-track cases, resolved by `RevisionProcessor`, for a defect fixed in
[JSv4/Docxodus#2024](https://github.com/JSv4/Docxodus/pull/2024). Something was inserted or moved with tracking on, and
its paragraph mark or table row then had its formatting changed too. Rejecting everything must give the original back:
- `redline-reject-inserted-paragraph-reformatted` and `redline-reject-moved-paragraph-reformatted` left an empty paragraph.
- `redline-reject-inserted-row-reformatted` left an empty table row.

Each control has the same formatting without a tracked change. No check is new. Docxodus `main` 88c348cf fails the three
reproducers and passes the three controls; b4332f53, which has the unmerged fix, passes all six. All earlier inputs and
case assertions are unchanged. See [the measured outcomes and labelled
screenshots](docs/results/reformatted-insertions/README.md).

`redline-v68` adds six comparison-track cases, resolved in the session, for two defects fixed in
[JSv4/Docxodus#2022](https://github.com/JSv4/Docxodus/pull/2022). A paragraph mark is deleted with tracking on, and a
paragraph beside it was restyled:
- **One deletion listed as two changes:** `redline-deleted-ending-restyled-accept` and `redline-deleted-ending-restyled-reject`
  require two listed changes, the deletion and the restyling (controls: nothing restyled, one change).
- **A restyling lost with the mark:** `redline-deleted-mark-restyled-paragraph` accepts the deletion alone and rejects the
  rest, which must give the first paragraph its old style back (control: the second paragraph is the restyled one).

The last pair needs version 2 of the `revisionResolve` declaration, which accepts each listed deletion by its id before the
bulk step (metric contract 42). Docxodus `main` 88c348cf fails the three reproducers and passes the three controls; 3be87a0f,
the head of the unmerged fix, passes all six. All earlier inputs and case assertions are unchanged. See [the measured
outcomes and labelled screenshots](docs/results/restyled-deleted-endings/README.md).

`redline-v67` adds six comparison cases for one Docxodus defect, and `editor-ui-v6` six browser cases for another. Each
reproducer has a control that differs only in the defect's trigger:
- **A bookmark on other text than before** ([#1957](https://github.com/JSv4/Docxodus/issues/1957)):
  `redline-bookmark-moved-to-edited-clause`, `redline-bookmark-grown-into-next-clause` and
  `redline-consolidate-bookmark-moved` (one of two reviewers moves it) require Accept All to give the revised range and
  Reject All the original one (controls: the same text edits, the bookmark where it was).
- **Text replaced right after a note citation** ([#1958](https://github.com/JSv4/Docxodus/issues/1958)):
  `enter-over-text-after-citation` and `type-over-text-after-citation` select from a citation that ends a paragraph into
  the next one, and `type-after-deletion-after-citation` types where the words after a citation were deleted; each requires
  the citation to stay before the new text (controls: the note is cited two words earlier).

Docxodus `main` 2600ce65 fails the six reproducers and passes the six controls; 5bec9f0b, the head of the unmerged fixes,
passes all twelve. All earlier inputs and case assertions are unchanged. See [the measured outcomes and labelled
screenshots](docs/results/moved-bookmarks-and-citation-replacements/README.md).

`redline-v66` adds sixteen comparison cases, eight reproducers and eight controls, for six Docxodus comparison
defects, and three checks of what neither round trip sees (metric contract 41): `field-nesting` and `bookmark-names`
read the redline as stored, every insertion and deletion still in it, and `list-starts` reads each endpoint's list
paragraphs through the numbering part.
- **Definitions written another way** ([#1941](https://github.com/JSv4/Docxodus/issues/1941)):
  `redline-rewritten-definitions` edits one word and writes its numbering and styles parts with attributes in reverse
  order and the namespace declared on each definition; `revision-count` v2 allows only the edit's two records (control:
  both documents written that way). The issue's shared pending change kept with `PreserveInputRevisions` is not cased,
  as for #1938.
- **A reviewer's list restart in Consolidate** ([#1949](https://github.com/JSv4/Docxodus/issues/1949)):
  `redline-consolidate-list-restart` and `-second-alike` (the second of two lists on definitions alike) require Accept
  All to number the restarted list from 5 on its own definition and Reject All from 1 (controls: an item reworded, no
  restart, over one list and over the two).
- **A table of contents whose opening paragraph is replaced** ([#1952](https://github.com/JSv4/Docxodus/issues/1952)):
  `redline-contents-opener-first-entry` (Word's shape) and `-opener-own-paragraph` require whole fields in the stored
  redline (controls: the first entry edited in place; both the opening and the ending paragraph replaced, each
  version's field whole).
- **The paragraph that ends it replaced** ([#1956](https://github.com/JSv4/Docxodus/issues/1956)):
  `redline-contents-closer-last-entry` rewords alone the last entry, which ends Word's contents, and requires one end
  for the one begin (control: the last entry edited in place).
- **A bookmarked heading reworded whole** ([#1951](https://github.com/JSv4/Docxodus/issues/1951)):
  `redline-bookmarked-heading-reworded` requires one bookmark of that name in the stored redline, with the round trips'
  exact positions (control: one word replaced).
- **A rebuilt table of contents with new `_Toc` names** ([#1953](https://github.com/JSv4/Docxodus/issues/1953)):
  `redline-contents-rebuilt-bookmark-names` requires Reject All to restore the original bookmarks and the stored redline
  to have every bookmark its PAGEREFs name (control: the same names, a heading edited in place).

Docxodus `main` `99ed626e` fails all eight reproducers and passes all eight controls. `94150efa`, the head of the
unmerged fix stack for #1941 to #1953, passes seven reproducers and all eight controls; it fails
`redline-contents-closer-last-entry` (#1956, which that stack does not address) as `main` does. All earlier redline
packages remain byte-identical. See [the measured outcomes and labelled
screenshots](docs/results/stored-fields-bookmarks-and-list-restarts/README.md).

`editor-ui-v5` adds twelve browser cases for five Docxodus editor defects, and `redline-v65` three comparison cases for
one comparison defect; each reproducer has a control that differs only in the defect's trigger:
- **Enter in a footnote** ([#1925](https://github.com/JSv4/Docxodus/issues/1925)): `note-enter` presses Enter after a
  word of a note whose text starts with the space after its number, and requires the split after the whole word (control:
  the same Enter in the body paragraph that cites it).
- **Enter just before a tracked deletion** ([#1926](https://github.com/JSv4/Docxodus/issues/1926)):
  `enter-before-deletion` types after Enter at the end of a paragraph's live text, before a deletion that ends it, and
  requires the text before the deletion (control: End first, so the text goes after it).
- **Ctrl+B with a collapsed caret** ([#1927](https://github.com/JSv4/Docxodus/issues/1927)): `bold-collapsed-caret` types
  after Ctrl+B mid-paragraph and requires the text where the caret was (control: Ctrl+B over a selection).
- **Tab before a field atom, and a click on a list number** ([#1928](https://github.com/JSv4/Docxodus/issues/1928)):
  `tab-before-atom` requires the tab before the typed text (control: the field's word as plain text);
  `list-number-click` requires text typed after a real click on a list item's number at the start of its text (control:
  a click at the text's left edge). The click lands on the part of the number the ribbon's block handle leaves showing;
  a click on the number's centre reaches the handle on every build measured. #1928's other items (Tab before a
  deletion, Shift+Enter after typing into an empty paragraph, ArrowUp/ArrowDown) are not cased.
- **A word deletion that takes a note citation in a list item** ([#1924](https://github.com/JSv4/Docxodus/issues/1924)):
  `list-citation-delete` presses Ctrl+Backspace over a list item's word that holds citation 1, types after the next
  paragraph's citation 2, and requires the page to show both numbers (control: a plain paragraph).
- **Re-indented numbering and styles parts** ([#1939](https://github.com/JSv4/Docxodus/issues/1939)):
  `redline-reindented-definitions` compares a revision that edits one word and lays both parts out with indentation;
  the new `revision-count` v2 (metric contract 40) also counts the styles and numbering parts' revision records, and allows
  only the edit's two (controls: compact parts; the same layout with a real defaults change, which must still be tracked).

The editor gains a declared `keys` action, the saved-document facts `flow` and `shownParagraphs` (beside v4's note
facts), and a page fact, `citations`. Docxodus `main` `be7ca737` fails all seven reproducers, each only on its own
defect's checks, and passes every control; `main` `5eda2130`, with the fixes (JSv4/Docxodus#1943 to #1948) merged, passes
all fifteen cases, as `718b19f9` (#1943) does the three comparison cases. The twenty-six earlier editor cases pass on both builds
with unchanged observations. #1938 (`PreserveInputRevisions`) is not cased: see `docs/REDLINE.md`. See [the measured
outcomes and labelled screenshots](docs/results/reindented-definitions-and-editor-keys/README.md).

`redline-v64` adds two comparison cases, and `editor-ui-v4` twenty-six browser cases, for five Docxodus issues and one
review. Each
reproducer has a control that differs from it only in the defect's trigger:
- **Byte-identical inputs that carry pending changes** ([#1894](https://github.com/JSv4/Docxodus/issues/1894), fix
  JSv4/Docxodus#1908): `redline-identity-pending` compares a package with itself; another author's insertion and
  deletion in the body and insertion in the header must be resolved as accepted, leaving no revision. The control's
  right input changes one unrelated word.
- **A picture removed with Backspace** ([#1906](https://github.com/JSv4/Docxodus/issues/1906), fix
  JSv4/Docxodus#1910) and **text typed just after a picture** ([#1907](https://github.com/JSv4/Docxodus/issues/1907),
  fix JSv4/Docxodus#1913): `picture-backspace` and `picture-typing` act just after an inline picture; the controls one
  character later, or just before it.
- **Editor field follow-ups** ([#1898](https://github.com/JSv4/Docxodus/issues/1898), fix JSv4/Docxodus#1913):
  Shift+Enter before a field that shows nothing and ends the paragraph (`break-before-field`), a space typed after a
  field (`space-after-field`), text typed after a page field with an empty result (`empty-field-typing`, page view),
  and a copy that starts in the host page (`host-copy`).
- **A merge-built link's display text** ([#1899](https://github.com/JSv4/Docxodus/issues/1899), fix
  JSv4/Docxodus#1915): `link-display-text` types inside the display text of `{ HYPERLINK "{ MERGEFIELD Chart }" }`;
  the control's address is literal. `editor-ui-v4` adds a `sequence` fact that places pictures and fields within the
  saved text.
- **Follow-ups to the merge-built link** ([#1899](https://github.com/JSv4/Docxodus/issues/1899), fix
  JSv4/Docxodus#1923, after #1915 merged): `script-link-display-text` deletes all of the display text of a link whose
  merged address, `javascript:void(0)`, renders with no target; the control's merged address is a web address.
  `backspace-beside-citation` presses Backspace at the start of a link's display text right after a link that shows only
  a note citation; the control has a space between the two links.
- **Delete just before a note citation** (found in review of JSv4/Docxodus#1923, fixed there):
  `delete-before-citation-tab` presses Delete just before a citation followed by a tab, and `delete-before-citation-join`
  just before a citation that ends its paragraph. The citation must take the key, so the tab and the paragraph break
  stay; each control has no citation, and Delete takes the tab or joins the paragraphs. `editor-ui-v4` adds `notes`
  and `paragraphs` facts for these and the citation pair above.
- **A key past a note citation, and Delete at a split note's page end** (found in review of JSv4/Docxodus#1923, fixed
  there): `backspace-over-deletion-to-citation`, with tracked changes shown, presses Backspace just after a deleted word
  that follows a citation. The step over the deletion must stop at the citation, so `Berth 4` stays; the control has no
  citation, and Backspace takes the `4`. `delete-end-of-split-note-part` presses Delete, in page view, at the end of the
  part of a long footnote paragraph that the page it starts on shows. That is not the paragraph's end, so the note keeps
  both of its paragraphs and its text; the control's note fits on its page, and Delete joins its two paragraphs. The
  diagnostic checks, before the key, that the reproducer's paragraph continues on a later page and the control's does
  not. `editor-ui-v4` adds `noteParagraphs` and `noteText` facts for it. These expectations follow Docxodus's rule that
  a key does not act past a citation or a page's split of a note; Word deletes the citation, or the next character.

Baseline Docxodus `85c0209c` fails the first eight reproducers and passes their controls. The #1894 cases were measured
on `c50c6938`, the head of #1908 (since merged), and the first seven editor pairs on `206c73bf`, `main` with #1910,
#1913, #1922 and #1915 merged, where every one of them passes. The two follow-up pairs pin defects #1915 left on that
`main`, and the four review pairs pin defects found in review of #1923, also on that `main`. `main` fails all six
reproducers and passes their controls; on `acac4e9a`, the head of #1923, all twelve pass, and they pass on `313fc058`,
the commit #1923 merged as, too. The baseline predates the
editable merge-built link and fails the first two follow-up controls too, so the follow-up pairs are not compared
against it; it fails the four review reproducers and passes their controls, as `main` does. Re-measure if a head
moves. See
[the measured outcomes and labelled screenshots](docs/results/identity-pictures-and-links/README.md).

`redline-v63` adds fourteen reproducers and twelve controls for [Docxodus #1809](https://github.com/JSv4/Docxodus/issues/1809),
[#1810](https://github.com/JSv4/Docxodus/issues/1810) and [#1812](https://github.com/JSv4/Docxodus/issues/1812). Six
merge, move or split the paragraph that holds a section break whose header the last section inherits, as the revision
turns two sections into one; each control makes the same merge, move or split on a paragraph without the break. Seven
change only a table's content controls (a row wrapped in a new control, a control renamed beside an edit, a row moved
into the next control, a cell given a row-level control) or keep them beside an edit. Thirteen are consolidations: two
reviewers editing a table with a controlled row, and a reviewer's comment or bookmark beside another reviewer's edit or
table formatting, or a control holding only a bookmark between two rows another two reviewers edit. Docxodus main
c70ea5e9 fails every reproducer and passes every control: it lost the header or the first section, kept revised controls
on reject or replaced a table whole, kept the base's table, and dropped the comments and bookmarks. A scoring-only merge
of the fixes ([#1820](https://github.com/JSv4/Docxodus/pull/1820), [#1826](https://github.com/JSv4/Docxodus/pull/1826)
and [#1827](https://github.com/JSv4/Docxodus/pull/1827)) passes all twenty-six. No new assertion or
metric contract is added. The comparison's preserved-input-revisions shape of #1809 is not benched, since the adapter
never preserves input revisions. All earlier DOCX files remain byte-identical, and the PDF suite stays `core-v185`. See
[the redline notes](docs/REDLINE.md#break-paragraphs-merged-moved-or-split-content-control-changes-reviewers-markers-docxodus-1809-1810-1812).

`core-v185` adds three original cases for [Docxodus #1735](https://github.com/JSv4/Docxodus/issues/1735) and [#1736](https://github.com/JSv4/Docxodus/issues/1736), paragraphs longer than a page that could not be broken across pages. `inline-text-box-paragraph` puts a 150 by 60pt legacy text box in the line flow of 78 Bryony lines; its control `inline-text-box-paragraph-control` drops the box. `late-wrapped-paragraph-square-offset-after-30` places the Chive square tile by a column offset that puts its right edge on the column's; its control is the existing right-aligned `late-wrapped-paragraph-square-right-after-30`, and it reuses that case's assertions. Word 2024 breaks both paragraphs like their controls, keeps the box whole on page 2's last line and prints the offset tile at the top of page 2's part of the paragraph. Docxodus 16.0.0 refuses both inputs with clipped body content. Regions hold Word 2024's word boxes; the box's fill is Word-adjudicated. All earlier DOCX files remain byte-identical. The redline suite is unchanged. LibreOffice references and full-suite scoring are pending. See [the evidence and limits](docs/results/long-paragraph-inline-boxes/README.md).

`redline-v62` adds four comparison cases for [Docxodus #1739](https://github.com/JSv4/Docxodus/issues/1739):
clauses rewritten in other words that keep only their `(a)`-style label and a few articles and
prepositions, alone and two side by side. A redline that diffs each old clause against its new one
strings short insertions and deletions around those shared words; the new `revision-blocks`
reproducers require each side's text to form one block. The controls keep a clause of twenty
words, three of them kept in place, and an edited clause after two rewritten ones, as edited
paragraphs. See [the redline notes](docs/REDLINE.md#rewritten-clauses-docxodus-1739).

`core-v184` adds two original reproducers and two controls for [Docxodus #1733](https://github.com/JSv4/Docxodus/issues/1733) and [#1734](https://github.com/JSv4/Docxodus/issues/1734): content placed wholly past the paper edge. `offpaper-table-cell-beyond` is a fixed 720pt Pawpaw grid on Letter paper whose last cell starts at 642pt, past the 612pt edge, beside a cell that crosses it; its control spans the crossing cell over the last column instead, so no cell lies wholly past the edge. `offpaper-linked-story-below` anchors two linked Wolfberry frames 792pt below their paragraph, wholly below the paper; its control places them 144pt below it. Word 2024 prints every case on one page, the crossing cell's word at its authored place, and leaves out only what lies past the edge. As for the resizing off-paper cases, those words are left out of the inventories and forbidden in a final-profile PDF companion. All earlier DOCX files remain byte-identical. New reference registration and full-suite scoring remain pending.

`core-v183` adds a display equation whose math text holds a plain-style run of two spaces, and a
control with an operator in that run, for [Docxodus #1705](https://github.com/JSv4/Docxodus/issues/1705).
Docxodus used to turn such an equation into a `[MATH]` placeholder, so its operands never reached the
PDF; the reference layout draws the spaces at the font's space width. Both cases keep every token on
one page and require the DejaVu Serif math face. All earlier DOCX files remain byte-identical.
References are pending. See [the evidence and limits](docs/results/spaced-math/README.md).

`redline-v61` adds a moved-and-edited paragraph for Docxodus #1716, compared and consolidated, each
beside a control that moves the same paragraph unedited. A new `move-pairs` v1 assertion (metric
contract 39) requires each move range to hold the same moved text in its source and destination:
Word 2024 rejects a move by carrying the destination's text back, so a redline with the old text in
`w:moveFrom` and the new text in `w:moveTo` rejects to the new wording while both round trips pass.
See [the redline notes](docs/REDLINE.md#a-moved-and-edited-paragraph-docxodus-1716).

`core-v182` adds an original Medlar table and a control for [Docxodus #1737](https://github.com/JSv4/Docxodus/issues/1737):
40 bordered rows taller than a Letter page, each holding a tracked custom XML insertion range
(`w:customXmlInsRangeStart`/`w:customXmlInsRangeEnd`) between its first and second cells, beside the
same table without the ranges. Word 2024 prints both alike in final view and in All Markup, on
three pages (rows 1–19, 20–38, 39–40) with no mark for the ranges; Word-adjudicated whole-page
`marker-region` assertions pin those pages in the final print. Each case's PDF companion prints the
All Markup balloon profile and must hold every Medlar label exactly once on the paper, so a renderer
that cannot split the table there fails it. All earlier DOCX files remain byte-identical.
LibreOffice references are pending. See [the evidence and limits](docs/results/table-range-boundaries/README.md).

`redline-v60` adds a footnote pair for Docxodus #1701: two cited paragraphs are replaced whole, so
the redline holds two deleted and two inserted citations, and each must name a note of its own;
the control edits one word in each paragraph and keeps both citations. A new `note-citations`
assertion (metric contract 38) requires every footnote and endnote reference of the raw redline
to name one content note that no other reference names: Word 2024 refuses a document in which
two references share a note, and neither round trip sees it. See
[the redline notes](docs/REDLINE.md#notes-whose-citations-the-comparison-does-not-keep-docxodus-1701).

`core-v181` adds two inputs for [Docxodus #1710](https://github.com/JSv4/Docxodus/issues/1710): the plain fraction, inline and display, in a document whose `settings.xml` holds the math settings block Word 2024 writes into every document it saves (`m:brkBin`, `m:brkBinSub`, `m:smallFrac`, `m:dispDef`, `m:lMargin`, `m:rMargin`, `m:defJc`, `m:wrapIndent`, `m:intLim`, `m:naryLim`), each at the value it has when absent. Word draws them exactly as `plain-math-fraction-inline` and `plain-math-fraction-display`, which differ only by that block and are their controls. Docxodus 15.1.0 draws the controls and replaces both new equations with a `[MATH]` placeholder, so the existing `math-expression` HTML assertion and the PDF token inventory fail; no new assertion is needed. All earlier DOCX files remain byte-identical. The redline suite is unchanged. New reference registration and full-suite scoring remain pending.

`editor-ui-v3` adds eight browser cases for four Docxodus editor defects, each reproducer with a control that differs
only in the defect's trigger:
- **Shift+Enter just before content that holds no caret** ([#1912](https://github.com/JSv4/Docxodus/issues/1912),
  [#1914](https://github.com/JSv4/Docxodus/issues/1914)): `break-before-deletion` and `break-before-atom` press
  Shift+Enter and type one character at the end of a paragraph's live text, just before a tracked deletion that ends the
  paragraph or a field atom that shows a word, and require one `w:br`, then the character, then the deletion or field
  (controls: no deletion; a plain merge field).
- **A list item's tracked deletion on the page** ([#1916](https://github.com/JSv4/Docxodus/issues/1916)):
  `list-deletion-shown` turns tracking on with the ribbon's own box, presses Backspace twice at the end of a list item
  numbered `2.` (the list continues past a plain paragraph) and clicks the plain paragraph; the item must then show the
  deleted letters as a deletion under the same number (control: a plain paragraph).
- **Rich paste into a paragraph that holds text** ([#1911](https://github.com/JSv4/Docxodus/issues/1911)):
  `paste-formatting` pastes a bold word and an `https` link with a real Ctrl+V and requires a bold run and a
  `w:hyperlink` to the pasted address, with the rest of the paragraph unchanged (control: an empty paragraph).

Saved documents gain `marked` (each paragraph's text with insertions and deletions marked in place), `bold` and `links`
facts, checked only where a case declares them. Docxodus `main` `8d41e492` fails the four reproducers, each only on its
own defect's checks, and passes the four controls; Docxodus `main` `a912982b`, with the fixes merged (PRs #1929, #1930 and #1931), passes all eight. All
eighteen earlier editor cases pass on both, their inputs are byte-identical, and the PDF and redline suites are
unchanged. See [the measured outcomes and labelled screenshots](docs/results/editor-breaks-lists-paste/README.md).

`redline-v59` adds twelve comparison and editing cases, and `editor-ui-v2` eight browser cases, for two Docxodus
defects. Each reproducer has a control; every control differs from its reproducer only in the defect's trigger,
except as noted for `-pair-removed-edit`:
- **An edited entry beside renumbered labels** ([#1892](https://github.com/JSv4/Docxodus/issues/1892), fix
  JSv4/Docxodus#1900): an orchard
  schedule whose entries are a short label paragraph (`K1`, or `1.`) and a sentence, compared with
  `minimumAnchorWordCount` 2. `redline-labelled-entry-removed-edit`, `-added-edit` and `-pair-removed-edit` remove or
  add entries and edit a later entry's sentence; `-edit-control` makes only the edit. `-pair-removed-edit` also uses
  `1.` labels where its control uses `K1`; a `1.`-label edit-only comparison was checked to pass on the baseline (see
  `docs/REDLINE.md`). `renumbered-labels` requires each later label renumbered in place, the edited sentence a word
  edit in its own paragraph and no move markup.
- **Session edits at a field's edges and over its whole text** ([#1886](https://github.com/JSv4/Docxodus/issues/1886),
  fix JSv4/Docxodus#1901):
  `redline-field-edge-insert-before-shared` and `-after-shared` insert text where a REF field begins or ends while
  its begin or end character shares a run with the neighbouring text (controls: the characters in runs of their own);
  `redline-field-whole-delete` and `-whole-delete-tracked` delete all of the field's text, which must take the whole
  field (controls: delete its last word). Zero-length insertions need the new `spanEdit` v3; metric contract 37.
- **Editing beside field atoms in the browser editor** (#1886, fix JSv4/Docxodus#1902, #1903 and #1904): typing on both sides of a merge-built link before
  leaving the paragraph, Delete after ArrowRight over the first of three adjacent atoms, Tab right after typing in a
  paragraph that shows only a field, and the HTML a copy writes to the clipboard. `editor-ui-v2` adds a reader's
  `shown` text, field count and field code to the saved-document facts, and reads the clipboard's own `text/html`.

Baseline Docxodus `a0e37584` fails all eleven reproducers and passes all nine controls. The #1892 cases were measured
on `75beac45`, the head of #1900, and pass; the #1886 cases on `6b85c6da`, the head of the stacked #1901→#1904, which
holds an earlier #1900 head and predates `75beac45`, and pass. The fixes were unmerged when measured; re-measure if a
head moves. See [the measured outcomes and labelled screenshots](docs/results/labelled-entries-and-field-atoms/README.md).

`core-v180` adds twenty-one cases for four more link and field defects in Docxodus's HTML converter, each reproducer
with a control that differs only in the defect's trigger:
- **Field links in notes and a header** ([#1876](https://github.com/JSv4/Docxodus/issues/1876), fix JSv4/Docxodus#1882):
  `field-link-note-header` and `field-link-endnote` write them as complex HYPERLINK fields to a body bookmark; the
  controls as `w:hyperlink`.
- **Fields nested in another field's code** ([#1875](https://github.com/JSv4/Docxodus/issues/1875), fix JSv4/Docxodus#1883):
  `nested-field-code-if` and `nested-field-code-hyperlink` must show only the outer result, as measured in Word
  reference PDFs. LibreOffice prints the nested results, so these two are measured against their controls'
  captures on the equivalent-control track (`nested-field-result-in-code-v1`, see `docs/REFERENCE_CONTROLS.md`).
- **Field contents entries' page numbers** ([#1877](https://github.com/JSv4/Docxodus/issues/1877), fix JSv4/Docxodus#1884):
  `field-link-toc-page-number-complex` and `-simple` pin each page number (2, 3 and 4, one heading per page) to
  LibreOffice's position within 1.5pt; the control's entries are `w:hyperlink`.
- **A contents entry's own formatting, a note reference inside a link, and a complex field inside a simple one**
  ([#1878](https://github.com/JSv4/Docxodus/issues/1878), fix JSv4/Docxodus#1885): `toc-entry-own-format` (and its
  `-field` form) requires an entry's direct dark red and another's direct double underline in the delivered HTML and
  the red in the PDF; `link-note-reference-inside` (and its `-field` form) requires the words on both sides of a
  footnote reference inside a link to stay in that link, read with a new version 1 `marker-dom-attribute` check; and
  `field-link-inside-simple-field` requires a complex HYPERLINK field inside a simple QUOTE field to be a link.

There is no case for [JSv4/Docxodus#1880](https://github.com/JSv4/Docxodus/issues/1880) (a `javascript:`, `vbscript:`
or `data:` link target written into `href`): the delivered HTML the benchmark reads passes through the export's
allow-list of link schemes, which already removes such targets, so no case here can tell the converter's defect from
its fix. All twenty-one LibreOffice references are eligible on the equivalent-control track and calibrate at 100; the two
direct captures of the nested-field reproducers are ineligible, as designed. In unscored public-API captures, every
reproducer fails on Docxodus 547fc77b for its defect and passes on 62e18dd0 (the fix stack's head), and every control
passes on both.
All earlier DOCX files remain byte-identical; the 1,216 earlier manifest records change only in the shared generator
hash, and the redline suite is unchanged.

`core-v179` adds delivered-HTML colour and decoration checks to the five `field-link-*` cases of `core-v177`
([JSv4/Docxodus#1870](https://github.com/JSv4/Docxodus/issues/1870)). An independent review found that their PDF
colour check, which counts only the Hyperlink style's `0563C1`, passes contents entries drawn in a browser's default
link blue and underlined, entries drawn black but underlined, and a plain `WisteriaArbor` drawn as a link. Version 1
`marker-computed-style` now also declares `color` and `text-decoration-line`. The colour is the one the text is drawn
in (the fill of SVG text), compared as sRGB. For the decoration the observer reports the lines painted on the
marker's text, an ancestor's included, because a link's underline is drawn through a child whose own computed value
is `none`; no HTML ancestor decorates text inside an `<svg>`. Each label must have the colour and lines its document gives it: black with none
for the contents entries and `WisteriaArbor`, `rgb(5, 99, 193)` with an underline for `WisteriaPergola` and
`WisteriaLantern`. In unscored public-API captures, Docxodus 9fdec63c fails the entries' new checks; Docxodus
547fc77b, the merge of the fix ([JSv4/Docxodus#1879](https://github.com/JSv4/Docxodus/pull/1879)), passes every
check of all five, and both controls pass on both builds. No DOCX input, token or PDF assertion changes. The other
1,211 manifest records change only in the shared generator hash, and the redline suite is unchanged. See [the
evidence](docs/results/field-links/README.md).

`core-v178` adds three reproducers and three controls for [Docxodus
#1862](https://github.com/JSv4/Docxodus/issues/1862): text that the HTML converter moved to a new parent printed its
invisible direction marks as the words `#x200e` and `#x200f`. `direction-mark-page-split-ltr` holds a line break in a
paragraph that a page break splits, `direction-mark-page-split-rtl` a right-to-left paragraph of right-to-left runs
that a page break splits, and `direction-mark-field-link-line-break` a link holding a line break inside a HYPERLINK
field's result; the controls drop the page break (the right-to-left one puts a line break in its place) or the field.
The visible-word inventory leaves the marks out but counts the printed words, a whole-page `marker-region` check
pins each label to its page, and a `marker-reference-position` check pins the word after each line break in a
left-to-right paragraph. In unscored public-API captures Docxodus 9af576ec fails the three reproducers and the fix
([JSv4/Docxodus#1866](https://github.com/JSv4/Docxodus/pull/1866), merged with head d368acdc) passes the mandatory
checks of all six;
all six LibreOffice references are eligible. The field-link case's raster stays below close until Docxodus #1869 (an
underline on HYPERLINK field links) is fixed. All earlier DOCX files remain byte-identical, and the redline suite is
unchanged. These cases were first numbered `core-v176`; they became `core-v178` when `core-v177` merged first. Word
reference registration and full-suite scoring remain pending. See [the
evidence](docs/results/split-direction-marks/README.md).

`core-v177` adds three reproducers and two controls for [JSv4/Docxodus#1870](https://github.com/JSv4/Docxodus/issues/1870),
links written as fields. `field-link-simple-hyperlink` holds two simple HYPERLINK fields (`w:fldSimple`); its
control holds the same runs in `w:hyperlink` elements to the same addresses. `field-link-toc-complex-entries` and
`field-link-toc-simple-entries` hold a three-entry table of contents whose entries are HYPERLINK fields nested in the
TOC field's result, complex or simple. Each entry has its text and leader tab in the Hyperlink character style, then a
PAGEREF field; the same link form also appears once outside the table of contents. Their control,
`field-link-toc-element-entries-control`, writes every link as `w:hyperlink w:anchor`. Each reproducer differs from its
control only in the form of its links. A `marker-attribute` check requires each label's delivered HTML link target. A
`color-reference-geometry` check requires the Hyperlink style's blue to cover only what it covers in the reference:
the outside link, never the contents entries. In unscored public-API captures, Docxodus 9fdec63c renders the simple
fields as plain text with no link, and draws the field-form entries blue and underlined with no link. The fix
(38d060f9) passes the mandatory PDF and HTML checks of all five. All five LibreOffice references are eligible and calibrate at 100.
All earlier DOCX files remain byte-identical, and the redline suite is unchanged. No suite is numbered
`core-v176`: the pull request that claimed it, #264, became `core-v178`. Word reference registration and
full-suite scoring remain pending. See [the evidence](docs/results/field-links/README.md).

`projection-v6` changes the default display text expected from a filled date control for Docxodus #1851: the
control's own format and language, as a desktop word processor (build 16.0.20326) shows a picked date. It adds
`calendar-display-german`, and gives `calendar-utc-midnight-control` explicit display text so it checks the stored
day alone. [Results](docs/results/date-display-format/README.md).

`redline-v58` adds numbered-entry insertion, removal and append cases for Docxodus #1817, and four cached
reference-result cases for #1844. Metric contract 36 checks the ordered label changes inside retained paragraphs.
`projection-v5` adds saved calendar values for #1842 and five nested-list cases for #1845. A desktop word
processor (build 16.0.20326) is the reference for every expectation. The fifteen original fixtures, measured
outcomes, reference observations and LibreOffice Writer views are documented in
[the comparison results](docs/results/numbered-entries-and-session-values/README.md).

`redline-v57` adds seven reproducers and six controls for [Docxodus #1804](https://github.com/JSv4/Docxodus/issues/1804)
and [#1805](https://github.com/JSv4/Docxodus/issues/1805). Nine share a two-column table of depot notes: each
reproducer puts a row in a table-level content control, as a repeating section does, or a cell in a row-level one, and
adds a word beside it, removes the control with its rows, adds a word in the row of a controlled cell, or bolds a
controlled row's or cell's text; each control is the same case with no content control. Four hold two paragraphs whose first
ends a section that names a header or footer the last section inherits; the revision removes that break. Docxodus
f5cefdd1 wrote a controlled row twice, dropped a removed control on reject, redlined a whole table for one word,
left the bold untracked, and lost the inherited story on accept. Metric contract 35 adds `table-state` v3, which reads
rows through table-level content controls and names each row's controls. LibreOffice 25.8.7.3 keeps the deleted
paragraph's section break when it accepts the section cases, so those declare its accepted comparison ineligible.
All earlier DOCX files remain byte-identical, and the PDF suite stays `core-v175`. See
[the redline notes](docs/REDLINE.md#content-control-rows-and-a-removed-section-break-docxodus-1804-1805).

`redline-v56` adds five reproducers and four controls for [Docxodus #1797](https://github.com/JSv4/Docxodus/issues/1797)
and [#1803](https://github.com/JSv4/Docxodus/issues/1803). Five share a two-by-two table: `redline-cell-bold` bolds
one cell's text, `redline-cell-mark-size` grows the mark of an empty paragraph in that cell to 36pt, and
`redline-cell-bold-beside-edit` changes a word of the first cell and bolds two others; the controls make the bold or
mark change in a cell whose text also changes. `redline-untyped-header-changed` and `redline-untyped-footer-changed`
add a word to a header or footer the section references without `w:type`, which the schema requires; the two typed
controls type the reference. Docxodus fbabfaf4 left the cell changes untracked and gave each untyped section a
second, typed default reference. LibreOffice 25.8.7.3 shows no revision for the cell mark change and does not import
an untyped reference, so those three cases declare their LibreOffice comparisons ineligible. All earlier DOCX files
remain byte-identical, and the PDF suite stays `core-v175`. See
[the redline notes](docs/REDLINE.md#formatting-inside-table-cells-and-untyped-story-references-docxodus-1797-1803).

`redline-v55` adds four reproducers and two controls for [Docxodus #1794](https://github.com/JSv4/Docxodus/issues/1794)
and [#1793](https://github.com/JSv4/Docxodus/issues/1793). Three change only a paragraph mark's size: of an empty
paragraph (`redline-mark-size-blank`), of three leading ones (`-leading-blanks`) and of a text paragraph (`-text`);
`redline-mark-size-centred-control` also centres the empty paragraph. Neither round trip reads marks, so a new
`mark-formatting` assertion declares each paragraph mark's size in both endpoints. `redline-indented-copy` edits one
word and indents the revision's property elements, and bounds `revision-count` to that edit; its control makes the
same edit unindented. Docxodus 9704704e left the mark changes untracked and emitted revisions for the indentation.
All earlier DOCX files remain byte-identical, and the PDF suite stays `core-v175`. See
[the redline notes](docs/REDLINE.md#paragraph-marks-and-indented-copies-docxodus-1794-1793).

`redline-v54` adds three reproducers and a control for [Docxodus #1784](https://github.com/JSv4/Docxodus/issues/1784):
a centred paragraph whose revision removes the formatting of some runs, beside a symbol, an underlined tab, or inside
a hyperlink. Docxodus 6c98b822 archived each run's original formatting on the wrong run, so reject formatted the wrong
words; neither round trip reads character formatting, so a new `run-formatting` assertion declares the bold and
underline of the text spans of both endpoints. `core-v175` adds a pair for [Docxodus #1786](https://github.com/JSv4/Docxodus/issues/1786):
a paragraph mark hidden with `<w:vanish w:val="on"/>` (`hidden-mark-on-spelling`) and with `w:val="1"` (control),
which join their paragraph to the next; Docxodus 6c98b822 read the `on` spelling as off and kept the paragraphs apart.
All earlier DOCX files remain byte-identical. New reference registration and full-suite scoring for `core-v175`
remain pending. See [the redline notes](docs/REDLINE.md#formatting-restored-to-its-own-run-docxodus-1784) and
[the PDF pair](docs/results/hidden-mark-on-spelling/README.md).

`redline-v53` adds four reproducers and three controls for [Docxodus #1775](https://github.com/JSv4/Docxodus/issues/1775),
section property changes that leave a value out of one side of their `w:sectPrChange`. In
`redline-section-orientation-default` and `redline-inline-section-orientation-default` a portrait section, whose
original leaves `w:orient` at its default, turns landscape; `redline-section-orientation-stated-control` states the
original's orientation. In `redline-section-title-page-off` the final section loses its title page; its control
states `<w:titlePg w:val="0"/>` itself. Docxodus d99765d7 copied each side's properties as written, so the archive
held no orientation and the section held no title page beside an archive that had one; a new `section-change-values`
assertion reads the literal values on both sides. In `redline-section-page-width-runs` only a section's page width
changes, and Docxodus d99765d7 also gave the paragraph's run an empty `w:rPrChange`, which `revision-count` catches;
its control also bolds the run. All earlier DOCX files remain byte-identical, and the PDF suite stays `core-v174`. See
[the redline notes](docs/REDLINE.md#values-a-section-change-leaves-out-docxodus-1775).

`redline-v52` adds three reproducers and two controls for [Docxodus #1771](https://github.com/JSv4/Docxodus/issues/1771),
two lock-note sections whose revision names its header parts by relationship ids of its own, or turns off a
section's title page. In `redline-revision-part-two-stories` the revision keeps the first section's header under
a new id and lets the second section inherit it; in `redline-header-ids-swapped` the two unchanged headers swap
ids; `redline-header-ids-renamed-control` keeps both under new ids (these two also change one word of the body). Docxodus 54eb5836 wrote a section break both
documents share with the revision's references and resolved them in the original's package, so rejecting the first
reproducer put the second section's header in the first section, and both endpoints of the second showed the
second header twice. In `redline-inline-title-page-off` only the first section's `w:titlePg` changes, so the
paragraph ending that section is otherwise unchanged and Docxodus 54eb5836 copied the revision's section
properties without a `w:sectPrChange`; `redline-inline-title-page-off-margin-control` also changes the margin.
The markup view holds no section properties, so a `section-flags` assertion on the rejected document catches the
lost title page. All earlier DOCX files remain byte-identical, and the PDF suite stays `core-v174`. See
[the redline notes](docs/REDLINE.md#revision-relationship-ids-and-an-inline-title-page-docxodus-1771).

`core-v174` adds two original pairs for [Docxodus #1764](https://github.com/JSv4/Docxodus/issues/1764).
`section-page-universal-measures` writes an A4 page with 2 cm margins as a Strict save writes twips measures,
`w:pgSz w:w="595.30pt"` and `w:pgMar w:top="56.70pt"`, in a Transitional package; Docxodus 644bbc9a printed it
on Letter paper. `chart-strict-part` holds a bar chart whose part alone is written in the Strict namespaces;
Docxodus 644bbc9a drew it empty. Each has a control (the page in twips; the chart part in the Transitional
namespaces). The physical page geometry, two `marker-region` checks and the chart's token inventory decide
them. `core-v169` and `core-v170` are claimed by open PRs. All earlier DOCX files remain byte-identical. The
redline suite is unchanged. New reference registration and full-suite scoring remain pending. See
[the evidence](docs/results/universal-measures-strict-parts/README.md).

`redline-v51` adds a reproducer and control for [Docxodus #1763](https://github.com/JSv4/Docxodus/issues/1763):
a revision that removes every header from a three-section body. In `redline-shared-header-removed` the original's
first and third sections share one header part; Docxodus 644bbc9a bound that part only where it reappeared, so
its redline's first section had no header and rejecting it lost that header. In
`redline-shared-header-removed-own-control` each section has its own part. The reject round trip and a
`section-stories` check catch the defect. References cannot be tracked, so the accepted expectation is the
revision with every section's header story left empty. All earlier DOCX files remain byte-identical. See
[the redline notes](docs/REDLINE.md#a-removed-header-two-sections-share-docxodus-1763).

`redline-v50` adds eleven comparison cases for [Docxodus #1759](https://github.com/JSv4/Docxodus/issues/1759):
a tab or line break in a paragraph must not change how the text around it is compared. Five reproducers (a
phrase replaced in a paragraph that starts with a tab or a line break, or with a tab between the replaced words;
a lone shared comma between replaced words after a leading tab; and a clause laid out as tab, label, tab, text
rewritten in other words) each have a control without the tab or break, and two more controls keep a space
replaced by a tab, and an edited tabbed clause, as edits. The existing `revision-blocks`, `revision-text` and
`untracked-text` assertions decide them, so a redline that keeps spaces, a tab or a lone comma unmarked between
one-word revisions fails while both round trips pass. See [the redline notes](docs/REDLINE.md#tabs-and-line-breaks-docxodus-1759).

`redline-v49` adds an original Strict pair and its Transitional control for
[Docxodus #1758](https://github.com/JSv4/Docxodus/issues/1758). The Strict inputs write a header row's
`w:cnfStyle` without `w:val` and a shape's `a:lumMod` as `50%`, both valid in Strict. A redline that
keeps those values fails the mandatory `no-new-validation-errors` rule, because Transitional requires
`w:val` and writes percentages in thousandths. No new assertion is needed and all earlier DOCX files
remain byte-identical. LibreOffice references are pending. See
[the redline notes](docs/REDLINE.md#values-strict-writes-in-a-form-transitional-does-not-have-docxodus-1758).

`redline-v48` adds a reproducer and control for [Docxodus #1757](https://github.com/JSv4/Docxodus/issues/1757), comparisons that replace a three-section quarry document, each section under its own header, with unrelated kiln text. In `redline-mixed-section-stories` the revision has two sections, so section breaks are both deleted and inserted; Docxodus 1d45d551 then paired headers by section number, and rejecting its redline put the first two quarry sections under the next sections' headers. In `redline-mixed-section-stories-deleted-control` the revision has one section, so breaks are only deleted. The reject round trip catches the defect, and a `section-stories` check pins each review section's header text. `redline-v45` to `redline-v47` are claimed by open PRs. All earlier DOCX files remain byte-identical. See [the evidence](docs/results/mixed-section-stories/README.md).

`core-v173` adds an original reproducer and control for [Docxodus #1750](https://github.com/JSv4/Docxodus/issues/1750): a fixed 450pt Quince table whose rows all leave its last two grid columns unused (`w:gridAfter`). Word 2024 drops those columns and widens the other three in proportion to the table's preferred width, so `QuinceSum1` starts at 387pt; Docxodus 0af51ef5 keeps the grid's widths and starts it at 247pt. In `table-grid-unused-columns-filled-control` the last row fills the grid and nothing widens. Two version 2 `marker-region` checks per case pin the second and third cells' first words. `core-v169` and `core-v170` are claimed by open PRs. All earlier DOCX files remain byte-identical. The redline suite is unchanged. New reference registration and full-suite scoring remain pending. See [the evidence](docs/results/unused-grid-columns/README.md).

`core-v172` adds two inputs and a control for Docxodus #1751, on the #1738 page-foot paragraphs: in
compatibility mode 15 Word 2024 keeps a page's last body line's leading above a note band that holds
notes. A fifth paragraph that cites nothing (`notes-page-foot-uncited-line-mode-15`) and a fifth
paragraph without widow control (`notes-page-foot-widow-off`) therefore end on page 2; their mode 14
counterparts (`notes-page-foot-uncited-line` and the new `notes-page-foot-widow-off-mode-14-control`)
end on page 1. Regions are the page of each marker in Word 2024. All earlier DOCX files remain
byte-identical. LibreOffice references are pending. See [the evidence and limits](docs/results/note-page-foot/README.md).

`core-v171` adds two inputs and two controls for Docxodus #1738: double-spaced paragraphs, each
citing a one-line footnote, where the fifth runs across the foot of page 1. Word 2024 moves the
fifth paragraph's citing line to page 2 with its note; in compatibility mode 14, a fifth paragraph
that cites nothing ends page 1 with its leading under the note band. The controls are the four
paragraphs alone and eight paragraphs at 1.5 lines. Regions are the page of each marker in Word
2024. LibreOffice references are pending. See [the evidence and limits](docs/results/note-page-foot/README.md).

`redline-v44` adds three cases for [Docxodus #1700](https://github.com/JSv4/Docxodus/issues/1700),
lists whose bullet is a picture: a revision adding such a list, a list replaced by an unrelated
one where both documents number their picture bullet 0, and a control adding the same list with
an ordinary bullet. A new `picture-bullets` check (metric contract 31) reads, for every list
paragraph of each resolved endpoint, the image its level draws. Word 2024 refuses a redline whose
level names a missing picture bullet, and neither round trip nor the SDK validator sees it. See
[evidence](docs/results/picture-bullets/README.md).

`redline-v43` adds a text-box deletion pair for Docxodus #1699: a deleted run that anchors a text box
keeps the box's text ordinary, as Word 2024 writes it, and a control deletes the paragraph beside a
box that stays. A new `deleted-text-owned` assertion requires deleted text to lie in a deletion of
its own story, which neither round trip nor the schema checks. See
[the redline notes](docs/REDLINE.md#a-deleted-run-that-anchors-a-text-box-docxodus-1699).

`redline-v42` adds an inserted-chart pair for Docxodus #1702. The revised document is a Transitional
package whose chart part alone is written in the Strict namespaces, so the `r:id` naming the
chart's annotation drawing is in the Strict relationships namespace; the control's chart part is
Transitional. A new `relationship-ids` assertion requires every relationship id written in a part
of the redline to resolve in that part (metric contract 29). Word 2024 refuses a redline that
leaves the id dangling. LibreOffice references are pending. See
[the redline notes](docs/REDLINE.md#an-inserted-chart-whose-part-is-strict-docxodus-1702).

`core-v168` adds an original three-level comment thread and a flat-note control for [Docxodus #1277](https://github.com/JSv4/Docxodus/issues/1277). The pair differs only in parent links. Their PDFs hide comments and retain body/page checks. The margin-profile HTML companion uses a new version 1 `marker-block-width` assertion: each reply's note paragraph must have the content width of the root note's paragraph within 0.5px, so a reply that repeats the note's border and padding inside its parent fails. All earlier DOCX files remain byte-identical. The redline suite remains `redline-v41`. New reference registration and full-suite scoring remain pending.

`redline-v41` adds a Strict-conformance reject pair for Docxodus #1268: one paragraph deletes
“Amber prism” and inserts “Indigo prism” in a Strict package (purl.oclc.org namespace and
relationship-type URIs), and the control is the same package in the Transitional class. Both use
the `reject` operation and must return the original with no revision markup. The benchmark's
revision engine now reads a Strict package under Transitional names (metric contract 28). See
[the redline notes](docs/REDLINE.md#rejecting-revisions-in-a-strict-conformance-package-docxodus-1268).

`core-v167` adds two inputs and two controls for Docxodus #1652: three one-line paragraphs under
a styles part with no `w:pPrDefault` (with and without `w:docDefaults`), which Word 2024 prints at
8pt after and 1.16 lines, beside an empty and an explicit single-spacing `w:pPrDefault`. Regions are
Word 2024's word boxes. `redline-v40` adds the matching comparison reproducer and control.
LibreOffice references are pending. See [the evidence and limits](docs/results/missing-paragraph-default/README.md).

`core-v151` adds eight line-content cases for Docxodus #1565 and #1567: empty break lines,
an 18pt list number, a centered lead label and a mapped Symbol bullet, each with a control.
Slots follow native Word's per-line rule. See [the Word evidence and labeled renders](docs/results/line-content-height/README.md).

`redline-v39` adds three math cases for Docxodus #1189: a fraction whose control character was
inserted and then deleted is removed by Accept All and by Reject All, as in Word 2024. Two use the
`accept` operation and one `reject`. See [evidence](docs/results/math-control-revisions/README.md).

`redline-v38` adds eight cell-revision cases for Docxodus #1694: a deleted cell whose own paragraph
mark is tracked as deleted, accepted through the session and through `RevisionProcessor`. Word
leaves the row one cell short; each control deletes only the cell's run, where Word widens the
neighbour. See [the redline notes](docs/REDLINE.md#a-deleted-cell-whose-paragraph-mark-is-deleted-docxodus-1694).

`redline-v37` adds twenty cell-revision cases for Docxodus #1688: rejected cell insertions, rows and
a table whose every cell leaves, and `RevisionProcessor` accepting a deleted first cell and a
deleted cell inside a content control, each beside a control. A new `accept` operation mirrors
`reject`. See [the redline notes](docs/REDLINE.md#cells-that-leave-a-row-docxodus-1688).

`redline-v36` adds twelve cell-revision cases for Docxodus #1404: a tracked deletion of a row's
first or middle cell, and tracked deletions and an insertion on cells wrapped in their own content
controls, each resolved in bulk through the public session and each with a bare-cell
control that resolved before the fix. Expected geometry is what desktop Word 2024 writes. See [the redline notes](docs/REDLINE.md#session-revision-resolution).

`redline-v35` adds a document-default spacing reproducer and a `Normal`-style control for
Docxodus #1576, with a `style-run-history` check: Word's Reject All resets a style's run
properties when its spacing revision has no `w:rPrChange`. See [evidence](docs/results/default-spacing-history/README.md).

`redline-v33` adds revised running stories before deleted section boundaries, first-page flags,
and a retained-paragraph control for Docxodus #1555. See [evidence](docs/results/revised-section-stories/README.md).

`core-v103` adds four exact-spacing justification cases for Docxodus #1524. Native Word confirms
that mode 15 justified text can fit a bounded compressed line while legacy and left-aligned
controls retain natural wrapping. See [native comparisons and diagnostic limits](docs/results/exact-justification/README.md).

# DOCX fidelity bench

`core-v153` adds six original Sorrel tall-row cases for Docxodus #1558: a row whose minimum height
is taller than the page (exact-height control), a minimum-height row its 70 lines make taller than
a page (no-height control), and a tall row with centered cells (top-aligned control). Word 2024
adjudicates each marker's page and box. LibreOffice references are pending. See
[the Word measurements and labeled renders](docs/results/tall-rows/README.md).

`core-v154` adds three original Mariner cases for Docxodus #1559 and #1577, rendered with the All
Markup balloon layout (`commentColumnPlacement: "balloons"`). One comment marks the first line of a
Letter page and of an A4 page. Word 2024's Save as PDF zooms each page and its 3.7in markup area
by the 1/600 step nearest the paper's width over theirs (455 and 452) and centres the shrunken page
on the paper. `marker-region` assertions therefore hold the commented line and its `Commented`
label in the bands Word prints. The control has nothing for the balloons and prints at full size.
References and Word captures are pending.

`core-v152` adds eleven original Hazel text-placement cases for Docxodus #1550 and #1562: the
justified Hazel prose with no stated spacing, a bold word, a hyperlinked word, a numbered item
and a table cell, with left-aligned controls, plus kerning with a bold word, `w:kern` 0 and a
`w:kern` minimum equal to the text size. Word 2024 confirms every expected line. See
[the Word measurements and limits](docs/results/text-placement/README.md).
It also adds two original Thistle cases for Docxodus #1571: 51 double-spaced lines in 23 full
pitches plus 15pt, where the 24th line's text fits, and plus 13pt, where it does not. Word 2024
puts 24 and 23 lines on page 1 ([evidence](docs/results/last-line-leading/README.md)).

`core-v150` adds an embedded-font input and an unused-face control for Docxodus #1575. Both packages
embed an original Liatris program, obfuscated with its `w:fontKey`; cases list such families in
`embeddedFonts`, which the host never provisions. LibreOffice references are pending. See
[the evidence and limits](docs/results/embedded-fonts/README.md).

`core-v155` adds three automatic paragraph spacing inputs with flag-free controls and a contextual
spacing pair for Docxodus #1553: the document's first paragraph, a table cell, a paragraph beside a table,
and contextual spacing on either side of a 5pt/14pt boundary. Regions are Word 2024's word boxes.
LibreOffice references are pending. See [the evidence and limits](docs/results/automatic-spacing/README.md).

`core-v149` adds four fractional whole-number measure inputs and whole-value controls for
Docxodus #1622: border `w:sz="4.5"` in paragraph, table and cell borders, and `w:gridCol w:w="4000.5"`.
Word 2024 truncates each value. LibreOffice references are pending. See [the evidence and limits](docs/results/fractional-measures/README.md).

`core-v166` adds an original paragraph-style footer frame whose paragraph restates only `w:wrap` in its own `w:framePr`, and a control that restates every frame attribute directly, for Docxodus #1276. Both should resolve to the style's 432pt page-anchored frame 50.4pt from the page edge; body, frame-text and centered-footer position assertions retain misplacement. A second pair puts a 144pt frame in a style that centres it with `w:xAlign`: the reproducer's own `w:framePr` sets only `w:wrap` and `w:x`, and the control restates every attribute with `w:x` in place of `w:xAlign`. Both should place the frame 100pt from the page edge, not centred. Earlier DOCX bytes are unchanged.

`core-v165` adds three inputs and controls for Docxodus #1654: a line break (`w:br`) in a numbered
item, after a tab that reaches a hanging indent, and after a tab on an indented first line. Word
2024 starts the text after the break at the paragraph's left indent in all three. Each control
drops only the tab, and the list number with it. Regions are the horizontal span of each label.
LibreOffice references are pending. See [the evidence and limits](docs/results/break-indent/README.md).

`core-v164` adds four more inputs and controls for Docxodus #1692, each about the paragraphs inside
one box: `w:keepNext` on the last of them, which Word 2024 moves alone to the next page; two with
different shading, each filled from the paragraph above to its own space after; a shaded box with no
right border; and a `w:between` rule, drawn below the upper paragraph's space after. Regions are
each label's line slot and page; the fills and a 3pt coloured rule are declared as Word paints them.
LibreOffice references are pending. See
[the evidence and limits](docs/results/bordered-paragraph-spacing/README.md).

`core-v163` adds six inputs and controls for Docxodus #1692, each about the box around bordered
paragraphs: a `w:between` rule between the paragraphs of a box, the same beside a paragraph that has
none, contextual spacing across the edge of the box, `w:pageBreakBefore` and `w:keepNext` on a
bordered paragraph, and shading, which Word 2024 fills to the border. Each control drops only the
property under test. Regions are each label's line slot and page, which hold Word 2024's word boxes;
the shading pair declares the fill Word paints. LibreOffice references are pending. See
[the evidence and limits](docs/results/bordered-paragraph-spacing/README.md).

`core-v162` adds four inputs and controls for Docxodus #1677: a bordered paragraph with 14pt before
and after between other paragraphs, three such paragraphs sharing one box, the first under
`w:doNotUseHTMLParagraphAutoSpacing`, and one moved to the top of page 2. Word 2024 draws the border
around the text only, so the spacing lies outside the box and collapses, adds or drops as an
unbordered paragraph's does. Each control drops only the border. Regions are each label's line slot
and page, which hold Word 2024's word boxes. LibreOffice references are pending. See
[the evidence and limits](docs/results/bordered-paragraph-spacing/README.md).

`core-v161` adds three inputs and controls for Docxodus #1551: three labels a paragraph split by
line breaks on an 18pt line grid, which Word 2024 puts on the grid as it does wrapped lines (18pt,
36 a page), the same at 20pt at-least spacing, where Word puts the minimum's surplus above the grid
lines, and a 24pt word after each 12pt label at 0.8 lines, which Word lays out on the grid as at
single spacing (36pt). The first two controls drop only the grid; the third keeps the grid and
drops the multiple. Regions are the band each line's text occupies, and they hold Word 2024's word
boxes. LibreOffice references are pending. See [the evidence and limits](docs/results/single-line-grid/README.md).

`core-v160` adds three inputs and controls for Docxodus #1551: a bold word after each label and a
24pt word after each 12pt label on an 18pt line grid, which Word 2024 gives the grid lines their
tallest text needs (18pt and 36pt), and 1.5-line spacing on the grid, where Word centres each
line's text in its 27pt line. Each control drops only the grid. Regions are the band each line's
text occupies, so they also test where the text sits, and they hold Word 2024's word boxes.
LibreOffice references are pending. See [the evidence and limits](docs/results/single-line-grid/README.md).

`core-v159` adds two inputs and controls for Docxodus #1551: 24pt text with 30pt at-least spacing
on an 18pt line grid, which Word 2024 gives the two grid lines its text needs (36pt, 18 a page),
and a tracked deletion shown in every paragraph, printed in markup, which Word keeps on its 18pt
grid line. Each control drops only the grid. Regions are each label's line slot and page, which hold
Word 2024's word boxes. LibreOffice references are pending. See [the evidence and limits](docs/results/single-line-grid/README.md).

`core-v158` adds two inputs and controls for Docxodus #1551: 15pt at-least lines on an 18pt line
grid, which Word 2024 gives whole 18pt lines (36 a page), and one line before in a document with a
tracked insertion, printed in markup, which Word counts as one 18pt pitch on the grid. Each control
drops only the grid. Regions are each label's line slot and page, which hold Word 2024's word boxes.
LibreOffice references are pending. See [the evidence and limits](docs/results/single-line-grid/README.md).

`core-v157` adds two inputs and controls for Docxodus #1553: 14pt after and 14pt before under
`w:doNotUseHTMLParagraphAutoSpacing`, which Word 2024 adds to 28pt (the control drops only the setting),
and automatic spacing in a two-paragraph header, 14pt after its last paragraph included (the control
drops only the flags). Regions are Word 2024's word boxes. LibreOffice references are pending. See
[the evidence and limits](docs/results/automatic-spacing/README.md).

`core-v156` adds four empty section-mark inputs and controls for Docxodus #1572: an empty
paragraph that only carries a section break, before a continuous, a spaced and a two-column
section, and after page breaks. Word 2024 sets the mark on the preceding line, so each control
carries the same break on that line. LibreOffice references are pending. See [the evidence and limits](docs/results/section-marks/README.md).

`core-v144` adds a three-section default-story inheritance case and explicit-reference
control for Docxodus #1619. PDF checks preserve the paginated story behavior while product
tests assert flow selection. See [all-page native previews and limits](docs/results/flow-story-inheritance/README.md).

`core-v143` adds a split-run input and whole-run control for Docxodus #1624.
These check preserved PDF content, formatting and placement; flow-HTML span coalescing
is asserted by the product's DOM regressions. See [the labeled native previews and limits](docs/results/text-spans/README.md).

`core-v137` adds six manual text-width cases for Docxodus #1564: expansion, compression,
contiguous and separate IDs, paragraph continuation, and an unchanged ordinary-text control.
All 1012 prior document inputs are unchanged. See the
[labeled comparisons, exact glyph checks and diagnostic limits](docs/results/manual-text-width/README.md).

`core-v136` adds six short/continued footnote percentage-width cases and two independent
footer-rounding controls for Docxodus #1564. All 1004 prior inputs are unchanged.
The long 100% note retains its existing pitch diagnostics; see
[the labeled comparisons and limits](docs/results/footnote-character-width/README.md).

`core-v102` adds six original paragraph-fragmentation cases for Docxodus #1521. The tracked/textbox
matrix and four-page controls pin every line's page and region. All 738 previous inputs are unchanged.
See [all six labeled comparisons and diagnostic limits](docs/results/paragraph-fragmentation/README.md).

`redline-v29` adds empty running stories in inserted opening sections and a stable-section
control. See [evidence](docs/results/inserted-section-stories/README.md).

`redline-v28` adds complete-rewrite diagnostics for articles, list numbers and linked
articles, plus a distinct-word control. See [evidence](docs/results/complete-rewrites/README.md).

`redline-v27` adds two unchanged-field/default-spacing reproductions and a literal-text
control for [Docxodus #1533](https://github.com/JSv4/Docxodus/issues/1533). Effective spacing
is checked after independent acceptance and rejection; text alone cannot pass these cases.
See [the review evidence](docs/results/field-default-spacing/README.md). Existing fixture
bytes and the PDF track are unchanged.

`core-v101` adds 14 original review-visibility cases for Docxodus #1523. Formatting-only,
comment-only and combined controls accompany all eight combinations of formatting,
text-revision and comment visibility. Native PDFs with comments hidden retain the layout comparison;
independent delivered-HTML observations and printed companions check the requested policy.
All 724 prior document inputs are unchanged.
[All 14 labeled comparisons](docs/results/review-visibility/README.md) show the native primary
profile and the default/requested candidate review display.

`core-v100` adds nine original fractional-table-border cases for Docxodus #1522:
quarter-, half-, one- and three-point rules, inherited styles, merged shared segments,
wrapping boundaries and a borderless control. The opt-in `colored-rule-widths` check
reads physical vector widths independently of the 96-DPI raster, whose pixel grid can
hide subpixel differences. Existing raster scoring and all 715 prior inputs are unchanged.
[All nine labeled comparisons](docs/results/fractional-table-borders/README.md) include full pages and table crops.

`core-v99` adds eight original DrawingML-group cases for Docxodus #1527: independent
header/body stories, nested and scaled coordinates, mixed picture/shape members, and
single/separate controls. [All eight labeled comparisons](docs/results/drawingml-group-stories/README.md)
include complete token inventories and explicit baseline refusal panels.

`core-v96` adds eight original frame-clearance cases for Docxodus #1510: four native
preceding-text/page-end reproducers and four matched zero-distance controls. Complete token
inventories and Word-adjudicated marker regions preserve fixed frame paint and page ownership.
[All eight labeled comparisons](docs/results/frame-clearance/README.md) record native font substitution.

`core-v95` adds seven original inline-frame interval cases for Docxodus #1509: centered,
interior, right and page-relative wrapping with below-frame, unwrapped and ordinary-flow
controls. Complete token inventories and Word-adjudicated position checks preserve both
available intervals.

`core-v94` adds five endnote-comment export cases for Docxodus #1505: long single
paragraphs, multiple paragraphs, nested replies, and short controls. They reuse the
original Maple inputs and require every body and comment word in the printed companion.

`core-v93` adds 30 original inline-frame cases for Docxodus #1487, with body, header,
footer, cell, page-end, separate-carrier, edge-distance and header-overhang controls. The versioned
`non-overlapping-markers` check detects overprinted labels while allowing native Word's
beside-frame layout and LibreOffice's ordinary paragraph flow. Complete inventories,
page/position bounds and raster comparisons still apply. All 645 prior inputs and case
declarations are preserved apart from their shared generator hash. [All 30 cases and labeled local comparisons](docs/results/inline-frames/README.md)
include completed production comparisons: candidate 30/30 versus main 15/30 mandatory checks, with 15 unchanged controls. These cases do not claim exact Word raster parity.

`core-v92` adds twelve original textbox-fit cases for Docxodus #1492, covering omitted fit,
theme defaults, local precedence and running stories. [All twelve cases and labeled previews](docs/results/textbox-fit/README.md)
retain complete token inventories and independent visible-label bounds. All native references
are eligible; completed production measurements and their full-page previews are linked there.

`core-v91` adds thirteen original bordered-footnote cases for Docxodus #1491, covering two- and
three-page notes, box and bottom borders, kept paragraphs, headings, table cells and controls. Complete
source-token inventories remain mandatory. [All thirteen cases and labeled previews](docs/results/bordered-footnotes/README.md)
distinguish eleven eligible LibreOffice references from two incomplete table references that
remain unscored. Production measurements of the eleven eligible cases are complete and linked there.

`core-v90` adds seven original complete-comment PDF cases for Docxodus #1490. A separate
print profile checks source text, paint, bounds and paper geometry while the primary hidden-comment
PDF retains its native layout comparison. [All seven cases and labeled previews](docs/results/complete-margin-comments/README.md)
separate local diagnostics from completed production-runtime measurements.

`core-v86` adds ten original TIFF/WMF image cases and PNG controls for Docxodus #1484.
Independent per-color bounds and paint coverage checks cover both figures, image sizing,
headers and VML groups. [Native diagnostic evidence and all ten previews](docs/results/static-images/README.md)
record Word/LibreOffice differences and the pending production-export measurements.

`core-v78` adds an authored natural-line-height reproducer and exact-height control for
[Firefox page-view overlap](docs/results/firefox-line-height/README.md) (Docxodus #1424).
The fixtures are in the PDF track; a separate browser diagnostic checks their glyph overlap
and complete text in Firefox and Chromium. Existing input bytes and assertions are unchanged.

`redline-v21` adds Compare and Consolidate moved-paragraph reproducers for Docxodus #1420 and
ordinary replacement controls. A structural assertion checks moved and deleted text carriers;
accept/reject and schema checks remain mandatory. [LibreOffice and Word Online previews](docs/results/move-from-text/README.md)
show the local outputs; Word Online opens both baseline and fixed output.

An [unweighted font diagnostic](docs/FONT_DIAGNOSTICS.md) covers actual fallback-face
observations, unused declarations and per-page request attribution. It independently reads
font names from produced PDFs and keeps missing-font warnings and verification status intact.

An additional [unweighted editor browser diagnostic](docs/editor/README.md) covers review
counts/targets, tab caret movement and native plain/rich clipboard actions with ten original
reproducer/control inputs (`editor-ui-v1`; `editor-ui-v2` adds eight field-atom inputs, `editor-ui-v3` eight
line-break, list and paste inputs, `editor-ui-v4` twenty-six picture, field, link and citation inputs,
`editor-ui-v5` twelve key and click inputs, `editor-ui-v6` six citation inputs and `editor-ui-v7` and
`editor-ui-v8` two selection inputs each, above).
[Labeled before/after evidence](docs/results/editor-review-tabs/README.md)
records five baseline failures, five passing controls and ten candidate passes. The PDF and
redline suites and their metrics are unchanged.

`core-v77` adds 37 independently authored positioned-story, tab, textbox and wrapping cases.
The new fixed-box clipping contract derives optional words only from conservative source geometry
and exact paragraph lines; candidate-reported clipping never grants an exemption. All 496 previous
inputs and case assertions remain unchanged apart from shared generator hashes.
[Focused evidence](docs/results/export-story-contexts/README.md) separates original failures,
composition regressions, explicit warning/strict-policy outcomes and reference limitations.

`core-v76` adds 40 independently authored paragraph, table, textbox and inline-object cases.
They cover automatic spacing, both tab carriers, bookmarked and merged tables, impossible
cell keeps, inherited frame defaults, signed wrap clearances, floating pictures, and stable
warning identities for deliberately undecodable repeated header images. All 456 prior input
bytes and assertions are preserved; only shared generator hashes change.
[Focused diagnostic evidence](docs/results/export-inline-contexts/README.md) records exact
renderer revisions and explicit placeholder/reference limitations without a fidelity score.

`core-v75` adds 28 independently authored continuation and geometry cases, with an unchanged
DrawingML background control reused in the focused set. Cases cover border-style reopening,
inline and floating pictures, off-paper shapes and blank boxes, zero-font marks, promoted frames,
text-box contextual spacing, and over-wide running-story tables. All 428 previous DOCX inputs
and case assertions remain unchanged; shared generator hashes are refreshed.
[Focused review evidence](docs/results/export-reliability-continuations/README.md) records exact
source identities, public-API checks, bitmap inventories, and reference limitations without
claiming a full-suite fidelity score.

`core-v74` adds 34 independently authored export-reliability cases and controls: running-story
spacing and margin cells, unpainted source carriers, fixed-textbox blank lines, oversized paragraphs
and cells, citing tables, unused XML, fractional twips, table width, and header background pictures. All 394 previous DOCX
inputs remain byte-identical. [Focused evidence and qualifications](docs/results/export-reliability/README.md)
distinguish public-API availability checks from registered references and fidelity scores.

`core-v73` adds six original nested-inline rendering cases for Docxodus #1410: 64 hyperlinks,
simple fields, or mixed hyperlink/control/custom-XML wrappers, each with a flat-text control.
They retain the existing 120-second conversion deadline and all PDF checks. All six inputs are
schema-clean; all prior DOCX bytes and the `redline-v20` corpus remain unchanged. Focused CI
measurements use a distinct diagnostic suite identity; default measurement still covers both
complete tracks.
[Measured before/after results and all six labeled previews](docs/results/nested-inline-render/README.md)
record three baseline readiness failures and six candidate PDFs with all mandatory checks passing.
The focused score is 49.99744 → 98.58696; the mixed case remains 91.72840.

`redline-v20` adds fourteen original paragraph-rewrite cases for Docxodus #1406: unchanged echoes
and outside edits around bound/citation controls, plus formatted multiline echoes. Each has an
ordinary-text control. Native control subtrees, including binding paths/store ids and field instructions, are checked exactly;
raw candidates must have no revisions. Existing semantic, schema and LibreOffice checks remain
mandatory. See [the contract](docs/REDLINE.md#whole-paragraph-control-preservation). All prior DOCX
bytes and eligibility declarations remain unchanged; the PDF suite stays `core-v72`.

`redline-v19` adds twenty original visible-text span cases for Docxodus #1387/#1409: native tabs, breaks, carriage returns, positional tabs, hyphens and symbols, plus inline custom XML, each with an ordinary-text control. Accepted/rejected native atom names and every Word attribute are checked exactly, alongside existing semantic and schema checks. Three newly authored LibreOffice views are narrowly ineligible after schema-clean, fresh-profile calibration; all other views remain mandatory. See [scope and qualifications](docs/REDLINE.md#visible-run-atoms-and-inline-xml) and [all labeled review previews](docs/results/visible-atoms/README.md). All prior DOCX bytes and eligibility declarations remain unchanged; the PDF suite stays `core-v72`.

`core-v72` and `redline-v18` add package-shape cases for Docxodus #1384 and #1388. Four PDF inputs pair a well-formed control with an embedded-font part that has no content type, a glossary typed only as generic XML, and an external hyperlink reusing the settings relationship's id; the Open XML SDK refuses all three at open. Eight redline cases (a new `packages` category) compare those packages, and a multi-recipient `mailto:` link target that `System.Uri` rejects, against a revision with one added paragraph, each with a control; a new `hyperlink-targets` assertion requires link targets to survive exactly as written. The asset audit now permits exactly two shapes these cases need: reserved `example.com` hyperlink targets and a placeholder (not a font program) at an embedded-font relationship. The validator now opens an in-memory copy of a temporary copy, since the SDK otherwise writes a rewritten link target back into the file it validates, and an output the SDK cannot open always fails validity, even when its inputs cannot be opened either. All prior DOCX bytes are unchanged. See [the redline notes](docs/REDLINE.md#package-shapes-and-external-link-targets-docxodus-1384-1388) and [the labelled sheets](docs/results/package-shapes/).

`core-v71` adds three independently captured Word baseline and word-advance controls for Docxodus #1124: 40 paragraphs covering two fonts, new sizes, spacing multiples and ordinary-space alignment. See [native/candidate evidence and provider qualifications](docs/results/native-text-precision/README.md). All 381 prior PDF inputs and the historical CI suite are unchanged.

`core-v70` adds two independently captured Word justification controls for Docxodus #1124, covering 45 held-out paragraphs at 11pt and 12pt. See [all native/candidate pages and measurement qualifications](docs/results/justification-lines/README.md). The 379 prior PDF inputs and historical CI suite are preserved.

An independent MIT benchmark of delivered PDF rendering and of document comparison. The harness and every input document are authored in this repository. It measures layout, visible content, physical pages, fonts, and declared feature assertions. It produces portable HTML evidence and JSON measurements.

The initial reference track is **LibreOffice**, pinned in CI to 25.8.7.3. Word reference PDFs can be registered as separate tracks. The current PDF suite is `core-v74`, with report-only renderer CI. A separate comparison track, `redline-v18`, scores redlines on accept/reject round trips; see [Redline track](#redline-track). Close-match thresholds have not been calibrated as release gates.

`redline-v16` added seven original reviewer-account cases for Docxodus #1317: namesakes with a different or absent account, principal-name and object-id aliases, a legacy control, and the first revision/comment under a free name. Public name-status queries, exact reviewer metadata and retained insertion/deletion markup supplement independent round trips and schema checks. All prior DOCX bytes remain unchanged; the PDF suite stayed `core-v62`.

`core-v69` adds fourteen original kept-note paragraph controls for Docxodus #1217: ten mode/widow neighbors and four 120-line continuations with first/mid-page citations. Exact Word input hashes, complete token inventories and every body/note marker page are bound in [the evidence](docs/results/kept-note-paragraphs/README.md). The long controls expose the natural-line probe precision and first note-only fragment budget defects. All 1,051 earlier DOCX files, `redline-v17` and the historical twelve-case CI selection remain unchanged. Raw long wrapping probes remain diagnostic; the missing original carried-note input remains unresolved.

`core-v68` adds nineteen original kept-citation and dense footnote-chain cases for Docxodus #1217, with native Word keep/widow/separator controls. Every input matches its captured Word hash; complete inventories and every marker's page are asserted. [All-page evidence and qualification](docs/results/kept-note-flow/README.md) retain remaining raster differences and the unresolved carried/oversized-kept-note cases. All 1,032 prior DOCX files, `redline-v17` and the historical 12-case CI inputs are unchanged. Local candidate diagnostics are unscored.

`core-v67` adds eight font-aligned note-table flow cases for Docxodus #1217, reusing the existing author's nested/ordinary, long-row and wrapped two-cell construction. Native Word input hashes, page assertions and all-page comparison sheets are retained in [the evidence](docs/results/note-table-flow/README.md). All 1,024 prior DOCX inputs, `redline-v17` and the historical 12-case CI inputs remain unchanged. Local candidate comparisons are unscored; remaining #1217 items are explicit.

`core-v66` adds 13 independently generated Times New Roman oversized-block cases for Docxodus #1202. They cover exact rows, header and nested tables, bordered paragraph continuations, physical paper clipping, footer overlap, and required blank final pages. All 1,012 earlier DOCX files remain byte-identical; `redline-v17` and the historical 12-case `core-ci-v2` inputs are unchanged. Native Word captures and labelled before/after diagnostic sheets are recorded in [the evidence](docs/results/oversized-page-blocks/README.md).

`core-v65` adds 19 original Times New Roman table-placement cases for Docxodus #1219 and #1244: eight margin/indent cases, five paragraph/table boundary controls, and six legacy layout controls. All 992 earlier DOCX files are byte-identical; `redline-v17` is unchanged. Native Word captures, renderer qualifications, unchanged residual differences, and screenshots are retained in [the evidence](docs/results/table-horizontal-placement/README.md). The original nested-table case now requires the two left-cell origins observed in Word, without changing its input.

`core-v64` adds the original Word-adjudicated Times New Roman zero-width column and 24pt control for Docxodus #1201. Both cover exact and at-least rows, borderless and bordered. All 990 prior DOCX files are byte-identical, and the `redline-v17` corpus is unchanged. Native Word references and unscored sandboxed export diagnostics are documented with the case evidence.

`core-v61` adds five story-comment cases for Docxodus #1310. Three reuse the original prepared inputs byte-for-byte: a footer comment, a footnote comment and a body-comment control. PDF profiles hide comments, keeping complete document-token/page checks. Two more cover a non-body range beside a real body comment reference, with a body-reference control. The delivered-HTML companion uses margin comments and requires all declared note text to be readable. These cases omit reference runs because LibreOffice cannot load the non-body reference shape; this is Docxodus's preservation contract, not a claim of Word behavior. Prior DOCX bytes and the redline suite remain unchanged.

`core-v60` adds eleven original literal-tab cases for Docxodus #1353: body, header, footer and mixed-text paragraphs, each with an explicit-tab control, plus literal/explicit tabs in visible deleted text and an untracked control. The marker must reach the right-hand part of the page; complete words, page geometry and unaligned raster measurements remain mandatory. The existing isolated-dot-leader policy is declared explicitly. Its source validator recognizes literal tabs in live/deleted text while keeping field instructions excluded; filtering and thresholds are unchanged. All prior DOCX bytes remain unchanged; the redline suite stays `redline-v15`.

`core-v59` adds four original table-property cases for Docxodus #1341. Final and original PDF profiles must preserve the independent widths, colored borders and cell margins of already adjacent tables. Each profile has a control with a paragraph separating the tables. Complete visible-token inventories, page checks and unaligned raster measurements remain in force. LibreOffice itself joins the adjacent pair using the second table's width and margins, so that reference is not proof of boundary preservation. The controls remain separate. This difference stays visible in the raster measurement; no reference eligibility or thresholds are relaxed. All prior DOCX bytes are unchanged; the redline suite stays `redline-v15`.

`redline-v15` adds eight original column-review cases for Docxodus #1330: leading/trailing omissions and mixed merged/omitted rows, with direct-edit controls. A tracked insertion must list one supported revision and resolve through the public bulk or selective API. Typed native outcomes, exact resolved table state and an empty registry/markup revision inventory are mandatory. All prior DOCX bytes remain unchanged; the PDF suite stays `core-v58`.

`redline-v14` adds sixteen original text-span cases for Docxodus #1337: tabs and line breaks between text nodes in one run, direct and tracked edits, and selections before or across the marker. Each reproducer has a control whose marker follows the edited text. Public span replacement must retain exact marker order through accept/reject. All prior DOCX bytes remain unchanged; the PDF suite stays `core-v58`.

`redline-v13` adds three original block-insertion reproducer/control pairs for Docxodus #1331. The public paragraph, horizontal-rule and table insertion APIs must refuse cell anchors before mutation or undo history, while body-paragraph anchors remain valid. Typed operation observations, exact unchanged table geometry, schema and text checks are mandatory. All prior DOCX bytes remain unchanged; the PDF suite stays `core-v58`.

`redline-v12` adds 20 original column-edit cases for Docxodus #1342: pending real/no-op grids, merged cells with pending shading, rows with pending height and omitted leading columns, and unit cells copied from merged references. Each reproducer has a revision-free control. Native insertion/deletion followed by bulk or selective revision resolution must match independently authored exact table states. All prior DOCX bytes remain unchanged; the PDF suite stays `core-v58`.

`redline-v11` adds full and partial tracked column-width edits for Docxodus #1322, each with an untracked control. The public session API must report one tracked revision (zero untracked), and independent assertions check grid, cell and table widths after accept/reject. All prior DOCX bytes remain unchanged. The PDF suite stays `core-v58`.

`redline-v10` adds a Strict self-comparison at exact raw package limits for Docxodus #1352 and its Transitional control. A mandatory semantic preflight runs with and without the package supplement before the ordinary redline round trips; missing or incorrect measurements fail the case. Earlier DOCX bytes remain unchanged. The PDF suite stays `core-v58`.

`core-v58` adds nine original leader-line cases for Docxodus #1285, each with an 864-twip right indent. `tabs-right-stop-pageref-field` holds the page numbers in `PAGEREF` complex fields to bookmarks on pages 2–5; `tabs-right-stop-pageref-control` has the same numbers as plain text. `tabs-right-stop-wrapped-title` has titles that wrap, so each page number belongs at the end of its title's last line; its control is `tabs-right-stop-in-right-indent`. `tabs-right-stop-second-stop-in-indent` puts a first right stop at 8800 twips, inside the right indent, followed by a right stop at 9360 or a left stop at 8900; `tabs-right-stop-second-stop-control` moves both before the line end. `tabs-right-stop-linked-bookmark` puts each entry in a hyperlink with its bookmark inside the link; `tabs-right-stop-linked-control` has no bookmarks. Title, last-title-word and page-number position assertions check every entry against the reference. Earlier DOCX bytes are unchanged. The redline suite remains `redline-v9`.

`core-v57` adds three original leader-line cases for Docxodus #1275. Four entries each have a label, a left title stop, and a right dot-leader page-number stop at the column edge. In `tabs-right-stop-in-right-indent`, an 864-twip right indent ends each line before that stop. In `tabs-right-stop-inline-markup`, the entries carry an empty bookmark, a non-breaking hyphen, underlined tab runs and struck tab runs. `tabs-right-stop-plain-control` has neither. Title and page-number position assertions check that each entry stays on one line, with its number on the stop. Earlier DOCX bytes are unchanged. The redline suite remains `redline-v9`.

`core-v56` adds five original inline-drawing cases for [Docxodus #1270](https://github.com/JSv4/Docxodus/issues/1270): a 144 by 72pt teal rectangle drawn as a plain DrawingML shape (`wps:wsp`, not a text box), the same rectangle as the only child of a group (`wpg:wgp`), each of these again inside a tracked deletion viewed in markup, and an inline teal picture of the same extent as the control. The rectangle is the only ink between two text paragraphs. Raster scores measure the rectangle, and a placement assertion requires the following paragraph to start below the rectangle's 72pt line. LibreOffice 25.8.7.3 draws the rectangle in all five cases, deleted ones with a change bar. Earlier DOCX bytes are unchanged. The redline suite remains `redline-v9`.

`core-v55` adds an original pair for Docxodus #1271, measured in markup view: a one-line 10pt footnote whose only run carries a pending formatting revision (`w:rPrChange`, italic removed), and a control without the revision; the inputs differ only in that element. Docxodus's default markup presentation underlines a revised run with a border, which hung below the note band, and its export refused the whole document as a clipped footnote. Each case requires the note's first word, `NoteQuartz`, in the footnote area of page 1 and on the citing line's page; the complete token inventory requires the whole note. LibreOffice 25.8.7.3 renders both notes in full on page 1. Word adjudication is pending: Word reference PDFs of the exact inputs have not been captured. Earlier DOCX bytes are unchanged. The redline suite remains `redline-v9`.

`core-v54` adds an original deleted-field pair for Docxodus #1272: a three-page running story whose footer line, "Sheet N of 3", is built from complex PAGE and NUMPAGES fields inside a tracked deletion (so their instructions are `w:delInstrText`), and a control with the same footer left undeleted. Both are measured in markup view, where the struck footer stays visible. Both fields cache the result 1, so the inventory (one 1, one 2, four 3s) and the page-1 and page-2 number placements fail a renderer that prints a cached result instead of the page's own number. LibreOffice 25.8.7.3 shows the deletion and advances both fields, and its direct captures of both cases are eligible. Word adjudication is pending: Word reference PDFs of the exact inputs have not been captured. Earlier DOCX bytes are unchanged. The redline suite remains `redline-v9`.

`redline-v9` adds an original reply-parent trio for Docxodus #1312: the revision adds a threaded reply to an unchanged comment, and the original gives that comment no paragraph id and no commentsExtended part, or a different paragraph id from the revision's; the control gives the comment the same paragraph id in both. A new `comment-threads` assertion requires the redline's reply to name its parent comment's paragraph id and every parent to have its own commentsExtended entry; neither round-trip view reads comment threading. LibreOffice 25.8.7.3 shows no revision for a reply whose markers are the only change and keeps it on reject, so its comparisons are declared ineligible for all three. Earlier DOCX inputs are byte-identical. (`redline-v8` is claimed by open bench PR #79; whichever merges second is renumbered at merge.)

`core-v52` adds two original pairs for Docxodus #1314, each a reproducer and a control that differ only by a pending tracked section-property change (`w:sectPrChange`) on the final section, measured in markup view. The first pair is about endnote format: an endnote under a section whose pending tracked property change (`w:sectPrChange`) stores earlier properties that numbered endnotes in decimal, and a control with the same section and no pending change. The current section declares no endnote format, so the document's lowerRoman setting applies and the citation and note both read `i`. Both are measured in markup view. The inventory (two `i`, no `1`) fails a renderer that reads the stored earlier properties as the section's own. LibreOffice 25.8.7.3 numbers both cases `i`, and its direct captures of both are eligible. The second pair is about a floating picture: a one-inch picture anchored 264pt from the page's left edge and square-wrapped on both sides, in an A4 section whose pending change stored earlier Letter properties. The picture's centre is right of the A4 page centre but left of the Letter one. A renderer that lays the section out on the stored Letter page moves the picture to the other side of the text. A `marker-region` assertion requires the paragraph's first word, `FloatLead`, to start at the left margin, beside the picture. LibreOffice 25.8.7.3 places it there in both cases, and its direct captures are eligible. Word adjudication is pending: Word reference PDFs of the exact inputs have not been captured. Earlier DOCX bytes are unchanged. The redline suite remains `redline-v7`. (`core-v51` is #80's. Open bench PRs #78 and #82 also claim `core-v51` and are renumbered at merge, as is this suite if one of them lands first.)

`core-v51` adds three original single-paragraph cases for Docxodus #1269: three tabs on automatic stops under a 12-twip and a zero `w:defaultTabStop`, and a 720-twip control; the cases differ only in that setting. The lead text runs past the hundredth 12-twip stop. The control places `TabNorth`, `TabEast` and `TabSouth` within 0.5pt of the reference. A correct 12-twip tab advances under 0.6pt, so position cannot tell it from a dropped one; that case catches a conversion failure and a half-inch fallback. Each word must end before it would on the half-inch grid and start no more than 3pt left of the reference. A zero interval has no automatic stops: Word for the web gives each tab no width, while LibreOffice 25.8.7.3 uses its own 1.25cm default. The zero case therefore carries Word-adjudicated regions: each word must start no more than 3pt left of its zero-width position and at least 4pt before LibreOffice's stop. The [Word evidence](docs/results/default-tab-interval-word.md) comes from captures of the Docxodus issue's own inputs and is not a registered reference. Where a word lands on the fine grid, or beside the preceding word, depends on the renderer's text measurement, which the raster score measures. Earlier DOCX bytes are unchanged. The redline suite remains `redline-v7`.

`core-v50` adds an original run-in pair for Docxodus #1294: three run-in sections whose headings (keepNext and keepLines, hidden paragraph mark) join the paragraph that follows, filling the end of a page, and a control whose headings carry no keep properties. The layout asserted is the behaviour Docxodus #1294 specifies, not a measured Word fact: a joined block keeps with the next block as its closing paragraph does, so two sections stay on page 1 and the third starts page 2. LibreOffice 25.8.7.3 applies the heading's keepNext to the whole block and chains all three sections onto page 2, so its direct capture fails the declared assertions; the `libreoffice-equivalent-controls` track captures the control instead, under a proof that the pair differs only in the headings' keep properties (see [Equivalent-control LibreOffice references](docs/REFERENCE_CONTROLS.md)). Word adjudication is pending: Word reference PDFs of the exact inputs have not been captured. Earlier DOCX bytes are unchanged. The redline suite remains `redline-v7`.

`core-v49` adds an original fitting nested footnote table and a matching ordinary-table control for Docxodus #1217. The nested cell ends with an unformatted structural paragraph; both cases require complete PDF text and keep all three note rows with their citation. Earlier DOCX bytes are unchanged. The redline suite remains `redline-v7`.

`core-v47` and `redline-v6` add eight original bookmark-reviewer cases for Docxodus #1212: same-paragraph edits in body paragraphs, content controls and table cells, their outside-edit controls, and independent removal/movement decisions. Each case has final/original PDF views and an authored redline with per-reviewer projections. All earlier DOCX bytes remain unchanged.

`core-v36` adds six PDF views for Docxodus #1190: table-boundary comparison, row-boundary consolidation,
and a plain-paragraph text control, each in final and original views. Candidates perform the operation
on the authored source inputs before production PDF export; references use independently authored
expected documents. All 150 prior PDF inputs are unchanged. Bookmarks have no visible ink, so these
PDF cases check retained text and layout. Six companion redline cases verify exact marker boundaries,
accept/reject behavior and individual reviewer attribution; the semantic reader now visits markers
between rows and cells. Copying either input or moving a boundary cannot satisfy the checks.


`core-v37` adds ten final/original PDF views and five independent comment cases for #1195/#1196, with wrapper and reviewer controls. All prior inputs remain unchanged.

The [2026-10-14 core-v17 Docxodus results](docs/results/core-v17-docxodus.md) record main `a56b448` at 70.377 and the integrated fixes for Docxodus #1115, #1116 and #1119–#1126 at 97.774, with calibration 100 and every mandatory check passing. The [2026-10-11 results](RESULTS.md) measure remote Docxodus main `6e0e6ca` on the 12-case `core-v3` suite: 57.92/100, with 9/12 mandatory passes and 1/12 close matches. Repeated LibreOffice exports score 100/100. Full evidence is retained by the linked CI run. `core-v4` added an absolute textbox control and a zero-relative-dimension reproduction for [Docxodus #1076](https://github.com/JSv4/Docxodus/issues/1076). `core-v5` added an empty-header control and a hidden-only header reproduction for [Docxodus #1077](https://github.com/JSv4/Docxodus/issues/1077), each with a following visible header line to check paragraph flow. `core-v6` adds zero-width inline glyph and overindented word reproductions, an ordinary glyph control, and a drawing-only textbox host for [Docxodus #1078](https://github.com/JSv4/Docxodus/issues/1078). The existing absolute textbox supplies its visible-host control. `core-v7` adds twenty-row vertical-merge ledgers and unmerged controls for [Docxodus #1079](https://github.com/JSv4/Docxodus/issues/1079), covering an early merge and a merge crossing the preferred page boundary. `core-v8` adds ninety-line archive registers and paragraph controls for [Docxodus #1080](https://github.com/JSv4/Docxodus/issues/1080), covering explicit text-wrapping breaks and two empty lines near page boundaries. `core-v9` adds integral/half-point page width and height pairs for [Docxodus #1081](https://github.com/JSv4/Docxodus/issues/1081). These expose Chromium PDF size quantization; the benchmark retains its 0.25pt physical-geometry check and reports the fractional cases as geometry failures even when the export API accepts bounded print rounding. `core-v10` adds three-page legacy `w:pgNum` headers and equivalent complex decimal `PAGE` field controls for [Docxodus #1082](https://github.com/JSv4/Docxodus/issues/1082), including a Roman-numbered section restarted at twelve. Two additional simple `PAGE` field cases record a separate Docxodus gap: its converter keeps their cached value rather than substituting the current page; the complete number inventory and per-page placement assertions expose that failure. LibreOffice 25.8.7.3 drops the legacy blocks, so its legacy captures fail the declared number inventory and are not valid references; those two cases need a compliant reference capture. `core-v11` adds ninety-line footnote inventories and paragraph controls for [Docxodus #1083](https://github.com/JSv4/Docxodus/issues/1083), with ordinary hard breaks and two empty lines near note-band boundaries. Marker placement assertions and complete inventories retain continuation and layout differences as failures, including the existing inset and spacing applied to later footnote paragraphs. `core-v12` adds single/dashed paragraph-border cards with omitted, explicit zero, and explicit thin sizes for [Docxodus #1084](https://github.com/JSv4/Docxodus/issues/1084). The standard leaves the omitted-size default application-defined; these cases retain differences between renderer defaults and the existing thin-border mapping in raster measurements. `core-v13` adds six universal-unit indentation inventories, an equivalent twip control, and a smaller point/twip pair for [Docxodus #1085](https://github.com/JSv4/Docxodus/issues/1085). Physical/logical edges, first-line indents, and bordered hanging paragraphs are included. Existing direction marks added to RTL PDF text remain failures of the exact token/marker assertions, including in the numeric controls. The prior 48 DOCX inputs are byte-identical; new reference registration and a full `core-v13` score remain pending. `core-v14` adds eleven original page-margin inventories for [Docxodus #1086](https://github.com/JSv4/Docxodus/issues/1086): six equivalent universal-unit forms and a twip control, a two-page point/twip pair with repeated running stories, and a millimeter/rounded-twip pair. All six body/story margins are exercised. These packages validate against the official ECMA Transitional XSD; the SDK's integer-only page-margin validation rejects unit forms. All 57 preceding DOCX inputs remain byte-identical. Focused local LibreOffice checks pass all 89 mandatory assertions, with 2/11 close matches; existing raster and line-placement differences remain visible in the numeric controls. New reference registration and a full `core-v14` score remain pending. `core-v17` adds `tables-vmerge-boundary-merged-kept`, an authored keep-with-next control for the boundary merge whose direct LibreOffice capture splits the declared group (bench #17). References are now eligible only when they pass their case's own declared assertions. Unit-valued minimum row heights, which LibreOffice collapses, use proven whole-twip controls; the 25.075pt case uses a bounded nearest-twip control (bench #16). The nine indentation inventories, whose logical paragraph has contradictory legacy aliases, use two authored logical-only controls; Word adjudication remains pending (bench #18). It also adds four regression inventories: simple `PAGE`/`NUMPAGES` header fields, border spacing on indented, grouped and hanging paragraphs, a half-point page with ink near every edge, and an overflowing exact-height row. `core-v18` adds nineteen regression inventories: A4 pages with 1417-twip margins whose twelve exact lines fall one twip short of the body band or overfill it by one twip, against 1416/1418-twip controls (Docxodus #1164); exact-height rows that hide a whole paragraph, a borderless zero-height row and a table of only such rows (#1168); a repeated header row with exact and atLeast rules, and a bordered paragraph clipped by an exact row, whose border clipping only the raster score measures (#1171); and footnote layout around a note that fills nearly a whole page, a continued note that must stay last on its page (with a control), a carried note with deferred citations, a keep-with-next heading beside a running continuation, and a table row citing a keep-lines note too tall for its page (#1178, #1179, #1180 and #1182). `core-v19` makes the footnote cases independent of how wide a renderer draws the superscript note number, which differs between providers: their position checks now use a note's second line or a body line. Four note inputs change (the #1179 pair, the #1180 case, rebuilt with a thirty-line note cited on line 31 of page 1, and the carried-note case), and `notes-keep-lines-note-in-table` changes only its position marker; the other 107 inputs are byte-identical to `core-v18`. `core-v20` changes no input. It replaces the reference-relative positions of `notes-carried-note-defers-citations` and `notes-keep-lines-note-in-table` with Word-adjudicated assertions taken from Word reference PDFs of the exact inputs: the citing paragraphs after a carried note start, with their notes, on the page where it ends, leaving the page between to the continuation, and a table row citing a kept note too tall for the rest of its page moves to the note's page. LibreOffice 25.8.7.3 does neither. Its captures stay eligible because these assertions do not bind a LibreOffice capture (see the scoring contract), but a candidate that follows Word on these two cases is compared with LibreOffice pages that hold different lines, so its raster score there is capped below a close match. Word reference PDFs of the nineteen `core-v18` cases, captured from their `core-v19` inputs, were registered on the `word` track; Word substituted Times New Roman for the declared Liberation Serif, so every capture fails `declared-font-families` and is ineligible, and no Word-track score exists yet. The 92 inputs before `core-v18` remain byte-identical, and every new LibreOffice 25.8.7.3 capture passes every declared assertion that binds it. Historical `core-v3` scores cannot be compared directly with the expanded suite.

`core-v21` adds eight original decoration inventories for [Docxodus #1220](https://github.com/JSv4/Docxodus/issues/1220): double underline, double strike, combined underline and strike, and dotted blue underline, each paired with a simpler control. Their raster scores measure line count, pattern and color; text inventories alone cannot detect these defects. All 111 preceding DOCX inputs remain byte-identical. Reference registration and full suite scoring are pending.

`core-v22` adds a zero-indent changed paragraph and an indented control for [Docxodus #1221](https://github.com/JSv4/Docxodus/issues/1221). Both request markup with Word-style revision presentation; the adapter now forwards this optional profile setting. The raster score measures bar placement; text inventories retain the inserted text. All 119 prior DOCX input hashes are unchanged. Reference registration and scoring are pending.

`core-v23` adds a bold-only revision with inherited font/size and an explicit matching snapshot control for [Docxodus #1222](https://github.com/JSv4/Docxodus/issues/1222). All 121 prior DOCX hashes remain unchanged. These cases also check the `title` attached to the unique `FormatLabel` marker in delivered standalone HTML: the PDF alone cannot expose an incorrect tooltip. HTML feature coverage is reported separately from the unchanged PDF score and participates in regression checks. A renderer without the requested HTML artifact has unmeasured HTML coverage. Reference-engine calibration remains PDF-only. New references and full suite scoring are pending.

`core-v24` adds an original numbered heading with a hidden paragraph mark and an explicitly visible-mark control for [Docxodus #1223](https://github.com/JSv4/Docxodus/issues/1223). The number inventory and heading/body placement checks retain visibility and line-flow failures. Local reference-engine observations place the hidden-mark body on the heading line and the control body on the following line; these are diagnostic observations, not registered reference scores. All 123 earlier DOCX hashes remain unchanged. New reference registration and full suite scoring remain pending.

`core-v25` adds three manual labels with hanging indentation and left-title/right-page-number tab stops, plus a narrow-label single-left-tab control for [Docxodus #1224](https://github.com/JSv4/Docxodus/issues/1224). Exact 12pt line spacing isolates tab geometry from automatic line-height differences. Complete number inventories and six title/page-number position assertions retain skipped stops, misplaced leaders and incorrect page-number alignment. Explicit spaces around the tab leader keep page-number words separate in PDF extraction. The source-verified `isolated-dot-leaders-v1` policy excludes only isolated decorative dot words from token counts; raw word geometry and all raster ink remain measured. All 125 earlier input hashes remain unchanged; reference registration and full suite scoring remain pending.

`core-v26` adds an original page-anchored footer paragraph frame and an otherwise identical ordinary-flow control for [Docxodus #1225](https://github.com/JSv4/Docxodus/issues/1225). The frame declares a 42pt horizontal offset, a 1pt text-relative vertical offset and a 504pt width; a centered ordinary footer paragraph follows it. Exact 12pt line spacing isolates placement. Body, frame-text and centered-footer position assertions retain misplacement while full token inventories retain missing or duplicated text. All 127 earlier input hashes remain unchanged; reference registration and full-suite scoring remain pending.


`core-v27` adds original 240-token and eight-token margin comments for [Docxodus #1226](https://github.com/JSv4/Docxodus/issues/1226). The PDF profile hides comments and retains complete body text and physical page checks. An explicit margin-comment HTML profile checks the intact authored note paragraph and whether its unique final token can be reached through user-scrollable viewports. The observer opens the actual delivered HTML in a separate offline, script-disabled browser context; hidden clipping cannot pass as scrolling. HTML coverage remains separate from PDF scores. All 129 earlier input hashes remain unchanged; reference registration and full-suite scoring remain pending.

`core-v28` adds an original three-level comment thread and a flat-note control, plus long-author and short-author header cases for [Docxodus #1227](https://github.com/JSv4/Docxodus/issues/1227). The nesting pair has identical comment bodies, authors and dates and differs only in parent links; the header pair differs only in author length. Their PDFs hide comments and retain body/page checks. The margin-profile HTML companion checks that every note marker renders at the declared 13.6px text size, using computed styles from all of its visible inline fragments and actual clipping geometry. The separate one-inch-margin header pair requires the unique author marker to retain its 12.24px header text size and remain fully contained in the column. Header dates, badges and links are also covered by the native browser regressions. All 131 earlier DOCX input hashes remain unchanged. New reference registration and full-suite scoring remain pending.

`core-v29` adds original modern-UTC and legacy-only timestamp cases, plus a margin-year case and an authored-year control for [Docxodus #1228](https://github.com/JSv4/Docxodus/issues/1228). The inline HTML companion checks the exact timestamp through the authored durable-ID graph. The margin-year case requires the generated visible year and its matching timestamp; the margin control checks that an authored year token remains readable. Endnote caption formatting is covered by the native regressions. PDF comments remain hidden, with ordinary body/page checks. All 135 earlier DOCX inputs are unchanged. These HTML checks complement the PDF evidence; they do not claim that hidden comments can be measured in the PDF. New reference registration and full-suite scoring remain pending.

`core-v30` adds an original paginated comment return link and an ordinary body-bookmark link control for [Docxodus #1229](https://github.com/JSv4/Docxodus/issues/1229). Their body content and PDF profile are the same; the reproduction carries a comment and checks both the delivered return `href` and its body's `[4]` target ID. The control checks its authored body-bookmark `href`. PDF evidence covers body text, fonts and physical pages; return navigation is measured in delivered HTML. Native browser tests additionally cover keyboard navigation, later pages, floating body frames, hidden/clipped/transparent and ambiguous targets. All 139 earlier DOCX hashes remain unchanged. New reference registration and full-suite scoring remain pending.

`core-v31` adds an original CSS child-selector repro and a descendant-selector control for
[Docxodus #1230](https://github.com/JSv4/Docxodus/issues/1230), bringing the suite to 143 cases.
The two DOCX packages are byte-identical. Their PDF profiles use no CSS override; their separate
HTML profiles apply equivalent 32px styles to a short margin-note marker. Unlike body text
frozen with print-precision scaling, the note retains its requested CSS size. The existing
computed-style observer requires every visible marker fragment to have that size. `additionalCss` is permitted only in HTML profiles,
forwarded only for HTML export, and bound to the HTML artifact contract. Reference PDF renderers
need no custom-CSS support. All 141 preceding DOCX hashes remain unchanged.

Older Node exports that reject `additionalCss` are unmeasured for these HTML checks. A controlled
before/after comparison may use an API-enabled baseline with only the core CSS serializer patch
reverted; this distinction must be recorded. The original native conversion API independently
reproduces the defect on unmodified main. New references and full-suite scoring remain pending.

`core-v34` adds `paragraph-contract-times-new-roman` for [bench #33](https://github.com/JSv4/docx-fidelity-bench/issues/33), bringing the suite to 150 cases. It differs from the original justified agreement only in its requested font family. Word Online substitutes Times New Roman when the original requests Liberation Serif; the explicit variant allows a comparison with the declared family. All 149 preceding DOCX hashes remain unchanged. Both cases retain their full token inventories and raster measurements; neither declares marker-position assertions. Times New Roman is separately provisioned for rendering. Word is used only to capture reference PDFs, and is not a harness or test dependency. The [Word capture and focused comparison](docs/results/paragraph-contract-word.md) retain font-version differences and the original ineligible capture. New full-suite reference registration and scoring remain pending.

`core-v41` adds eight final/original PDF views and four independent complex-field consolidation cases for #1206. The redline track checks field characters, cached results, bookmarks and reviewer attribution. PDF references recalculate body PAGE fields; Docxodus intentionally preserves their cached body text, so the two final views with an edited cache report a visible-token mismatch (7 versus 1). This difference remains measured, with no token exclusion or relaxed assertion. The other six views compare retained text and layout directly.

The [Markdown projection diagnostic](docs/results/markdown-shapes/README.md) checks exact public
`Project`/`ProjectAnchor` output for textboxes and content-control-wrapped table rows/cells.
Its fourteen original inputs and before/after screenshots are unweighted and separate from PDF/redline scores.
`projection-v2` adds four [raw-write tracking diagnostics](docs/results/raw-tracking/README.md)
for Docxodus #1625: insert/replace while recording and their explicit untracked controls.
Exact refusal results, complete package-part identity, history and saved-output schema are checked.
`projection-v3` adds seven [deleted-row reproducer/control pairs](docs/results/deleted-rows/README.md)
for Docxodus #1628, checking GFM headers/body, opaque dimensions, wrapped/merged rows,
wholly deleted tables and row-carried textboxes.
`projection-v4` adds two [tracked table-insertion pairs](docs/results/table-insert/README.md)
for Docxodus #1626: a table inserted while recording, before another table and at the end of
the body, each with an untracked control. Success, the public revision count, accept-all and
reject-all Markdown and history are checked.

## What is included

| Category | Cases |
| --- | --- |
| Columns | Continuous section, balanced ending, explicit column break |
| Paragraphs | Authored agreement, heading at page start, heading kept with following paragraph; empty and hidden-only header paragraphs; zero-width inline glyphs and overindented letter wrapping |
| Notes | Footnote placement, lower-Roman endnote placement |
| Tables | Nested table, inherited cell margins; early and page-boundary vertical merges with unmerged controls |
| Images | Square and tight wrapping around an authored diamond; absolute and zero-relative textbox dimensions; drawing-only textbox hosts |

Each fixture has its own hash, generator identity, rights record, complete visible token inventory, and optional placement assertions in [the manifest](fixtures/manifest.json). Regenerating the corpus must produce identical bytes. See [authorship and rights](RIGHTS.md).

## Score

At 96 DPI, without alignment or resizing, a page scores `100 × min(SSIM, ink F1)`. Ink F1 uses one-pixel tolerance. A case takes its worst page score and becomes **zero** on a mandatory failure. The suite averages each category's mean equally. Missing references or broken measurement infrastructure make the run **incomplete**, with no suite headline score. Known candidate conversion failures stay in the suite with zero scores.

The score is layout similarity, not a percentage of document correctness. Report coverage, mandatory pass rate, and close-match rate alongside it. Read [the exact scoring contract](docs/SCORING.md), or [the Word document](docs/SCORING.docx).

## Run

Python 3.11 or newer is sufficient for the harness and tests; there are no Python package dependencies. Provision LibreOffice, Poppler (`pdftoppm`, `pdftotext`, `pdffonts`), qpdf 11 or newer, fontconfig, Liberation Serif, Times New Roman, and Arial separately. Times New Roman is required by the agreement variant, and Arial by the native baseline controls; on Ubuntu the rendering workflow provisions it through `ttf-mscorefonts-installer` under the font package's own license (see [RIGHTS.md](RIGHTS.md)). Docxodus requires font directories without symlinks: CI removes the installer's filename aliases, while local runs can use regular-file copies of the declared fonts and point fontconfig at that directory. Font hashes must still match the reference contract. To run Docxodus, also provision Node.js 22.13 or newer, .NET 10, its `wasm-tools` workload, and Chromium's sandbox host prerequisites.

```sh
python3 -m unittest discover -s tests -v
python3 -m bench validate
python3 -m bench reference libreoffice --out references/lo-v1
```

Build a separately checked-out, clean Docxodus source tree at an exact full commit. No renderer code or renderer fixtures are copied into this repository. The CI checkout selects production source paths and excludes fixture directories.

```sh
python3 -m bench build-docxodus --source /path/to/Docxodus --commit FULL_COMMIT_SHA
export DOCXODUS_SOURCE_ROOT=/path/to/Docxodus
export DOCXODUS_EXPORT_MODULE=/path/to/Docxodus/npm-export/dist/index.js
python3 -m bench run --reference references/lo-v1/bundle.json \
  --adapter docxodus --candidate FULL_COMMIT_SHA --out runs/example --gate report
```

Open `runs/example/index.html`. In CI, the `reference_run` input reuses an earlier run's immutable reference bundle and its 100-point calibration instead of registering new captures, then runs `bench compare --tolerance 0` against that run's candidate result as report-only evidence. Fresh registrations change the bundle identity, which `compare` correctly refuses. The adapter uses `@docxodus/export`'s public PDF API, requires the source-bound build record, verifies input and output digests, retains the production report, uses configured fonts, and keeps Chromium's process sandbox. It never silently uses an unrecorded distribution directory. On a host without the required sandbox, the result is unmeasured, not a claimed rendering failure.

`BENCH_LIBREOFFICE` can select an explicit LibreOffice executable. All tool versions and binary hashes, font hashes, reference PDF hashes, profiles, metric version, and suite identity are recorded. Retain `bundle.json` and its PDFs together; comparisons against a different reference bundle are rejected. Reference regeneration can change PDF metadata and therefore creates a new bundle identity.

For the two legacy page-number cases, the unit-valued row-height cases and the boundary merge, [equivalent-control references](docs/REFERENCE_CONTROLS.md) register the paired complex decimal PAGE and whole-twip captures from PRs #7 and #12 in a distinct `libreoffice-equivalent-controls` track. The original candidate inputs, complete token inventories, and assertions are preserved; the source bundle and direct captures remain available in the evidence.

For an identical-engine calibration run, use `--adapter libreoffice --candidate YOUR_REFERENCE_BUILD`. The reports must reach 100 with mandatory checks passing before treating the measurement setup as established.

## Gates and records

`--gate report` exits zero only for a complete measured run; known renderer failures remain visible with zero scores. `--gate mandatory` also requires all mandatory checks. `--gate close` additionally requires SSIM ≥ 0.98 and ink F1 ≥ 0.95 on every page. An incomplete run exits 2 in every mode.

```sh
python3 -m bench compare runs/before/result.json runs/after/result.json --tolerance 0
python3 -m bench record-propose runs/example/result.json --out proposed-record.json
```

Regression comparison refuses changed references, fonts, measurement tools, suites, metrics, adapters, or candidate runtime. Candidate source commits may differ. Tolerances are explicit, use each metric's units, and require repeat-run calibration; no nonzero tolerance is supplied by default. A record proposal requires a complete run and current input/generator hashes. It never replaces an existing record. Review the visual evidence before adopting a proposal; CI does not refresh records.

## Add a case or adapter

Author a focused DOCX with original text and graphics, add a generator and rights record, declare all visible token counts and versioned assertions, and add its ID and primary category to a versioned suite. The runner discovers manifest records; no scoring change is needed to add a case. The current check registry supports `marker-region`, `same-page`, `non-overlapping-markers`, `marker-reference-position`, `color-geometry`, `color-reference-geometry` and `colored-rule-widths`; unknown types and versions are rejected. Region version 2 declares a 0.0001-point boundary tolerance for PDF coordinate serialization; version 1 retains exact boundaries. Reference-position checks compare a unique marker's page and top-left PDF position with its reference, within the declared tolerance in points. `non-overlapping-markers` version 1 names exactly two unique source tokens. Their extracted PDF word rectangles must have finite positive bounds on real pages, and must either occupy different pages or overlap by no more than the declared tolerance on at least one axis. The tolerance is limited to 0–0.5 pt to accommodate bounding-box rounding and adjacent-line font metrics. This checks selected word boxes, not full frame clearance or exact native wrapping; independent marker regions pin their pages and allowed positions. Missing or duplicated labels fail. New check implementations need positive and negative examples. The corpus generator is intentionally transparent and deterministic.

Adding or changing cases requires a new suite version and a like-for-like rerun of the prior suite for historical comparisons. New references are explicitly pending until registered. No case is dropped because a renderer fails it.

Adapters receive one JSON request on stdin and return one JSON response on stdout. See [the protocol](docs/ADAPTERS.md). Renderer diagnostics can explain a mismatch but cannot override PDF measurements. All generated reports stay outside the source tree; CI uploads them as downloadable artifacts.

`core-v32` adds a document-builder style-ID collision and a distinct-ID control for
[Docxodus #1186](https://github.com/JSv4/Docxodus/issues/1186). Each has two original source
documents and an independently authored composite reference. The candidate must build the pair
before PDF rendering; raster comparison measures the blue paragraph and larger red character
style while token inventories retain both sources. See the [preparation protocol](docs/ADAPTERS.md)
for the additional native build. All 143 previous PDF inputs remain unchanged. Reference
registration and full-suite scoring are pending.

## Redline track

The comparison track asks whether a redline is exactly reversible. Each of its 216 authored cases gives a candidate a document pair (or a base and two reviewers, or one document carrying tracked changes) and declares what accept-all and reject-all must produce. The benchmark accepts and rejects the candidate's output with its own revision engine, compared on a semantic view of text, field characters, bookmark and comment markers, note references and paragraph styles, and with LibreOffice's accept-all/reject-all through headless UNO, compared on text. It also checks that the package adds no Open XML SDK validation errors and satisfies declared structural assertions, such as unique style ids, valid paragraph ids, untouched unchanged text and a folded paragraph count. A case scores 100 only when everything holds. Every reproducer, for Docxodus issues #1165, #1166, #1167, #1170, #1174, #1175, #1176, #1183 and #1184 and for one bookmark-placement defect found while authoring the suite, has a control without the trigger, and an authored-redline calibration must score 100.

```sh
python3 -m bench redline build-validator --out /path/to/validator
python3 -m bench redline build-docxodus --source /path/to/Docxodus --commit FULL_COMMIT_SHA --out /path/to/adapter
python3 -m bench redline run --adapter docxodus --candidate FULL_COMMIT_SHA \
  --build /path/to/adapter --validator /path/to/validator --out runs/redline
```

Read [the redline scoring contract](docs/REDLINE.md) for the checks, the view, LibreOffice's limits and the eligibility rule.

`redline-v25` adds an independently authored regrouped-textbox marker-gap reproducer and a separate-carrier control for [Docxodus #1428](https://github.com/JSv4/Docxodus/issues/1428). Exact marker order and carrier subtree checks pin a defect already repaired by the carrier identity fix. The previous 214 cases and their package bytes remain unchanged.

`redline-v24` adds bookmark addition/removal and unchanged-bookmark controls for [Docxodus #1426](https://github.com/JSv4/Docxodus/issues/1426). Both reviewers edit one paragraph beside an unchanged tab and equation. Ordered markers and selective reviewer resolution must agree with independently authored documents. The previous 210 cases and their package bytes remain unchanged.

`redline-v23` adds an original shared VML textbox geometry reproducer and a body-edit control for [Docxodus #1425](https://github.com/JSv4/Docxodus/issues/1425). Metric contract 14 extends exact resolved subtree checks to `w:pict`, so a text-only match cannot hide changed widths or lost textbox bodies. [Focused evidence and previews](docs/results/textbox-geometry/README.md) record the independent main/candidate measurements. All 208 previous cases and their package bytes remain unchanged; no full-suite score is claimed.

`redline-v22` adds ten original atomic-source cases for [Docxodus #1421](https://github.com/JSv4/Docxodus/issues/1421), including true two-reviewer consolidation and paired controls. Metric contract 13 adds exact resolved equation/drawing assertions. [Focused results and labeled previews](docs/results/atomic-source/README.md) show all five reproducers failing on main and all ten cases passing on the candidate. This is not a complete 208-case suite score; the authored LibreOffice calibration supports 5 of the 20 views.

The registered `core-ci-v2` selection preserves the 12 exact input hashes from the original rendering CI oracle. Its declarations include the Word-adjudicated nested-table margin checks. The full 346-case corpus remains the default; unknown selections and missing or changed historical inputs are rejected. Use the same selection for reference creation and every compared run:

```bash
python3 -m bench reference libreoffice --suite core-ci-v2 --out references/ci
python3 -m bench run --suite core-ci-v2 --reference references/ci/bundle.json --adapter libreoffice --candidate reference-calibration --out runs/ci-calibration --gate close
```

## Word capture later

Use an authenticated Word export route to convert the exact registered inputs, preserve the original PDFs, and record input/PDF digests, provider, method, reported build (explicitly `null` if unavailable), platform, capture date, final/hidden review profile, approved artifact rights, and the exact font contract. Supply each PDF as `CASE_ID.pdf` and register the operator-reviewed capture:

```sh
python3 -m bench reference import --metadata capture.json \
  --pdf-dir /path/to/captured-pdfs --out references/word-v1
```

The metadata format is documented in [Word capture](docs/WORD_CAPTURE.md). Each Word track, including the provider-neutral `word` track, remains distinct from the LibreOffice tracks and from the others. A missing or ineligible capture blocks a complete Word suite score.

An immutable external capture pack can supply its own `--manifest` to both `reference import` and `run`; the authored default corpus stays unchanged. Reviewed Word font aliases require exact source and PDF font-program bindings, as described in [Word capture](docs/WORD_CAPTURE.md). Results record the reference provider separately from the renderer's current `default` layout profile, and comparisons across either identity are rejected. This records the one existing layout mode; it does not add renderer profile options.

`core-v33` adds grouped paragraph borders in headers, footers, footnotes and endnotes,
with matching unbordered controls for [Docxodus #1203](https://github.com/JSv4/Docxodus/issues/1203).
Each card includes two adjacent bordered paragraphs and an unbordered paragraph. The body card
is a control for the same grouping mechanism. All 145 earlier inputs are unchanged. Reference
registration and full-suite scoring are pending.

`core-v35` adds final and original PDF views of an edited hyperlink containing inline custom XML
for Docxodus #1188, plus plain-hyperlink controls. Each candidate must compare the original
source pair before export. `redline-v2` adds the same trigger/control to independent
accept/reject scoring. All preceding PDF and redline input bytes remain unchanged.

The [completed #1188 run](https://github.com/JSv4/docx-fidelity-bench/actions/runs/39155544679)
measures Docxodus `f4c0617`: all four new PDF views pass mandatory checks and score 99.648–99.654,
with calibration 100. Both new redline cases score 100 (original main: defect 0, control 100).
The archived run used the 153-case development registry before the Times New Roman case merged;
its full score is 87.216 with 143/153 mandatory passes. This branch retains that new font case
and all 150 preceding inputs unchanged, for 154 PDF cases. The four #1188 input pairs and
expected documents are byte-identical to the measured run; the archived score is not a full
154-case score. Candidate/reference screenshots for every new view are in the run's
`rendering-evidence` attachment.

`core-v37` adds ten final/original PDF views for one-sided comment wrappers (#1195) and reviewer-added comments (#1196), with five corresponding independent redline cases and controls. Candidate preparation invokes comparison or consolidation before production export. PDF comments are hidden, so PDFs measure body text/layout; the redline track independently checks comment range positions, references, definitions and reviewer revisions. All 154 preceding PDF inputs and 39 preceding redline input sets remain unchanged. New reference calibration and candidate scoring are pending.

`core-v38` adds eight final/original PDF views and four independent redline cases for #1197.
Invalid repeated references inside replaced content-control/custom-XML wrappers must resolve to one
comment, as in the valid-reference controls. PDF checks retain body content/layout; redline checks
verify exact comment definitions and anchors. All preceding packages remain byte-identical.

`core-v39` adds a keep-with-next heading followed by a splittable long paragraph and a keep-lines
control (#1182). Marker assertions require the heading and first body line together on the original
page for the reproducer, on the next page for the control, and retain every line of both documents.

`core-v40` adds an original exact-height header row whose hidden paragraphs cross the header band, plus a wider-band control for [Docxodus #1200](https://github.com/JSv4/Docxodus/issues/1200). The visible inventory is exact; bounded `clippedTokens` allow whole hidden words or their absence while rejecting partial glyph fragments. Metric contract 3 records this explicit rule. All 180 prior PDF inputs remain byte-identical. Full reference registration and scoring are pending.

`core-v79` adds four endnote classification cases for [Docxodus #1485](https://github.com/JSv4/Docxodus/issues/1485): positive-id continuation notices, both separators, and a cited ordinary note. Exact PDF token inventories detect any leaked reserved text or marker. Existing fixture bytes remain unchanged.

`core-v80` adds five logical-grid vertical-merge cases for [Docxodus #1489](https://github.com/JSv4/Docxodus/issues/1489), including aligned, shifted, multi-column and omitted-leading-column cases on either row. Delivered-HTML assertions independently require rowspan=2 for the merged label; PDF assertions pin the merged label and the starter-row control to their expected columns; scoring also checks all text and table appearance. Existing fixture bytes remain unchanged.

`core-v106` adds five original table-page-remainder cases for [Docxodus #1569](https://github.com/JSv4/Docxodus/issues/1569). Three reproducers fill the current page through row/cell splitting; explicit row keeps and an unsplittable-cell control move intact. Exact production main/fixed builds pass 2/5 and 5/5 independent PDF checks; all five LibreOffice references qualify. The 755 prior input bytes remain unchanged. See the [full-page diagnostic evidence](docs/results/table-page-remainder/README.md); no Word parity or full-suite score is claimed.

`core-v107` adds eight original literal-line-ending cases for the newline portion of [Docxodus #1564](https://github.com/JSv4/Docxodus/issues/1564). Exact production main/fixed builds pass 3/8 and 8/8 mandatory PDF checks in explicitly permissive previews; strict-font delivery is separately recorded as 4/8 and 6/8. All eight LibreOffice references qualify. The prior 760 inputs are unchanged. See [full-page diagnostic evidence](docs/results/literal-line-endings/README.md); character scaling and fitted text remain open.

`core-v108` adds two original 3,000/6,000-entry ledgers for the font-observation budget in [Docxodus #1558](https://github.com/JSv4/Docxodus/issues/1558). The larger baseline export fails after layout; the fixed production export delivers all 6,000 entries across 112 pages with strict font checks and one explicit observation warning. The smaller control stays at 56 pages. All labels are checked on every page, with complete reports and labeled previews in [the diagnostic evidence](docs/results/font-observation-budget/README.md). Column failures remain open.

`core-v110` adds eight original page-break/paragraph-line cases for [Docxodus #1570](https://github.com/JSv4/Docxodus/issues/1570), including three unchanged controls and explicit paragraph-mark flag settings. See the [native references and exact-production diagnostics](docs/results/page-break-paragraphs/README.md). The previous 776 inputs remain unchanged; no metric or tolerance changes.

`core-v118` adds six plain OMML equation cases and two prose controls for [Docxodus #1554](https://github.com/JSv4/Docxodus/issues/1554).
Exact MathML structure, selectable PDF notation, whole-formula page membership and required-font presence
are independent source obligations. Strict public delivery improves from 2/8 to 8/8; native equation
references remain ineligible because LibreOffice substitutes the requested math face. The 844 prior
inputs remain unchanged. See [labeled screenshots and retained evidence](docs/results/plain-math/README.md);
no Word typography or full-suite score is claimed.

`core-v148` adds four original collection-font inputs for [Docxodus #1573](https://github.com/JSv4/Docxodus/issues/1573):
TTC/OTC-only families paired with standalone-font controls. Three tiny MIT font
programs are authored from geometric chevrons using the Python standard library;
no installed font is copied. Provision `fixtures/collection-fonts` through a scoped
fontconfig configuration for reference and candidate runs. The prior 1,062 DOCX
inputs are unchanged. [Capture notes and labeled sheets](docs/results/font-collections/README.md)
retain exact font identities and separate collection support from the opt-in local index.
