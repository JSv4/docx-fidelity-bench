"""Original packages and exact action expectations for the unweighted editor diagnostic."""
from pathlib import Path
import tempfile
from .common import ROOT, digest, read_json, write_json
from .fixtures import W, FONT, package, para, png, run

STAMP = 'w:author="Cedar" w:date="2026-01-01T00:00:00Z"'
EMPTY = (f'<w:moveFromRangeStart w:id="8" w:name="CedarLeftover" {STAMP}/><w:moveFromRangeEnd w:id="8"/>'
         f'<w:customXmlInsRangeStart w:id="9" {STAMP}/><w:customXmlInsRangeEnd w:id="9"/>')
INSERT = f'<w:ins w:id="11" {STAMP}>' + run('New ') + '</w:ins>'
# Docxodus #1886: fields whose code holds another field's result are shown as one non-editable unit (an "atom").
# Harbour text and field instructions authored for this diagnostic.
def _mark(kind):
    return f'<w:r><w:fldChar w:fldCharType="{kind}"/></w:r>'


def _code(text):
    return f'<w:r><w:instrText xml:space="preserve">{text}</w:instrText></w:r>'


def _field(code_runs, result_runs):
    return _mark('begin') + code_runs + _mark('separate') + result_runs + _mark('end')


CHART_URL = 'https://example.com/tides'
TIDE_LINK = _field(_code(' HYPERLINK "') + _field(_code(' MERGEFIELD Chart '), run(CHART_URL)) + _code('" '), run('tide table'))
BERTH_IF = _field(_code(' IF ') + _field(_code(' MERGEFIELD Vessel '), run('Kestrel')) + _code(' &lt;&gt; "" "moored" "adrift" '),
                  run('moored'))
LAMP_IF = _field(_code(' IF ') + _field(_code(' MERGEFIELD Lamp '), run('amber')) + _code(' = "" "dark" "lit" '), run('lit'))
LITERAL_IF = _field(_code(' IF "Kestrel" &lt;&gt; "" "moored" "adrift" '), run('moored'))
QUIET_IF = _field(_code(' IF ') + _field(_code(' MERGEFIELD Pennant '), run('blue')) + _code(' = "blue" "" "flag" '), '')
SHOWN_IF = _field(_code(' IF ') + _field(_code(' MERGEFIELD Pennant '), run('blue')) + _code(' = "none" "" "flag" '), run('flag'))
CODE = {'link': ' HYPERLINK " MERGEFIELD Chart " ', 'berth': ' IF  MERGEFIELD Vessel  <> "" "moored" "adrift" ',
        'lamp': ' IF  MERGEFIELD Lamp  = "" "dark" "lit" '}
ATOM_CASES = [
    # Text typed on both sides of a merge-built link before the caret leaves the paragraph keeps the field; the
    # control types on one side only.
    ('atom-edits', False, run('Check the ') + TIDE_LINK + run(' tonight'), {'typing': [['before', 'Check the ', 'harbour '], ['after', ' tonight', ',']]},
     {'text': 'Check the harbour ' + CHART_URL + 'tide table, tonight', 'shown': 'Check the harbour tide table, tonight',
      'fields': 2, 'code': CODE['link']}),
    ('atom-edits', True, run('Check the ') + TIDE_LINK + run(' tonight'), {'typing': [['after', ' tonight', ',']]},
     {'text': 'Check the ' + CHART_URL + 'tide table, tonight', 'shown': 'Check the tide table, tonight',
      'fields': 2, 'code': CODE['link']}),
    # Delete after ArrowRight over the first of three adjacent atoms, the last a merge-built link, takes only the
    # second; the control's run of atoms holds no link.
    ('atom-delete', False, run('Signal ') + BERTH_IF + LAMP_IF + TIDE_LINK + run(' ends'), {'caret': ['before', 'Signal ']},
     {'text': 'Signal Kestrelmoored' + CHART_URL + 'tide table ends', 'shown': 'Signal mooredtide table ends'}),
    ('atom-delete', True, run('Signal ') + BERTH_IF + LAMP_IF + BERTH_IF + run(' ends'), {'caret': ['before', 'Signal ']},
     {'text': 'Signal KestrelmooredKestrelmoored ends', 'shown': 'Signal mooredmoored ends'}),
    # Tab right after typing in a paragraph that shows nothing but a field goes at the caret; the control's field
    # shows a word, so the paragraph is not empty to the eye.
    ('tab-after-typing', False, QUIET_IF, {'typed': 'Aye'},
     {'text': 'blueAy\te', 'tabs': 1, 'shown': 'Ay\te', 'fields': 2}),
    ('tab-after-typing', True, SHOWN_IF, {'typed': 'Aye'},
     {'text': 'blueflagAy\te', 'tabs': 1, 'shown': 'flagAy\te', 'fields': 2}),
    # Copying a paragraph whose atom holds a merged value writes no hidden text into the clipboard HTML; the
    # control's field writes the same word as literal code, which is never counted as text.
    ('clipboard-html', False, run('Vessel ') + BERTH_IF + run(' at dusk'), {},
     {'text': 'Vessel Kestrelmoored at dusk', 'shown': 'Vessel moored at dusk', 'copied': 'Vessel moored at dusk', 'hidden': 'Kestrel'}),
    ('clipboard-html', True, run('Vessel ') + LITERAL_IF + run(' at dusk'), {},
     {'text': 'Vessel moored at dusk', 'shown': 'Vessel moored at dusk', 'copied': 'Vessel moored at dusk', 'hidden': 'Kestrel'}),
]
# Docxodus #1911, #1912, #1914 and #1916 (v3): Shift+Enter before a tracked deletion or a field atom, a list item's
# tracked deletion on the page, and rich text pasted into a paragraph that holds text. Harbour text authored here.
DUSK = f'<w:del w:id="21" {STAMP}><w:r><w:delText xml:space="preserve"> at dusk</w:delText></w:r></w:del>'
TIDE_IF = _field(_code(' IF ') + _field(_code(' MERGEFIELD Tide '), run('high')) + _code(' = "low" "wait" "ready" '), run('ready'))
TIDE_MERGE = _field(_code(' MERGEFIELD Tide '), run('ready'))
NUMBERING = (f'<w:numbering xmlns:w="{W}"><w:abstractNum w:abstractNumId="0"><w:lvl w:ilvl="0"><w:start w:val="1"/>'
             '<w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/><w:lvlJc w:val="left"/>'
             '<w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr></w:lvl></w:abstractNum>'
             '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>')
ITEM = '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>'
BERTHS = 'https://example.com/berths'
CLIPBOARD = {'text/plain': 'Kestrel at the east quay', 'text/html': f'<b>Kestrel</b> at the <a href="{BERTHS}">east quay</a>'}


def _chores(listed):
    # Two items of one list around a plain paragraph, so the second shows 2.; the control's last paragraph is plain.
    return (para(props=ITEM, runs=run('Moor the skiff')) + para(runs=run('Check the tide board.'))
            + para(props=ITEM if listed else '', runs=run('Stow the oars')))


LIST_GESTURE = {'track': True, 'caret': ['before', 'Stow the oars'], 'backspaces': 2, 'click': 'Check the tide board.',
                'item': 'Stow the oa'}
LIST_SAVED = ['Moor the skiff', 'Check the tide board.', 'Stow the oa[-rs-]']
EDIT_CASES = [
    # Shift+Enter and one typed character at the end of a paragraph's live text, just before a tracked deletion that
    # ends it, saves one break, then the character, then the deletion; the control's paragraph has no deletion.
    ('break-before-deletion', False, 1912, para(runs=run('Lamp lit') + DUSK), {'caret': ['before', 'Lamp lit'], 'typed': 'X'},
     {'text': 'Lamp lit\nX', 'shown': 'Lamp lit\nX', 'marked': ['Lamp lit\nX[- at dusk-]']}),
    ('break-before-deletion', True, 1912, para(runs=run('Lamp lit')), {'caret': ['before', 'Lamp lit'], 'typed': 'X'},
     {'text': 'Lamp lit\nX', 'shown': 'Lamp lit\nX', 'marked': ['Lamp lit\nX']}),
    # The same just before an atom that shows a word; the control's field is a plain merge field, not an atom.
    ('break-before-atom', False, 1914, para(runs=run('Pilot boat ') + TIDE_IF), {'caret': ['before', 'Pilot boat '], 'typed': 'X'},
     {'text': 'Pilot boat \nXhighready', 'shown': 'Pilot boat \nXready', 'fields': 2,
      'code': ' IF  MERGEFIELD Tide  = "low" "wait" "ready" '}),
    ('break-before-atom', True, 1914, para(runs=run('Pilot boat ') + TIDE_MERGE), {'caret': ['before', 'Pilot boat '], 'typed': 'X'},
     {'text': 'Pilot boat \nXready', 'shown': 'Pilot boat \nXready', 'fields': 1, 'code': ' MERGEFIELD Tide '}),
    # With tracking on, two Backspaces at the end of the second list item, then a click on the plain paragraph: once
    # focus leaves, the item shows the deleted letters as a deletion under its number; the control's paragraph is plain.
    ('list-deletion-shown', False, 1916, _chores(True), LIST_GESTURE, {'marked': LIST_SAVED, 'marker': '2.', 'pageDeleted': 'rs'}),
    ('list-deletion-shown', True, 1916, _chores(False), LIST_GESTURE, {'marked': LIST_SAVED, 'marker': None, 'pageDeleted': 'rs'}),
    # Ctrl+V of a bold word and a link into a paragraph that holds text keeps both and leaves the rest of the paragraph
    # as it was; the control pastes the same into an empty paragraph.
    ('paste-formatting', False, 1911, para(runs=run('Moor , then signal.')), {'caret': ['at', 'Moor '], 'clipboard': CLIPBOARD},
     {'text': 'Moor Kestrel at the east quay, then signal.', 'bold': ['Kestrel'], 'links': [['east quay', BERTHS]]}),
    ('paste-formatting', True, 1911, para(runs=''), {'caret': ['at', ''], 'clipboard': CLIPBOARD},
     {'text': 'Kestrel at the east quay', 'bold': ['Kestrel'], 'links': [['east quay', BERTHS]]}),
]
# Version 4: editor defects found beside Docxodus #1894 (#1906, #1907, #1898 and #1899). Lamp, flag and harbour text,
# field instructions and an 8 by 8 solid-colour PNG are authored here.
LAMP_PNG = png(8, 8, lambda x, y: (0xd0, 0x80, 0x20))
# The shared package's content types already give png its Default.
PICTURE_PARTS = {'relations_extra': [('rLamp', 'image', 'media/lamp.png')], 'extra_parts': {'word/media/lamp.png': LAMP_PNG}}
PICTURE = ('<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="228600" cy="228600"/>'
           '<wp:docPr id="1" name="Lamp" descr="Harbour lamp"/><a:graphic>'
           '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic><pic:nvPicPr>'
           '<pic:cNvPr id="1" name="lamp.png"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="rLamp"/>'
           '<a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/>'
           '<a:ext cx="228600" cy="228600"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>'
           '</a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')
PAGE_EMPTY = _field(_code(' PAGE '), '')
LITERAL_LINK = _field(_code(f' HYPERLINK "{CHART_URL}" '), run('tide table'))
# A merged address that is a script: the page shows the link with no target.
SCRIPT_LINK = _field(_code(' HYPERLINK "') + _field(_code(' MERGEFIELD Chart '), run('javascript:void(0)')) + _code('" '),
                     run('tide table'))
# A footnote citation, superscript as Word writes one, and a merge-built link whose display text is nothing but one.
CITATION = '<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteReference w:id="1"/></w:r>'
TAB = '<w:r><w:tab/></w:r>'
BERTH_URL = 'https://example.com/berths'
CITED_LINK = _field(_code(' HYPERLINK "') + _field(_code(' MERGEFIELD Berths '), run(BERTH_URL)) + _code('" '), CITATION)
BERTH_NOTE = ('footnote', 'Berths as posted at noon.')
# A word deleted under tracking; with revisions shown, the editor draws it struck through.
DELETED_EAST = f'<w:del w:id="21" {STAMP}><w:r><w:delText xml:space="preserve"> east</w:delText></w:r></w:del>'
# A body of more than a page that ends citing the footnote, and two notes of two paragraphs each: one whose first
# paragraph is taller than a page, so that the page view splits it wherever the citing line lands, and a short one it
# shows whole. (At a third of this length the page view moved the citing line to the next page and showed the note whole
# there.) Each case declares which layout it needs, and the diagnostic checks it before the key is pressed.
SPLIT_BODY = tuple(run(f'Berth {n} logged at noon.') for n in range(1, 35)) + (run('Harbour notes follow.') + CITATION,)
LONG_NOTE_TEXT = ' ' + ' '.join(f'Mooring line {n} checked.' for n in range(1, 301))
LONG_NOTE = para(runs='<w:r><w:footnoteRef/></w:r>' + run(LONG_NOTE_TEXT)) + para(runs=run('Tides as posted.'))
SHORT_NOTE = para(runs='<w:r><w:footnoteRef/></w:r>' + run(' Mooring lines checked.')) + para(runs=run('Tides as posted.'))
# Each v4 case is a gesture: its steps run in order, then the caret leaves the paragraph and the document is saved.
#   ['caret', 'before', text]   collapse at the end of the text node that ends with `text`
#   ['caret', 'after', text]    collapse at the start of the text node that starts with `text`
#   ['caret', 'in', text, n]    collapse n characters into `text`, in the text node that holds it
#   ['caret', 'end']            collapse at the end of the paragraph
#   ['caret', 'note-end', layout]  collapse at the end of the first paragraph the page view's note areas show (page
#                               view), once the layout is as declared: 'split', the paragraph continued in a later
#                               page's note area, or 'whole'; otherwise the case is not measured
#   ['press', key], ['type', text]   real keyboard input
# The caret steps act in the first paragraph; a case whose content is a tuple has one paragraph per item. A case citing
# the footnote may name the note's own paragraphs after its facts.
#   ['copy-from-label']         select from the page's own heading to the end of the paragraph and press Ctrl+C,
#                               recording the clipboard's own text/plain and text/html
GESTURE_CASES = [
    # #1906: Backspace just after an inline picture removes it from the saved document; the control's Backspace
    # comes one character later and takes only that character.
    ('picture-backspace', False, 'JSv4/Docxodus#1906', run('Lamp ') + PICTURE + run(' post'), 'flow',
     [['caret', 'after', ' post'], ['press', 'Backspace']], {'text': 'Lamp  post', 'sequence': 'Lamp  post'}),
    ('picture-backspace', True, 'JSv4/Docxodus#1906', run('Lamp ') + PICTURE + run('s post'), 'flow',
     [['caret', 'in', 's post', 1], ['press', 'Backspace']], {'text': 'Lamp  post', 'sequence': 'Lamp ￼ post'}),
    # #1907: text typed just after an inline picture is saved after it; the control types just before it.
    ('picture-typing', False, 'JSv4/Docxodus#1907', run('Lamp ') + PICTURE + run(' post'), 'flow',
     [['caret', 'after', ' post'], ['type', 'X']], {'text': 'Lamp X post', 'sequence': 'Lamp ￼X post'}),
    ('picture-typing', True, 'JSv4/Docxodus#1907', run('Lamp ') + PICTURE + run(' post'), 'flow',
     [['caret', 'before', 'Lamp '], ['type', 'X']], {'text': 'Lamp X post', 'sequence': 'Lamp X￼ post'}),
    # #1898: Shift+Enter just before a field that ends the paragraph and shows nothing is one line break; the
    # control's break comes inside the text, so the new line shows a word. (Shift+Enter just before a field atom that
    # shows text, or that has text after it, is Docxodus #1914, not pinned here.)
    ('break-before-field', False, 'JSv4/Docxodus#1898', run('Pennant ') + QUIET_IF, 'flow',
     [['caret', 'before', 'Pennant '], ['press', 'Shift+Enter']], {'text': 'Pennant \nblue', 'fields': 2}),
    ('break-before-field', True, 'JSv4/Docxodus#1898', run('Pennant ') + QUIET_IF, 'flow',
     [['caret', 'in', 'Pennant ', 3], ['press', 'Shift+Enter']], {'text': 'Pen\nnant blue', 'fields': 2}),
    # #1898: a space typed after a field at the end of a paragraph, with more text after it, is saved as a space, not
    # U+00A0; the control's paragraph ends in a word instead of a field.
    ('space-after-field', False, 'JSv4/Docxodus#1898', run('Flag ') + SHOWN_IF, 'flow',
     [['caret', 'end'], ['type', ' up']], {'text': 'Flag blueflag up', 'shown': 'Flag flag up', 'sequence': 'Flag ⟦flag⟧ up',
                                             'fields': 2}),
    ('space-after-field', True, 'JSv4/Docxodus#1898', run('Flag flag'), 'flow',
     [['caret', 'end'], ['type', ' up']], {'text': 'Flag flag up', 'shown': 'Flag flag up', 'sequence': 'Flag flag up',
                                             'fields': 0}),
    # #1898: in the page view, text typed just after a page field with an empty result is saved after it; the
    # control types just before it.
    ('empty-field-typing', False, 'JSv4/Docxodus#1898', run('Page ') + PAGE_EMPTY, 'page',
     [['caret', 'end'], ['type', 'X']], {'text': 'Page X', 'sequence': 'Page ⟦⟧X', 'fields': 1}),
    ('empty-field-typing', True, 'JSv4/Docxodus#1898', run('Page ') + PAGE_EMPTY, 'page',
     [['caret', 'before', 'Page '], ['type', 'X']], {'text': 'Page X', 'sequence': 'Page X⟦⟧', 'fields': 1}),
    # #1898: a copy the browser makes itself, of a selection from the page's heading into the paragraph, carries no
    # field's hidden text in its HTML; the control's field holds the word as literal code, which is never text.
    ('host-copy', False, 'JSv4/Docxodus#1898', run('Vessel ') + BERTH_IF + run(' at dusk'), 'flow', [['copy-from-label']],
     {'text': 'Vessel Kestrelmoored at dusk', 'shown': 'Vessel moored at dusk', 'hidden': 'Kestrel'}),
    ('host-copy', True, 'JSv4/Docxodus#1898', run('Vessel ') + LITERAL_IF + run(' at dusk'), 'flow', [['copy-from-label']],
     {'text': 'Vessel moored at dusk', 'shown': 'Vessel moored at dusk', 'hidden': 'Kestrel'}),
    # #1899: text typed inside a merge-built link's display text goes into it, the merged address kept in the code;
    # the control's link has a literal address.
    ('link-display-text', False, 'JSv4/Docxodus#1899', run('Check the ') + TIDE_LINK + run(' tonight'), 'flow',
     [['caret', 'in', 'tide table', 4], ['type', 's']],
     {'text': 'Check the ' + CHART_URL + 'tides table tonight', 'shown': 'Check the tides table tonight',
      'fields': 2, 'code': CODE['link']}),
    ('link-display-text', True, 'JSv4/Docxodus#1899', run('Check the ') + LITERAL_LINK + run(' tonight'), 'flow',
     [['caret', 'in', 'tide table', 4], ['type', 's']],
     {'text': 'Check the tides table tonight', 'shown': 'Check the tides table tonight',
      'fields': 1, 'code': f' HYPERLINK "{CHART_URL}" '}),
    # #1899 (follow-up to #1915): Backspace over all of the display text of a link to a merged script address takes the
    # field and its address; the control's merged address is a web address.
    ('script-link-display-text', False, 'JSv4/Docxodus#1899', run('Check the ') + SCRIPT_LINK + run(' tonight'), 'flow',
     [['caret', 'in', 'tide table', 10]] + [['press', 'Backspace']] * 10,
     {'text': 'Check the  tonight', 'shown': 'Check the  tonight', 'fields': 0}),
    ('script-link-display-text', True, 'JSv4/Docxodus#1899', run('Check the ') + TIDE_LINK + run(' tonight'), 'flow',
     [['caret', 'in', 'tide table', 10]] + [['press', 'Backspace']] * 10,
     {'text': 'Check the  tonight', 'shown': 'Check the  tonight', 'fields': 0}),
    # #1899 (follow-up to #1915): Backspace at the start of a link's display text, right after a link that shows only a
    # footnote citation, does nothing: the space before the cited link and the citation stay. The control has a space
    # between the two links, which Backspace takes.
    ('backspace-beside-citation', False, 'JSv4/Docxodus#1899', run('Moor at the ') + CITED_LINK + TIDE_LINK + run(' tonight'),
     'flow', [['caret', 'after', 'tide table'], ['press', 'Backspace']],
     {'text': 'Moor at the ' + BERTH_URL + CHART_URL + 'tide table tonight', 'shown': 'Moor at the tide table tonight',
      'fields': 4, 'notes': 1}),
    ('backspace-beside-citation', True, 'JSv4/Docxodus#1899',
     run('Moor at the ') + CITED_LINK + run(' ') + TIDE_LINK + run(' tonight'), 'flow',
     [['caret', 'after', 'tide table'], ['press', 'Backspace']],
     {'text': 'Moor at the ' + BERTH_URL + CHART_URL + 'tide table tonight', 'shown': 'Moor at the tide table tonight',
      'fields': 4, 'notes': 1}),
    # #1923 (review of the follow-up to #1915): Delete just before a footnote citation does nothing, as Docxodus decides
    # (Word deletes the citation, and its note with it), also where the editor would act past the citation: the tab after
    # it stays. The control has no citation, and Delete takes the tab.
    ('delete-before-citation-tab', False, 'JSv4/Docxodus#1923', run('Berth 4') + CITATION + TAB + run('high water 06:40'),
     'flow', [['caret', 'before', 'Berth 4'], ['press', 'Delete']],
     {'text': 'Berth 4\thigh water 06:40', 'tabs': 1, 'notes': 1}),
    ('delete-before-citation-tab', True, 'JSv4/Docxodus#1923', run('Berth 4') + TAB + run('high water 06:40'),
     'flow', [['caret', 'before', 'Berth 4'], ['press', 'Delete']],
     {'text': 'Berth 4high water 06:40', 'notes': 0}),
    # #1923: so does Delete just before a citation that ends a paragraph: the next paragraph stays apart. The control has
    # no citation, and Delete joins the two; only the paragraph count is checked, not the space Docxodus puts between
    # the joined texts.
    ('delete-before-citation-join', False, 'JSv4/Docxodus#1923', (run('Berth 4') + CITATION, run('High water 06:40')),
     'flow', [['caret', 'before', 'Berth 4'], ['press', 'Delete']],
     {'text': 'Berth 4High water 06:40', 'paragraphs': 2, 'notes': 1}),
    ('delete-before-citation-join', True, 'JSv4/Docxodus#1923', (run('Berth 4'), run('High water 06:40')),
     'flow', [['caret', 'before', 'Berth 4'], ['press', 'Delete']],
     {'paragraphs': 1, 'notes': 0}),
    # #1923 (round 4): with revisions shown, Backspace beside a deleted word steps over it to the letter before it, as in
    # Word, but not past a footnote citation, as Docxodus decides (Word deletes the citation): `Berth 4` and the citation
    # stay. The control has no citation, and Backspace takes the 4.
    ('backspace-over-deletion-to-citation', False, 'JSv4/Docxodus#1923',
     run('Berth 4') + CITATION + DELETED_EAST + run(' high water 06:40'), 'flow',
     [['caret', 'after', ' high water 06:40'], ['press', 'Backspace']], {'text': 'Berth 4 high water 06:40', 'notes': 1}),
    ('backspace-over-deletion-to-citation', True, 'JSv4/Docxodus#1923',
     run('Berth 4') + DELETED_EAST + run(' high water 06:40'), 'flow',
     [['caret', 'after', ' high water 06:40'], ['press', 'Backspace']], {'text': 'Berth  high water 06:40', 'notes': 0}),
    # #1923: in the page view, Delete at the end of the part of a long footnote paragraph that the page it starts on
    # shows, which is not the paragraph's end, does nothing, as Docxodus decides (Word deletes the next character): the
    # note keeps both of its paragraphs and its text. The control's note is short, its first paragraph shown whole, and
    # Delete at its end joins the second to it (the space Docxodus puts between them is not checked).
    ('delete-end-of-split-note-part', False, 'JSv4/Docxodus#1923', SPLIT_BODY, 'page',
     [['caret', 'note-end', 'split'], ['press', 'Delete']],
     {'notes': 1, 'paragraphs': 35, 'noteParagraphs': 2, 'noteText': LONG_NOTE_TEXT + '\nTides as posted.'}, LONG_NOTE),
    ('delete-end-of-split-note-part', True, 'JSv4/Docxodus#1923', SPLIT_BODY, 'page',
     [['caret', 'note-end', 'whole'], ['press', 'Delete']], {'notes': 1, 'paragraphs': 35, 'noteParagraphs': 1}, SHORT_NOTE),
]

# Docxodus #1924, #1925, #1926, #1927 and #1928 (v5): keys pressed in a note, beside a tracked deletion, a field atom
# or a note citation, and on a list item's number. Each case declares its `keys`: caret placements, a selection, key
# presses, typing and real clicks, in order; the caret then leaves the paragraph. Harbour text authored here.
def _cite(number):
    return f'<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteReference w:id="{number}"/></w:r>'


def _note(text):
    # A footnote as a word processor writes one: its reference mark, then a space, then the text.
    return para(runs='<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteRef/></w:r>' + run(' ' + text))


PIER = f'<w:del w:id="31" {STAMP}><w:r><w:delText xml:space="preserve"> at the pier</w:delText></w:r></w:del>'
QUAY_NOTE = {'body': para(runs=run('Gulls wheel over the quay at noon.') + _cite(1)),
             'footnote_list': [(1, _note('Terns circle the boom at dusk.'))]}


def _signals(listed):
    # A word holding a footnote citation, in a list item or a plain paragraph, then a paragraph with a later citation.
    return {'body': para(props=ITEM if listed else '', runs=run('Hoist the pen') + _cite(1) + run('nant at dawn'))
            + para(runs=run('Signal the pilot') + _cite(2) + run(' at dusk.')), 'numbering_xml': NUMBERING,
            'footnote_list': [(1, _note('Flown from the main mast.')), (2, _note('Two short blasts on the horn.'))]}


def _pilot(control, tail=''):
    # A paragraph that cites a note at its end, or right before `tail`; the control cites it two words earlier.
    words = run('Signal') + _cite(1) + run(' the pilot' + tail) if control else run('Signal the pilot') + _cite(1) + (run(tail) if tail else '')
    return {'body': para(runs=words) + para(runs=run('Hoist the pennant at dawn.')), 'footnote_list': [(1, _note('Flown from the main mast.'))]}


SAILS = {'body': para(props=ITEM, runs=run('Lower the sail')) + para(props=ITEM, runs=run('Coil the line')), 'numbering_xml': NUMBERING}
SIGNAL_KEYS = [['caret', 'at', 'nant'], ['press', 'Control+Backspace'], ['caret', 'before', ' at dusk.'], ['type', 'X']]
SIGNALS_SAVED = {'marked': ['Hoist the  at dawn', 'Signal the pilot at dusk.X'], 'notes': 2, 'citations': ['1', '2']}
KEY_CASES = [
    # Enter after a word in a footnote, whose text starts with the space after the note's number, splits the note there;
    # the control presses the same Enter in the body paragraph that cites it, whose text starts with a word.
    ('note-enter', False, 1925, QUAY_NOTE, [['caret', 'at', 'Terns circle the boom'], ['press', 'Enter']],
     {'marked': ['Gulls wheel over the quay at noon.'], 'notes': 1, 'noteParagraphs': 2,
      'noteText': ' Terns circle the boom\n at dusk.'}),
    ('note-enter', True, 1925, QUAY_NOTE, [['caret', 'at', 'Gulls wheel over the quay'], ['press', 'Enter']],
     {'marked': ['Gulls wheel over the quay', ' at noon.'], 'notes': 1, 'noteParagraphs': 1,
      'noteText': ' Terns circle the boom at dusk.'}),
    # With tracked changes shown, Enter just before a tracked deletion that ends the paragraph, then a typed character:
    # the character goes before the deletion, which the new paragraph starts with. The control presses End first, so
    # the caret is after the deletion and the character goes after it; which paragraph keeps the deletion is not
    # declared there (`flow` reads the order only, `shownParagraphs` the split without the deletion): Docxodus moves it
    # into the new paragraph; a word processor that inserts the paragraph mark at the caret leaves it in the first.
    ('enter-before-deletion', False, 1926, {'body': para(runs=run('Flag raised') + PIER)},
     [['caret', 'before', 'Flag raised'], ['press', 'Enter'], ['type', 'X']],
     {'text': 'Flag raisedX', 'paragraphs': 2, 'shownParagraphs': ['Flag raised', 'X'], 'marked': ['Flag raised', 'X[- at the pier-]'],
      'flow': 'Flag raisedX[- at the pier-]'}),
    ('enter-before-deletion', True, 1926, {'body': para(runs=run('Flag raised') + PIER)},
     [['caret', 'before', 'Flag raised'], ['press', 'End'], ['press', 'Enter'], ['type', 'X']],
     {'text': 'Flag raisedX', 'paragraphs': 2, 'shownParagraphs': ['Flag raised', 'X'], 'flow': 'Flag raised[- at the pier-]X'}),
    # Ctrl+B with a collapsed caret after a word, then a typed character: it goes where the caret was. The control
    # selects a word first, which the character replaces.
    ('bold-collapsed-caret', False, 1927, {'body': para(runs=run('Hull painted green'))},
     [['caret', 'at', 'Hull'], ['press', 'Control+b'], ['type', 'X']], {'text': 'HullX painted green'}),
    ('bold-collapsed-caret', True, 1927, {'body': para(runs=run('Hull painted green'))},
     [['select', 'painted'], ['press', 'Control+b'], ['type', 'X']], {'text': 'Hull X green', 'bold': ['X']}),
    # Tab just before an atom (an IF whose code holds a merge field's result), then a typed character: the tab, then
    # the character, then the field. The control's paragraph has the field's word as plain text.
    ('tab-before-atom', False, 1928, {'body': para(runs=run('Halyard ') + TIDE_IF)},
     [['caret', 'at', 'Halyard '], ['press', 'Tab'], ['type', 'X']],
     {'text': 'Halyard \tXhighready', 'tabs': 1, 'shown': 'Halyard \tXready', 'fields': 2,
      'code': ' IF  MERGEFIELD Tide  = "low" "wait" "ready" '}),
    ('tab-before-atom', True, 1928, {'body': para(runs=run('Halyard ') + run('ready'))},
     [['caret', 'at', 'Halyard '], ['press', 'Tab'], ['type', 'X']],
     {'text': 'Halyard \tXready', 'tabs': 1, 'shown': 'Halyard \tXready', 'fields': 0, 'code': ''}),
    # A real click on the second list item's number, then a typed character: it goes at the start of the item's text.
    # The control clicks the left edge of the item's first letter.
    ('list-number-click', False, 1928, SAILS, [['caret', 'at', 'Lower the sail'], ['click', 'number', 'Coil the line'], ['type', 'X']],
     {'marked': ['Lower the sail', 'XCoil the line']}),
    ('list-number-click', True, 1928, SAILS, [['caret', 'at', 'Lower the sail'], ['click', 'start', 'Coil the line'], ['type', 'X']],
     {'marked': ['Lower the sail', 'XCoil the line']}),
    # Ctrl+Backspace after a word holding a footnote citation, in a list item, then a typed character at the end of the
    # next paragraph, after its citation: once focus has left, the page still shows both citations, numbered 1 and 2.
    # The control's first paragraph is not a list item.
    ('list-citation-delete', False, 1924, _signals(True), SIGNAL_KEYS, SIGNALS_SAVED),
    ('list-citation-delete', True, 1924, _signals(False), SIGNAL_KEYS, SIGNALS_SAVED),
]
# Docxodus #1958 (v6): text beside a note citation is replaced, and the citation stays in its place, in `cited` a ^. The
# new text is not raised as the citation is, and nothing else is left behind (`marked`) or lost from the note. From
# the end of a paragraph that a citation ends to a word of the next one, Enter and a typed character; and a character
# typed at the paragraph's end after the words that followed the citation were deleted and the caret went elsewhere.
PILOT_END = [['caret', 'at', 'Signal'], ['press', 'End']]
NOTE_KEPT = {'notes': 1, 'noteText': ' Flown from the main mast.'}
for _control in (False, True):
    _first = 'Signal^ the pilot' if _control else 'Signal the pilot^'
    KEY_CASES += [
        ('enter-over-text-after-citation', _control, 1958, _pilot(_control), PILOT_END + [['extend', 'Hoist the '], ['press', 'Enter']],
         {'cited': [_first, 'pennant at dawn.'], 'marked': ['Signal the pilot', 'pennant at dawn.'], **NOTE_KEPT}),
        ('type-over-text-after-citation', _control, 1958, _pilot(_control), PILOT_END + [['extend', 'Hoist the '], ['type', 'X']],
         {'cited': [_first + 'Xpennant at dawn.'], 'marked': ['Signal the pilotXpennant at dawn.'], **NOTE_KEPT}),
        ('type-after-deletion-after-citation', _control, 1958, _pilot(_control, ' at dusk.'),
         [['select', ' at dusk.'], ['press', 'Delete'], ['caret', 'at', 'Hoist'], *PILOT_END, ['type', 'X']],
         {'cited': [_first + 'X', 'Hoist the pennant at dawn.'], 'marked': ['Signal the pilotX', 'Hoist the pennant at dawn.'], **NOTE_KEPT}),
    ]
# Docxodus #2004 (v7): a word selected within one paragraph, then Enter and a typed character. The word is deleted and the
# paragraph splits there, so the character starts the new one. The control presses Delete first, so Enter has no selection.
for _control in (False, True):
    KEY_CASES.append(('enter-over-word', _control, 2004, {'body': para(runs=run('Hoist the pennant at dawn.'))},
                      [['select', 'pennant'], *([['press', 'Delete']] if _control else []), ['press', 'Enter'], ['type', 'X']],
                      {'marked': ['Hoist the ', 'X at dawn.'], 'paragraphs': 2}))
# Docxodus #2037 (v8): the first of two equal words beside each other, which alone is bold, is selected and deleted. The
# texts before and after do not say which word went, but the bold does: none may be left. In the control the words differ.
for _control in (False, True):
    _word = 'new ' if _control else 'red '
    KEY_CASES.append(('delete-first-equal-word', _control, 2037,
                      {'body': para(runs=run('Hoist the ') + run(_word, '<w:b/>') + run('red pennant.'))},
                      [['select', _word], ['press', 'Delete']], {'marked': ['Hoist the red pennant.'], 'bold': []}))
STYLES = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
          f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="22"/>'
          '</w:rPr></w:rPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal">'
          '<w:name w:val="Normal"/></w:style></w:styles>')


def generate(root=ROOT):
    root = Path(root)
    folder = root / 'fixtures/editor'
    folder.mkdir(parents=True, exist_ok=True)
    cases = []
    for action in ('review-count', 'revision-target', 'caret', 'copy', 'copy-classes'):
        for control in (False, True):
            cid = action + ('-control' if control else '')
            expected = {'text': 'Cedar clause', 'tabs': 0, 'insertions': 0, 'rangeMarkers': 0}
            if action == 'review-count':
                content = (INSERT if control else EMPTY) + run('Cedar clause')
                expected.update(text=('New ' if control else '') + 'Cedar clause',
                                insertions=int(control), rangeMarkers=0 if control else 4,
                                badge='1 change' if control else 'No tracked changes')
            elif action == 'revision-target':
                content = ('' if control else EMPTY) + INSERT + run('Cedar clause')
                expected.update(text='New Cedar clause', rangeMarkers=0 if control else 4)
            else:
                native = ' ' if control else '\t'
                content = '<w:r><w:rPr>' + ('<w:b/><w:i/>' if action == 'copy-classes' else '') + '</w:rPr>'
                content += '<w:t>1.2</w:t>' + ('<w:t xml:space="preserve"> </w:t>' if control else '<w:tab/>')
                content += '<w:t>Cedar</w:t></w:r>'
                expected.update(text='1.2' + native + ('XCedar' if action == 'caret' else 'Cedar'), tabs=int(not control))
            path = folder / (cid + '.docx')
            package(path, para(runs=content), styles_xml=STYLES)
            cases.append({'id': cid, 'input': path.relative_to(root).as_posix(), 'sha256': digest(path),
                          'action': action, 'control': control, 'expected': expected,
                          'rights': {'author': 'John Scrudato IV', 'license': 'MIT',
                                     'origin': 'Original literal OOXML and Cedar text authored for this diagnostic',
                                     'assets': 'No imported document, font program, image, or external resource'}})
    for action, control, content, gesture, facts in ATOM_CASES:
        cid = action + ('-control' if control else '')
        path = folder / (cid + '.docx')
        package(path, para(runs=content), styles_xml=STYLES)
        expected = {'tabs': 0, 'insertions': 0, 'rangeMarkers': 0, **facts}
        cases.append({'id': cid, 'input': path.relative_to(root).as_posix(), 'sha256': digest(path),
                      'action': action, 'control': control, **gesture, 'expected': expected, 'issue': 'JSv4/Docxodus#1886',
                      'rights': {'author': 'John Scrudato IV', 'license': 'MIT',
                                 'origin': 'Original literal OOXML, field instructions and harbour text authored for this diagnostic',
                                 'assets': 'No imported document, font program, image, or external resource'}})
    for action, control, issue, body, gesture, facts in EDIT_CASES:
        cid = action + ('-control' if control else '')
        path = folder / (cid + '.docx')
        package(path, body, styles_xml=STYLES, numbering_xml=NUMBERING if action == 'list-deletion-shown' else None)
        expected = {'tabs': 0, 'insertions': 0, 'rangeMarkers': 0, **facts}
        cases.append({'id': cid, 'input': path.relative_to(root).as_posix(), 'sha256': digest(path),
                      'action': action, 'control': control, **gesture, 'expected': expected, 'issue': f'JSv4/Docxodus#{issue}',
                      'rights': {'author': 'John Scrudato IV', 'license': 'MIT',
                                 'origin': 'Original literal OOXML, field instructions, list numbering, clipboard markup '
                                           'and harbour text authored for this diagnostic',
                                 'assets': 'No imported document, font program, image, or external resource'}})
    for action, control, issue, content, view, steps, facts, *note in GESTURE_CASES:
        cid = action + ('-control' if control else '')
        path = folder / (cid + '.docx')
        paragraphs = content if isinstance(content, tuple) else (content,)
        picture = any(PICTURE in runs for runs in paragraphs)
        package(path, ''.join(para(runs=runs) for runs in paragraphs), styles_xml=STYLES, **(PICTURE_PARTS if picture else {}),
                **({'notes': BERTH_NOTE, 'notes_xml': note[0] if note else None}
                   if any('footnoteReference' in runs for runs in paragraphs) else {}))
        cases.append({'id': cid, 'input': path.relative_to(root).as_posix(), 'sha256': digest(path),
                      'action': 'gesture', 'pair': action, 'control': control, 'view': view, 'steps': steps,
                      'expected': {'tabs': 0, 'insertions': 0, 'rangeMarkers': 0, **facts}, 'issue': issue,
                      'rights': {'author': 'John Scrudato IV', 'license': 'MIT',
                                 'origin': 'Original literal OOXML, field instructions and harbour text authored for this diagnostic',
                                 'assets': ('An 8 by 8 solid-colour PNG generated here; no imported document, font program or '
                                            'external resource') if picture else
                                           'No imported document, font program, image, or external resource'}})
    for action, control, issue, document, keys, facts in KEY_CASES:
        # The citation pair runs with tracked changes hidden, the editor's default: with them shown, a list item is drawn
        # again from the session after every commit, which puts the citation back on the page.
        view = {'revisions': 'hidden'} if action == 'list-citation-delete' else {}
        cid = action + ('-control' if control else '')
        path = folder / (cid + '.docx')
        package(path, styles_xml=STYLES, **document)
        expected = {'tabs': 0, 'insertions': 0, 'rangeMarkers': 0, **facts}
        cases.append({'id': cid, 'input': path.relative_to(root).as_posix(), 'sha256': digest(path),
                      'action': action, 'control': control, 'keys': keys, **view, 'expected': expected, 'issue': f'JSv4/Docxodus#{issue}',
                      'rights': {'author': 'John Scrudato IV', 'license': 'MIT',
                                 'origin': 'Original literal OOXML, footnotes, field instructions, list numbering and harbour text '
                                           'authored for this diagnostic',
                                 'assets': 'No imported document, font program, image, or external resource'}})
    registry = {'schema': 1, 'suite': 'editor-ui-v8', 'version': 8,
                'scope': 'Exact browser observations; no weighted PDF/redline fidelity score',
                'generatorSha256': digest(Path(__file__)), 'cases': cases}
    write_json(folder / 'manifest.json', registry)
    return registry


def validate(root=ROOT):
    root = Path(root)
    registry = read_json(root / 'fixtures/editor/manifest.json')
    if registry.get('schema') != 1 or registry.get('suite') != 'editor-ui-v8' or registry.get('version') != 8:
        raise ValueError('Unknown editor diagnostic contract')
    if registry.get('generatorSha256') != digest(Path(__file__)):
        raise ValueError('Editor generator changed without regeneration')
    cases = registry.get('cases')
    ids = [c['id'] for c in cases]
    if len(ids) != 74 or len(set(ids)) != len(ids):
        raise ValueError('Editor diagnostic requires all thirty-seven reproducer/control pairs')
    for case in cases:
        if case['input'] != f"fixtures/editor/{case['id']}.docx" or digest(root / case['input']) != case['sha256']:
            raise ValueError('Editor input missing or changed: ' + case['id'])
        if case['rights']['author'] != 'John Scrudato IV' or case['rights']['license'] != 'MIT':
            raise ValueError('Missing original editor input rights')
    with tempfile.TemporaryDirectory() as temp:
        if generate(Path(temp)) != registry:
            raise ValueError('Editor declarations differ from their versioned original generator')
    return registry


if __name__ == '__main__':
    generate()
