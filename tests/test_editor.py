import tempfile
import unittest
from pathlib import Path
from bench import editor, editor_fixtures
from bench.common import read_json, write_json
from bench.fixtures import package, para
from zipfile import ZipFile


def document(case):
    with ZipFile(editor_fixtures.ROOT / case['input']) as archive:
        return archive.read('word/document.xml').decode()


def undispatched(adapter, registry):
    """The registry's actions the adapter has no branch for. `review-count` reads only the badge every case reads; the
    copy actions share a `startsWith('copy')` branch; a page-view case needs the `?paginated=1` load."""
    def dispatched(action):
        return (action == 'review-count' or f"item.action === '{action}'" in adapter
                or (action.startswith('copy') and "item.action.startsWith('copy')" in adapter))
    missing = sorted({c['action'] for c in registry['cases'] if not dispatched(c['action'])})
    if any(c.get('view') == 'page' for c in registry['cases']) and "item.view === 'page' ? '/?paginated=1'" not in adapter:
        missing.append('view: page')
    return missing


class EditorDiagnosticContractTests(unittest.TestCase):
    def test_original_packages_and_exact_expectations_regenerate(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            declared = editor_fixtures.generate(root)
            self.assertEqual(declared, editor_fixtures.validate(root))
            self.assertEqual(37, sum(c['control'] for c in declared['cases']))
            first = read_json(root / 'fixtures/editor/manifest.json')
            first['cases'][0]['expected']['badge'] = '2 changes'
            write_json(root / 'fixtures/editor/manifest.json', first)
            with self.assertRaisesRegex(ValueError, 'declarations differ'):
                editor_fixtures.validate(root)

    def test_the_adapter_dispatches_every_declared_action(self):
        # A merge or edit that drops a branch is otherwise found only after a browser run, and a dropped gesture leaves
        # some reproducers' inputs, saved unedited, exactly what they expect.
        adapter = (editor_fixtures.ROOT / 'adapters/editor-diagnostic.mjs').read_text()
        registry = read_json(editor_fixtures.ROOT / 'fixtures/editor/manifest.json')
        self.assertEqual([], undispatched(adapter, registry))
        self.assertEqual(['gesture'], undispatched(adapter.replace("item.action === 'gesture'", 'false'), registry))
        self.assertEqual(['view: page'], undispatched(adapter.replace("item.view === 'page'", 'false'), registry))

    def test_input_mutation_cannot_be_selected_away(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            registry = editor_fixtures.generate(root)
            (root / registry['cases'][-1]['input']).write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'input missing or changed'):
                editor_fixtures.validate(root)

    def test_literal_tab_text_does_not_satisfy_native_tab_expectation(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'literal.docx'
            package(path, para(runs='<w:r><w:t>1.2\tCedar</w:t></w:r>'), styles_xml=editor_fixtures.STYLES)
            facts = editor.package_facts(path)
            case = {'action': 'copy', 'expected': {'text': '1.2\tCedar', 'tabs': 1, 'insertions': 0, 'rangeMarkers': 0}}
            observed = {'copiedPlain': '1.2\tCedar', 'pageErrors': []}
            result = editor.checks(case, observed, facts, [])
            self.assertTrue(next(c for c in result if c['name'] == 'text')['passed'])
            self.assertFalse(next(c for c in result if c['name'] == 'tabs')['passed'])

    def test_rich_clipboard_requires_full_text_and_full_formatting(self):
        case = {'action': 'copy-classes', 'expected': {'text': '1.2\tCedar', 'tabs': 1, 'insertions': 0, 'rangeMarkers': 0}}
        facts = dict(case['expected'])
        observed = {'copiedPlain': case['expected']['text'], 'richText': '1.2',
                    'richFormatted': True, 'pageErrors': []}
        partial = editor.checks(case, observed, facts, [])
        self.assertFalse(next(c for c in partial if c['name'] == 'native-rich-text')['passed'])
        observed.update(richText=case['expected']['text'], richFormatted=False)
        unformatted = editor.checks(case, observed, facts, [])
        self.assertFalse(next(c for c in unformatted if c['name'] == 'native-rich-paste')['passed'])

    def test_empty_revision_carrier_is_still_unresolved(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'revision.docx'
            package(path, para(runs=f'<w:ins w:id="11" {editor_fixtures.STAMP}/><w:r><w:t>New Cedar clause</w:t></w:r>'),
                    styles_xml=editor_fixtures.STYLES)
            facts = editor.package_facts(path)
            case = {'action': 'revision-target', 'expected': {'text': 'New Cedar clause', 'tabs': 0, 'insertions': 0, 'rangeMarkers': 0}}
            checks = editor.checks(case, {'pageErrors': []}, facts, [])
            self.assertFalse(next(c for c in checks if c['name'] == 'insertions')['passed'])

    def test_shown_text_hides_field_code_that_the_saved_text_still_holds(self):
        # The fixed shape keeps the merge-built link; the regressed shape writes its hidden address as plain text
        # before an emptied field. Both save the same w:t text, one field pair and the same code; only what a
        # reader sees tells them apart.
        lead, link = editor_fixtures.run('Check the harbour '), editor_fixtures.TIDE_LINK
        emptied = link.replace(editor_fixtures.run(editor_fixtures.CHART_URL), '').replace(editor_fixtures.run('tide table'), '')
        case = next(c for c in editor_fixtures.validate()['cases'] if c['id'] == 'atom-edits')
        with tempfile.TemporaryDirectory() as folder:
            kept, lost = Path(folder) / 'kept.docx', Path(folder) / 'lost.docx'
            package(kept, para(runs=lead + link + editor_fixtures.run(', tonight')), styles_xml=editor_fixtures.STYLES)
            package(lost, para(runs=editor_fixtures.run('Check the harbour ' + editor_fixtures.CHART_URL + 'tide table,')
                               + emptied + editor_fixtures.run(' tonight')), styles_xml=editor_fixtures.STYLES)
            for path, passed in ((kept, True), (lost, False)):
                checks = {c['name']: c['passed'] for c in editor.checks(case, {'pageErrors': []}, editor.package_facts(path), [])}
                self.assertEqual(checks['shown'], passed)
                self.assertTrue(checks['text'] and checks['fields'] and checks['code'])

    def test_fields_and_code_reject_a_flattened_or_rewritten_field(self):
        # The link flattened to the text it shows reads alike but holds no field and no code; a rewritten
        # instruction keeps both field pairs but not their code.
        case = next(c for c in editor_fixtures.validate()['cases'] if c['id'] == 'atom-edits')
        lead, tail = editor_fixtures.run('Check the harbour '), editor_fixtures.run(', tonight')
        renamed = editor_fixtures.TIDE_LINK.replace(' MERGEFIELD Chart ', ' MERGEFIELD Atlas ')
        with tempfile.TemporaryDirectory() as folder:
            flat, rewritten = Path(folder) / 'flat.docx', Path(folder) / 'rewritten.docx'
            package(flat, para(runs=lead + editor_fixtures.run('tide table') + tail), styles_xml=editor_fixtures.STYLES)
            package(rewritten, para(runs=lead + renamed + tail), styles_xml=editor_fixtures.STYLES)
            def outcome(path):
                return {c['name']: c['passed'] for c in editor.checks(case, {'pageErrors': []}, editor.package_facts(path), [])}
            self.assertEqual({k: outcome(flat)[k] for k in ('shown', 'fields', 'code')}, {'shown': True, 'fields': False, 'code': False})
            self.assertEqual({k: outcome(rewritten)[k] for k in ('shown', 'fields', 'code')}, {'shown': True, 'fields': True, 'code': False})

    def test_shown_text_reads_runs_only_and_skips_hidden_and_deleted_content(self):
        # A tab stop is a paragraph property, not a tab; a run with direct w:vanish shows nothing; a deleted field is
        # neither shown nor counted.
        stop = '<w:tabs><w:tab w:val="left" w:pos="720"/></w:tabs>'
        deleted = ('<w:del w:id="5" w:author="Cedar" w:date="2026-01-01T00:00:00Z">'
                   + editor_fixtures.LITERAL_IF.replace('<w:instrText', '<w:delInstrText').replace('</w:instrText>', '</w:delInstrText>')
                   .replace('<w:t xml:space="preserve">', '<w:delText xml:space="preserve">').replace('</w:t>', '</w:delText>') + '</w:del>')
        runs = (editor_fixtures.run('Quay') + '<w:r><w:rPr><w:vanish/></w:rPr><w:t>Kestrel</w:t></w:r>' + deleted
                + editor_fixtures.run('side') + editor_fixtures.BERTH_IF)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'shown.docx'
            package(path, para(props=stop, runs=runs), styles_xml=editor_fixtures.STYLES)
            facts = editor.package_facts(path)
        self.assertEqual((facts['shown'], facts['fields'], facts['code']),
                         ('Quaysidemoored', 2, ' IF  MERGEFIELD Vessel  <> "" "moored" "adrift" '))

    def test_clipboard_html_must_exist_and_hold_no_hidden_text(self):
        case = {'action': 'clipboard-html', 'expected': {'text': 'Vessel moored at dusk', 'tabs': 0, 'insertions': 0,
                                                         'rangeMarkers': 0, 'copied': 'Vessel moored at dusk', 'hidden': 'Kestrel'}}
        facts = dict(case['expected'])
        def passed(html):
            observed = {'clipboardPlain': 'Vessel moored at dusk', 'clipboardHtml': html, 'pageErrors': []}
            return next(c for c in editor.checks(case, observed, facts, []) if c['name'] == 'clipboard-html-hidden-text')['passed']
        self.assertTrue(passed('<span>Vessel moored at dusk</span>'))
        self.assertFalse(passed('<span data-field-cached="Kestrelmoored">moored</span>'))
        self.assertFalse(passed(None))
        self.assertFalse(passed(''))

    def test_clipboard_plain_text_must_be_what_the_paragraph_shows(self):
        case = {'action': 'clipboard-html', 'expected': {'copied': 'Vessel moored at dusk', 'hidden': 'Kestrel'}}
        def passed(plain):
            observed = {'clipboardPlain': plain, 'clipboardHtml': '<span>Vessel moored at dusk</span>', 'pageErrors': []}
            return next(c for c in editor.checks(case, observed, {}, []) if c['name'] == 'clipboard-plain')['passed']
        self.assertTrue(passed('Vessel moored at dusk'))
        self.assertFalse(passed('Vessel Kestrelmoored at dusk'))
        self.assertFalse(passed(None))

    def _saved(self, case_id, runs, props='', relations=(), observed=None):
        case = next(c for c in editor_fixtures.validate()['cases'] if c['id'] == case_id)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'saved.docx'
            package(path, para(props=props, runs=runs), styles_xml=editor_fixtures.STYLES, relations_extra=relations)
            facts = editor.package_facts(path)
        checks = editor.checks(case, {'pageErrors': [], **(observed or {})}, facts, [])
        return facts, {c['name']: c['passed'] for c in checks}

    def test_marked_text_keeps_the_deletion_after_one_break_and_the_typed_text(self):
        # Two breaks, or the typed text moved past the deletion, fail; the second still shows what the fixed shape shows.
        lead, typed = editor_fixtures.run('Lamp lit'), '<w:r><w:br/><w:t>X</w:t></w:r>'
        fixed = self._saved('break-before-deletion', lead + typed + editor_fixtures.DUSK)[1]
        doubled = self._saved('break-before-deletion', lead + '<w:r><w:br/><w:t>X</w:t><w:br/></w:r>' + editor_fixtures.DUSK)[1]
        moved = self._saved('break-before-deletion', lead + '<w:r><w:br/></w:r>' + editor_fixtures.DUSK + editor_fixtures.run('X'))[1]
        self.assertTrue(all(fixed.values()))
        self.assertEqual((doubled['text'], doubled['shown'], doubled['marked']), (False, False, False))
        self.assertEqual((moved['text'], moved['shown'], moved['marked']), (True, True, False))

    def test_marked_text_joins_adjacent_marks_and_ignores_paragraph_mark_revisions(self):
        # Two deletions side by side read as one; a deleted paragraph mark and a field's code are not text; insertions
        # and tabs are.
        stamp = editor_fixtures.STAMP
        mark = f'<w:rPr><w:del w:id="3" {stamp}/></w:rPr>'
        runs = (editor_fixtures.run('Stow the oa') + f'<w:del w:id="4" {stamp}><w:r><w:delText>r</w:delText></w:r></w:del>'
                + f'<w:del w:id="5" {stamp}><w:r><w:delText>s</w:delText></w:r></w:del>'
                + f'<w:ins w:id="6" {stamp}><w:r><w:tab/><w:t>aft</w:t></w:r></w:ins>' + editor_fixtures.TIDE_IF)
        facts = self._saved('list-deletion-shown-control', runs, props=mark)[0]
        self.assertEqual(facts['marked'], ['Stow the oa[-rs-][+\taft+]ready'])

    def test_marked_text_holds_one_entry_per_paragraph(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'saved.docx'
            package(path, para('Moor the skiff') + para(runs='') + para('Check the tide board.'), styles_xml=editor_fixtures.STYLES)
            self.assertEqual(editor.package_facts(path)['marked'], ['Moor the skiff', '', 'Check the tide board.'])

    def test_pasted_bold_and_link_must_survive_without_spreading(self):
        # Plain pasted text reads alike but holds neither; bold run on into the paragraph's own text, or a link to
        # another address, fails too. The link's address is read through the relationships part.
        target = [('rBerths', 'hyperlink', editor_fixtures.BERTHS, 'External')]
        other = [('rBerths', 'hyperlink', 'https://example.com/moorings', 'External')]
        bold, run = '<w:b/>', editor_fixtures.run
        link = '<w:hyperlink r:id="rBerths">' + run('east quay') + '</w:hyperlink>'
        kept = run('Moor ') + run('Kestrel', bold) + run(' at the ') + link + run(', then signal.')
        plain = run('Moor Kestrel at the east quay, then signal.')
        spread = run('Moor ') + run('Kestrel at the ', bold) + link + run(', then signal.')
        self.assertTrue(all(self._saved('paste-formatting', kept, relations=target)[1].values()))
        self.assertEqual({k: v for k, v in self._saved('paste-formatting', plain)[1].items() if k in ('text', 'bold', 'links')},
                         {'text': True, 'bold': False, 'links': False})
        self.assertEqual({k: v for k, v in self._saved('paste-formatting', spread, relations=target)[1].items()
                          if k in ('text', 'bold', 'links')}, {'text': True, 'bold': False, 'links': True})
        self.assertFalse(self._saved('paste-formatting', kept, relations=other)[1]['links'])

    def test_bold_and_links_skip_deleted_text_and_resolve_bookmarks(self):
        stamp, run = editor_fixtures.STAMP, editor_fixtures.run
        runs = (run('Quay', '<w:b/>') + f'<w:del w:id="7" {stamp}><w:hyperlink w:anchor="Pier"><w:r><w:rPr><w:b/></w:rPr>'
                '<w:delText>gone</w:delText></w:r></w:hyperlink></w:del>' + run('side', '<w:b w:val="1"/>')
                + run(' and ') + run('mast', '<w:b w:val="0"/>') + '<w:hyperlink w:anchor="Pier">' + run('pier') + '</w:hyperlink>')
        facts = self._saved('paste-formatting', runs)[0]
        self.assertEqual((facts['bold'], facts['links']), (['Quayside'], [['pier', '#Pier']]))

    def test_list_item_must_show_its_deletion_under_the_same_number_after_focus_leaves(self):
        stamp = editor_fixtures.STAMP
        runs = editor_fixtures.run('Stow the oa') + f'<w:del w:id="9" {stamp}><w:r><w:delText>rs</w:delText></w:r></w:del>'
        shown = {'markerBefore': '2.', 'markerAfter': '2.', 'pageDeleted': 'rs', 'focused': 'Check the tide board.'}
        def page(case_id, missing=(), **changes):
            observed = {k: v for k, v in {**shown, **changes}.items() if k not in missing}
            outcome = self._saved(case_id, runs, observed=observed)[1]
            return {k: v for k, v in outcome.items() if k.startswith(('page-', 'focus-'))}
        self.assertTrue(all(page('list-deletion-shown').values()))
        self.assertEqual(page('list-deletion-shown', pageDeleted=''), {'page-number-before': True, 'page-number-after': True,
                                                                       'page-deletion': False, 'focus-moved': True})
        self.assertFalse(page('list-deletion-shown', markerAfter='1.')['page-number-after'])
        self.assertFalse(page('list-deletion-shown', focused='Stow the oa')['focus-moved'])
        self.assertTrue(all(page('list-deletion-shown-control', markerBefore=None, markerAfter=None).values()))
        self.assertFalse(page('list-deletion-shown-control', markerAfter=None)['page-number-before'])
        # An unrecorded number is not the control's absent one.
        self.assertFalse(page('list-deletion-shown-control', missing=('markerAfter',), markerBefore=None)['page-number-after'])


    def test_sequence_places_pictures_and_fields_that_add_no_text(self):
        # Text saved after a picture or an empty page field reads the same as text saved before it; only the sequence
        # tells them apart. A picture in a field's code, in a run with direct w:vanish or in a deletion is not shown; a VML
        # picture is; and a field nested in another, complex or simple, is bracketed with its outer one.
        e = editor_fixtures
        shapes = {
            'after-picture': (e.run('Lamp ') + e.PICTURE + e.run('X post'), 'Lamp \ufffcX post'),
            'before-picture': (e.run('Lamp X') + e.PICTURE + e.run(' post'), 'Lamp X\ufffc post'),
            'after-field': (e.run('Page ') + e.PAGE_EMPTY + e.run('X'), 'Page \u27e6\u27e7X'),
            'nested': (e.run('Signal ') + e.BERTH_IF, 'Signal \u27e6moored\u27e7'),
            'simple': (e.run('Page ') + '<w:fldSimple w:instr=" PAGE "><w:r><w:t>4</w:t></w:r></w:fldSimple>', 'Page \u27e64\u27e7'),
            'in-simple': (e.run('Page ') + '<w:fldSimple w:instr=" QUOTE ">' + e._field(e._code(' PAGE '), e.run('4'))
                          + '</w:fldSimple>', 'Page \u27e64\u27e7'),
            'in-code': (e.run('Lamp ') + e._field(e._code(' INCLUDEPICTURE "lamp.png" ') + e.PICTURE, '') + e.run(' post'),
                        'Lamp \u27e6\u27e7 post'),
            'hidden': (e.run('Lamp ') + e.PICTURE.replace('<w:r>', '<w:r><w:rPr><w:vanish/></w:rPr>', 1) + e.run(' post'),
                       'Lamp  post'),
            'deleted': (e.run('Lamp ') + f'<w:del w:id="1" {e.STAMP}>' + e.PICTURE + '</w:del>' + e.run(' post'), 'Lamp  post'),
            'vml': (e.run('Lamp ') + '<w:r><w:pict/></w:r>' + e.run(' post'), 'Lamp \ufffc post'),
        }
        with tempfile.TemporaryDirectory() as folder:
            facts = {}
            for name, (runs, _) in shapes.items():
                path = Path(folder) / (name + '.docx')
                package(path, para(runs=runs), styles_xml=e.STYLES, **(e.PICTURE_PARTS if e.PICTURE in runs else {}))
                facts[name] = editor.package_facts(path)
        for name, (_, sequence) in shapes.items():
            self.assertEqual(facts[name]['sequence'], sequence, name)
        self.assertEqual(facts['after-picture']['text'], facts['before-picture']['text'])
        case = next(c for c in editor_fixtures.validate()['cases'] if c['id'] == 'picture-typing')
        def sequence_passed(name):
            return next(c for c in editor.checks(case, {'pageErrors': []}, facts[name], []) if c['name'] == 'sequence')['passed']
        self.assertTrue(sequence_passed('after-picture'))
        self.assertFalse(sequence_passed('before-picture'))

    def test_a_copy_from_the_host_page_must_write_html_without_hidden_text(self):
        case = next(c for c in editor_fixtures.validate()['cases'] if c['id'] == 'host-copy')
        facts = dict(case['expected'], sequence='', code='', fields=2)
        def passed(html):
            observed = {'clipboardPlain': 'anything', 'clipboardHtml': html, 'pageErrors': []}
            checks = {c['name']: c['passed'] for c in editor.checks(case, observed, facts, [])}
            self.assertNotIn('clipboard-plain', checks)
            return checks['clipboard-html-hidden-text']
        self.assertTrue(passed('<h1>Editor</h1><p><span>Vessel moored at dusk</span></p>'))
        self.assertFalse(passed('<p data-committed-text="Vessel Kestrelmoored at dusk">Vessel moored at dusk</p>'))
        self.assertFalse(passed(None))

    def test_v4_gestures_are_declared_steps_for_every_new_pair(self):
        cases = [c for c in editor_fixtures.validate()['cases'] if c['action'] == 'gesture']
        self.assertEqual(26, len(cases))
        kinds = {'caret', 'press', 'type', 'copy-from-label'}
        for case in cases:
            self.assertTrue(case['steps'] and all(step[0] in kinds for step in case['steps']), case['id'])
            self.assertIn(case['view'], {'flow', 'page'})
            self.assertRegex(case['issue'], r'^JSv4/Docxodus#(1898|1899|1906|1907|1923)$')
        pairs = {c['pair'] for c in cases}
        self.assertEqual(13, len(pairs))
        for pair in pairs:
            self.assertEqual(sorted(c['control'] for c in cases if c['pair'] == pair), [False, True])

    def test_citation_pair_inputs_hold_the_cited_footnote(self):
        from zipfile import ZipFile
        from xml.etree import ElementTree as ET
        cases = [c for c in editor_fixtures.validate()['cases'] if c.get('pair') == 'backspace-beside-citation']
        self.assertEqual(2, len(cases))
        for case in cases:
            with ZipFile(editor_fixtures.ROOT / case['input']) as archive:
                document = ET.fromstring(archive.read('word/document.xml'))
                notes = archive.read('word/footnotes.xml').decode()
            self.assertIn('<w:footnote w:id="1">', notes)
            facts = editor.package_facts(editor_fixtures.ROOT / case['input'])
            # The document holds the citation the cases expect it to keep, as the cited link's whole display text: the
            # link's result is the citation's run and nothing else.
            self.assertEqual(case['expected']['notes'], facts['notes'], case['id'])
            reference = document.find('.//' + editor.W + 'footnoteReference')
            runs = [r for r in document.iter(editor.W + 'r') if r.find(editor.W + 'footnoteReference') is not None]
            self.assertEqual(1, len(runs), case['id'])
            self.assertEqual('1', reference.get(editor.W + 'id'))
            # The reproducer's document must come back as it was; the control's loses the space between the links.
            between = editor_fixtures.BERTH_URL + (' ' if case['control'] else '') + editor_fixtures.CHART_URL
            self.assertEqual(case['expected']['text'].replace(editor_fixtures.BERTH_URL + editor_fixtures.CHART_URL, between),
                             facts['text'], case['id'])
            self.assertEqual(case['expected']['fields'], facts['fields'], case['id'])
            if not case['control']:
                self.assertEqual(case['expected']['shown'], facts['shown'], case['id'])

    def test_delete_before_citation_pairs_differ_only_by_the_citation(self):
        cases = {c['id']: c for c in editor_fixtures.validate()['cases']
                 if c.get('pair') in {'delete-before-citation-tab', 'delete-before-citation-join'}}
        self.assertEqual(4, len(cases))
        for pair, kept in (('delete-before-citation-tab', 'tabs'), ('delete-before-citation-join', 'paragraphs')):
            reproducer = editor.package_facts(editor_fixtures.ROOT / cases[pair]['input'])
            control = editor.package_facts(editor_fixtures.ROOT / cases[pair + '-control']['input'])
            # The same text, the tab or paragraph break the key must not take beyond the citation, and one note apart.
            self.assertEqual((reproducer['text'], reproducer[kept], reproducer['notes']),
                             (control['text'], control[kept], control['notes'] + 1), pair)
            self.assertEqual(cases[pair]['steps'], cases[pair + '-control']['steps'])
            # The reproducer's document is the control's with the citation put just after `Berth 4`.
            self.assertEqual(document(cases[pair + '-control']).replace('Berth 4</w:t></w:r>', 'Berth 4</w:t></w:r>' + editor_fixtures.CITATION),
                             document(cases[pair]), pair)
            # The reproducer's expectation is its input as it was; the control's has the tab or break taken.
            self.assertEqual(reproducer[kept], cases[pair]['expected'][kept])
            self.assertEqual(reproducer[kept] - 1, cases[pair + '-control']['expected'].get(kept, 0))

    def test_deletion_step_pair_differs_only_by_the_citation(self):
        from zipfile import ZipFile
        cases = {c['id']: c for c in editor_fixtures.validate()['cases']
                 if c.get('pair') == 'backspace-over-deletion-to-citation'}
        self.assertEqual(2, len(cases))
        reproducer, control = (editor.package_facts(editor_fixtures.ROOT / cases[cid]['input'])
                               for cid in ('backspace-over-deletion-to-citation', 'backspace-over-deletion-to-citation-control'))
        # The same text around the same deleted word, one citation apart; the key is pressed after the deletion.
        self.assertEqual((reproducer['text'], reproducer['notes']), (control['text'], control['notes'] + 1))
        # The reproducer's document is the control's with the citation put just after `Berth 4`, before the deletion.
        self.assertEqual(document(cases['backspace-over-deletion-to-citation-control'])
                         .replace('Berth 4</w:t></w:r>', 'Berth 4</w:t></w:r>' + editor_fixtures.CITATION),
                         document(cases['backspace-over-deletion-to-citation']))
        for case in cases.values():
            with ZipFile(editor_fixtures.ROOT / case['input']) as archive:
                document_xml = archive.read('word/document.xml').decode()
            self.assertIn('<w:delText xml:space="preserve"> east</w:delText>', document_xml)
            self.assertLess(document_xml.index('Berth 4'), document_xml.index('<w:del '))
            if not case['control']:
                self.assertLess(document_xml.index('w:footnoteReference'), document_xml.index('<w:del '))
            self.assertEqual([['caret', 'after', ' high water 06:40'], ['press', 'Backspace']], case['steps'])
        # The reproducer's expectation is its input as it was; the control's loses the 4 before the deletion.
        self.assertEqual(reproducer['text'], cases['backspace-over-deletion-to-citation']['expected']['text'])
        self.assertEqual(control['text'].replace('Berth 4', 'Berth '),
                         cases['backspace-over-deletion-to-citation-control']['expected']['text'])

    def test_split_note_pair_differs_only_by_the_length_of_the_note(self):
        from zipfile import ZipFile
        from xml.etree import ElementTree as ET
        cases = {c['id']: c for c in editor_fixtures.validate()['cases'] if c.get('pair') == 'delete-end-of-split-note-part'}
        self.assertEqual(2, len(cases))
        words = {}
        for cid, case in cases.items():
            facts = editor.package_facts(editor_fixtures.ROOT / case['input'])
            with ZipFile(editor_fixtures.ROOT / case['input']) as archive:
                notes = ET.fromstring(archive.read('word/footnotes.xml'))
            note = next(n for n in notes.findall(editor.W + 'footnote') if n.get(editor.W + 'type') is None)
            first = ''.join(t.text or '' for t in note.find(editor.W + 'p').iter(editor.W + 't'))
            words[cid] = len(first.split())
            # One note of two paragraphs, cited at the end of the body's last paragraph, in the page view.
            self.assertEqual((1, 35, 2), (facts['notes'], facts['paragraphs'], facts['noteParagraphs']), cid)
            self.assertEqual('page', case['view'])
            # The diagnostic checks the declared layout before the key: the long note split, the short one whole.
            layout = 'whole' if case['control'] else 'split'
            self.assertEqual([['caret', 'note-end', layout], ['press', 'Delete']], case['steps'])
            # The reproducer's expectation keeps both paragraphs and their text; the control's joins them.
            self.assertEqual(facts['noteParagraphs'] - int(case['control']), case['expected']['noteParagraphs'], cid)
            if not case['control']:
                self.assertEqual(facts['noteText'], case['expected']['noteText'])
        # Taller than a page (about 75 lines), so the page view splits it wherever the citing line lands.
        self.assertEqual(1200, words['delete-end-of-split-note-part'])
        self.assertEqual(3, words['delete-end-of-split-note-part-control'])
        # The two packages differ only by the first paragraph's text: the body, and the note's second paragraph, are the same.
        parts = {}
        for cid, case in cases.items():
            with ZipFile(editor_fixtures.ROOT / case['input']) as archive:
                parts[cid] = {name: archive.read(name) for name in archive.namelist()}
        reproducer, control = parts['delete-end-of-split-note-part'], parts['delete-end-of-split-note-part-control']
        self.assertEqual(reproducer.keys(), control.keys())
        for name in reproducer:
            expected = control[name]
            if name == 'word/footnotes.xml':
                expected = expected.replace(b' Mooring lines checked.', editor_fixtures.LONG_NOTE_TEXT.encode())
            self.assertEqual(expected, reproducer[name], name)

    def test_note_facts_count_live_citations_body_paragraphs_and_shown_note_text(self):
        # A citation inside a deletion is not counted, a paragraph in a table cell is not one of the body's, and the
        # note's text leaves out its number and its deleted words, a line per paragraph.
        deleted = f'<w:del w:id="9" {editor_fixtures.STAMP}>' + editor_fixtures.CITATION.replace('w:id="1"', 'w:id="2"') + '</w:del>'
        table = ('<w:tbl><w:tblPr/><w:tblGrid><w:gridCol w:w="2000"/></w:tblGrid><w:tr><w:tc><w:p>'
                 + editor_fixtures.run('Cell') + '</w:p></w:tc></w:tr></w:tbl>')
        note = (para(runs='<w:r><w:footnoteRef/></w:r>' + editor_fixtures.run(' One.'))
                + para(runs=editor_fixtures.run('Two') + f'<w:del w:id="8" {editor_fixtures.STAMP}><w:r><w:delText> gone</w:delText></w:r></w:del>'))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'notes.docx'
            package(path, para(runs=editor_fixtures.run('Berth') + editor_fixtures.CITATION + deleted) + table
                    + para(runs=editor_fixtures.run('Tide')), notes=('footnote', ''), notes_xml=note)
            facts = editor.package_facts(path)
            self.assertEqual((1, 2, 2, ' One.\nTwo'),
                             (facts['notes'], facts['paragraphs'], facts['noteParagraphs'], facts['noteText']))
            # A note that names its type `normal` is one a reader sees, as one that names none is.
            typed = Path(folder) / 'typed.docx'
            with ZipFile(path) as source, ZipFile(typed, 'w') as target:
                for name in source.namelist():
                    data = source.read(name)
                    if name == 'word/footnotes.xml':
                        data = data.replace(b'<w:footnote w:id="1">', b'<w:footnote w:type="normal" w:id="1">')
                    target.writestr(name, data)
            self.assertEqual((2, ' One.\nTwo'), (editor.package_facts(typed)['noteParagraphs'], editor.package_facts(typed)['noteText']))

    def test_note_facts_are_checked_when_a_case_expects_them(self):
        expected = {'notes': 1, 'paragraphs': 2, 'noteParagraphs': 2, 'noteText': ' One.\nTwo'}
        case = {'action': 'gesture', 'expected': expected}
        def failed(facts):
            return [c['name'] for c in editor.checks(case, {'pageErrors': []}, facts, []) if not c['passed']]
        self.assertEqual([], failed(dict(expected)))
        for key, wrong in (('notes', 0), ('paragraphs', 1), ('noteParagraphs', 1), ('noteText', ' One. Two')):
            self.assertEqual([key], failed({**expected, key: wrong}), key)

    def test_note_paragraphs_leave_the_separators_out(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'note.docx'
            editor_fixtures.package(path, editor_fixtures.para(runs=editor_fixtures.CITATION), notes=('footnote', 'One.'))
            self.assertEqual(1, editor.package_facts(path)['noteParagraphs'])
            plain = Path(folder) / 'plain.docx'
            editor_fixtures.package(plain, editor_fixtures.para(runs=editor_fixtures.run('No note')))
            self.assertEqual(0, editor.package_facts(plain)['noteParagraphs'])

    def _keys(self, case_id, observed=None, **document):
        """The facts and checks of a saved package written from the given body, footnotes and numbering."""
        case = next(c for c in editor_fixtures.validate()['cases'] if c['id'] == case_id)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'saved.docx'
            package(path, styles_xml=editor_fixtures.STYLES, **document)
            facts = editor.package_facts(path)
        checks = editor.checks(case, {'pageErrors': [], **(observed or {})}, facts, [])
        return facts, {c['name']: c['passed'] for c in checks}

    def test_note_split_must_keep_the_word_whole_and_leave_the_separators_out(self):
        # The fixed split keeps the note's leading space and the whole word; a split one character early fails; the
        # separators the package writes are not the note's paragraphs.
        run, note, cite = editor_fixtures.run, editor_fixtures._note, editor_fixtures._cite
        body = editor_fixtures.para(runs=run('Gulls wheel over the quay at noon.') + cite(1))
        split = lambda first, second: [(1, note(first) + editor_fixtures.para(runs=run(second)))]
        facts, fixed = self._keys('note-enter', body=body, footnote_list=split('Terns circle the boom', ' at dusk.'))
        self.assertTrue(all(fixed.values()))
        self.assertEqual((facts['notes'], facts['noteParagraphs'], facts['noteText']), (1, 2, ' Terns circle the boom\n at dusk.'))
        early = self._keys('note-enter', body=body, footnote_list=split('Terns circle the boo', 'm at dusk.'))[1]
        self.assertEqual((early['noteText'], early['noteParagraphs'], early['marked']), (False, True, True))
        whole = self._keys('note-enter', body=body, footnote_list=[(1, note('Terns circle the boom at dusk.'))])[1]
        self.assertFalse(whole['noteParagraphs'])
        self.assertTrue(all(self._keys('note-enter-control', body=editor_fixtures.para(runs=run('Gulls wheel over the quay'))
                                       + editor_fixtures.para(runs=run(' at noon.') + cite(1)),
                                       footnote_list=[(1, note('Terns circle the boom at dusk.'))])[1].values()))

    def test_notes_count_citations_outside_deletions(self):
        cite, stamp = editor_fixtures._cite, editor_fixtures.STAMP
        runs = editor_fixtures.run('Moor') + cite(1) + f'<w:del w:id="7" {stamp}>' + cite(2) + '</w:del>'
        facts = self._keys('note-enter', body=editor_fixtures.para(runs=runs),
                           footnote_list=[(1, editor_fixtures._note('One.')), (2, editor_fixtures._note('Two.'))])[0]
        self.assertEqual((facts['notes'], facts['noteParagraphs'], facts['noteText']), (1, 2, ' One.\n Two.'))

    def test_flow_reads_the_order_whichever_paragraph_keeps_the_deletion(self):
        # After End and Enter the character follows the deletion, which either paragraph may hold; the character
        # typed before the deletion fails. The reproducer also requires the deletion at the new paragraph's start.
        para, run, pier = editor_fixtures.para, editor_fixtures.run, editor_fixtures.PIER
        after_in_new = para(runs=run('Flag raised')) + para(runs=pier + run('X'))
        after_in_first = para(runs=run('Flag raised') + pier) + para(runs=run('X'))
        before = para(runs=run('Flag raised')) + para(runs=run('X') + pier)
        self.assertTrue(all(self._keys('enter-before-deletion-control', body=after_in_new)[1].values()))
        self.assertTrue(all(self._keys('enter-before-deletion-control', body=after_in_first)[1].values()))
        self.assertFalse(self._keys('enter-before-deletion-control', body=before)[1]['flow'])
        self.assertTrue(all(self._keys('enter-before-deletion', body=before)[1].values()))
        typed_after = self._keys('enter-before-deletion', body=after_in_new)[1]
        self.assertEqual((typed_after['text'], typed_after['paragraphs'], typed_after['marked'], typed_after['flow']),
                         (True, True, False, False))
        unsplit = self._keys('enter-before-deletion-control', body=para(runs=run('Flag raised') + pier + run('X')))[1]
        self.assertEqual((unsplit['flow'], unsplit['paragraphs']), (True, False))
        # A split at the paragraph's start keeps the order, the text and two paragraphs, but not what each one shows.
        early = self._keys('enter-before-deletion-control', body=para(runs='') + para(runs=run('Flag raised') + pier + run('X')))[1]
        self.assertEqual((early['flow'], early['text'], early['paragraphs'], early['shownParagraphs']), (True, True, True, False))

    def test_tab_before_an_atom_must_come_before_the_typed_character(self):
        para, run, field = editor_fixtures.para, editor_fixtures.run, editor_fixtures.TIDE_IF
        fixed = self._keys('tab-before-atom', body=para(runs=run('Halyard \tX') + field))[1]
        late = self._keys('tab-before-atom', body=para(runs=run('Halyard X\t') + field))[1]
        self.assertTrue(fixed['shown'] and fixed['text'] and fixed['fields'] and fixed['code'])
        self.assertEqual((late['shown'], late['text'], late['fields']), (False, False, True))
        flattened = self._keys('tab-before-atom', body=para(runs=run('Halyard \tXready')))[1]
        self.assertEqual((flattened['shown'], flattened['fields']), (True, False))

    def test_page_citations_must_show_both_numbers_in_order(self):
        cite, note, para, run = editor_fixtures._cite, editor_fixtures._note, editor_fixtures.para, editor_fixtures.run
        saved = dict(body=para(props=editor_fixtures.ITEM, runs=run('Hoist the ') + cite(1) + run(' at dawn'))
                     + para(runs=run('Signal the pilot') + cite(2) + run(' at dusk.X')), numbering_xml=editor_fixtures.NUMBERING,
                     footnote_list=[(1, note('Flown from the main mast.')), (2, note('Two short blasts on the horn.'))])
        def page(citations, case_id='list-citation-delete', missing=False):
            return self._keys(case_id, observed={} if missing else {'citations': citations}, **saved)[1]
        self.assertTrue(all(page(['1', '2']).values()))
        self.assertTrue(all(page(['1', '2'], 'list-citation-delete-control').values()))
        lost = page(['1'])
        self.assertEqual((lost['page-citations'], lost['marked'], lost['notes']), (False, True, True))
        self.assertFalse(page(['2', '1'])['page-citations'])
        self.assertFalse(page(None, missing=True)['page-citations'])
        # The session's own loss of the citation fails the saved-document check, not only the page.
        dropped = self._keys('list-citation-delete', observed={'citations': ['1', '2']}, **dict(
            saved, body=para(props=editor_fixtures.ITEM, runs=run('Hoist the  at dawn'))
            + para(runs=run('Signal the pilot') + cite(2) + run(' at dusk.X'))))[1]
        self.assertFalse(dropped['notes'])

    def test_keeping_the_word_that_was_deleted_fails(self):
        para, run = editor_fixtures.para, editor_fixtures.run
        def checks(*runs):
            return self._keys('delete-first-equal-word', body=para(runs=''.join(runs)))[1]
        self.assertTrue(all(checks(run('Hoist the red pennant.')).values()))
        # The same text, but the bold word is the one that stayed.
        wrong = checks(run('Hoist the '), run('red ', '<w:b/>'), run('pennant.'))
        self.assertEqual(['bold'], [name for name, passed in wrong.items() if not passed])

    def test_key_pairs_differ_only_in_their_trigger(self):
        cases = {c['id']: c for c in editor_fixtures.validate()['cases'] if 'keys' in c
                 and c['issue'] not in ('JSv4/Docxodus#1958', 'JSv4/Docxodus#2004', 'JSv4/Docxodus#2037')}
        self.assertEqual(12, len(cases))
        self.assertEqual({c['issue'] for c in cases.values()},
                         {f'JSv4/Docxodus#{n}' for n in (1924, 1925, 1926, 1927, 1928)})
        for cid in ('note-enter', 'enter-before-deletion', 'bold-collapsed-caret', 'list-number-click'):
            # The same input; only the keys differ.
            self.assertEqual(cases[cid]['sha256'], cases[cid + '-control']['sha256'])
            self.assertNotEqual(cases[cid]['keys'], cases[cid + '-control']['keys'])
        for cid in ('tab-before-atom', 'list-citation-delete'):
            self.assertEqual(cases[cid]['keys'], cases[cid + '-control']['keys'])
            self.assertNotEqual(cases[cid]['sha256'], cases[cid + '-control']['sha256'])
        self.assertEqual(editor_fixtures._signals(True)['body'].replace(editor_fixtures.ITEM, '', 1), editor_fixtures._signals(False)['body'])
        self.assertEqual(cases['enter-before-deletion-control']['keys'],
                         cases['enter-before-deletion']['keys'][:1] + [['press', 'End']] + cases['enter-before-deletion']['keys'][1:])

    def test_a_citation_a_split_or_typed_text_moved_fails(self):
        cite, note, para, run = editor_fixtures._cite, editor_fixtures._note, editor_fixtures.para, editor_fixtures.run
        cases = {c['id']: c for c in editor_fixtures.validate()['cases'] if c.get('issue') == 'JSv4/Docxodus#1958'}
        self.assertEqual(6, len(cases))
        def failed(case_id, *paragraphs, words='Flown from the main mast.'):
            checks = self._keys(case_id, body=''.join(para(runs=runs) for runs in paragraphs), footnote_list=[(1, note(words))])[1]
            return [name for name, passed in checks.items() if not passed]
        pilot, pennant = run('Signal the pilot'), run('pennant at dawn.')
        entered, typed = 'enter-over-text-after-citation', 'type-over-text-after-citation'
        self.assertEqual([], failed(entered, pilot + cite(1), pennant))
        self.assertEqual(['cited'], failed(entered, pilot, cite(1) + pennant))
        self.assertEqual(['marked'], failed(entered, pilot + cite(1), '<w:r><w:br/></w:r>' + pennant))
        self.assertEqual(['noteText'], failed(entered, pilot + cite(1), pennant, words=''))
        self.assertEqual([], failed(typed, pilot + cite(1) + run('X') + pennant))
        self.assertEqual(['cited'], failed(typed, pilot + run('X') + cite(1) + pennant))
        raised = run('X').replace('<w:t', '<w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:t', 1)
        self.assertEqual(['cited'], failed(typed, pilot + cite(1) + raised + pennant))
        for cid in [c for c in cases if not c.endswith('-control')]:
            # The same keys; only where the first paragraph cites its note differs.
            self.assertEqual(cases[cid]['keys'], cases[cid + '-control']['keys'])

    def test_enter_that_keeps_the_selected_word_fails(self):
        para, run = editor_fixtures.para, editor_fixtures.run
        def checks(*paragraphs):
            return self._keys('enter-over-word', body=''.join(para(runs=run(text)) for text in paragraphs))[1]
        self.assertTrue(all(checks('Hoist the ', 'X at dawn.').values()))
        self.assertFalse(checks('Hoist the ', 'Xpennant at dawn.')['marked'])
        cases = {c['id']: c for c in editor_fixtures.validate()['cases']}
        reproducer, control = cases['enter-over-word'], cases['enter-over-word-control']
        self.assertEqual(reproducer['sha256'], control['sha256'])
        self.assertEqual(control['keys'], reproducer['keys'][:1] + [['press', 'Delete']] + reproducer['keys'][1:])


if __name__ == '__main__':
    unittest.main()
