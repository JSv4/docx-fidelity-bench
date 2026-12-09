"""Original packages and exact action expectations for the unweighted editor diagnostic."""
from pathlib import Path
import tempfile
from .common import ROOT, digest, read_json, write_json
from .fixtures import W, FONT, package, para, run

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
    registry = {'schema': 1, 'suite': 'editor-ui-v3', 'version': 3,
                'scope': 'Exact browser observations; no weighted PDF/redline fidelity score',
                'generatorSha256': digest(Path(__file__)), 'cases': cases}
    write_json(folder / 'manifest.json', registry)
    return registry


def validate(root=ROOT):
    root = Path(root)
    registry = read_json(root / 'fixtures/editor/manifest.json')
    if registry.get('schema') != 1 or registry.get('suite') != 'editor-ui-v3' or registry.get('version') != 3:
        raise ValueError('Unknown editor diagnostic contract')
    if registry.get('generatorSha256') != digest(Path(__file__)):
        raise ValueError('Editor generator changed without regeneration')
    cases = registry.get('cases')
    ids = [c['id'] for c in cases]
    if len(ids) != 26 or len(set(ids)) != len(ids):
        raise ValueError('Editor diagnostic requires all thirteen reproducer/control pairs')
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
