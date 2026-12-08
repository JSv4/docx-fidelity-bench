import tempfile
import unittest
from pathlib import Path
from bench import editor, editor_fixtures
from bench.common import read_json, write_json
from bench.fixtures import package, para


class EditorDiagnosticContractTests(unittest.TestCase):
    def test_original_packages_and_exact_expectations_regenerate(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            declared = editor_fixtures.generate(root)
            self.assertEqual(declared, editor_fixtures.validate(root))
            self.assertEqual(18, sum(c['control'] for c in declared['cases']))
            first = read_json(root / 'fixtures/editor/manifest.json')
            first['cases'][0]['expected']['badge'] = '2 changes'
            write_json(root / 'fixtures/editor/manifest.json', first)
            with self.assertRaisesRegex(ValueError, 'declarations differ'):
                editor_fixtures.validate(root)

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

    def test_v3_gestures_are_declared_steps_for_every_new_pair(self):
        cases = [c for c in editor_fixtures.validate()['cases'] if c['action'] == 'gesture']
        self.assertEqual(18, len(cases))
        kinds = {'caret', 'press', 'type', 'copy-from-label'}
        for case in cases:
            self.assertTrue(case['steps'] and all(step[0] in kinds for step in case['steps']), case['id'])
            self.assertIn(case['view'], {'flow', 'page'})
            self.assertRegex(case['issue'], r'^JSv4/Docxodus#(1898|1899|1906|1907)$')
        pairs = {c['pair'] for c in cases}
        self.assertEqual(9, len(pairs))
        for pair in pairs:
            self.assertEqual(sorted(c['control'] for c in cases if c['pair'] == pair), [False, True])

    def test_citation_pair_inputs_hold_the_cited_footnote(self):
        from zipfile import ZipFile
        for case in editor_fixtures.validate()['cases']:
            if case.get('pair') != 'backspace-beside-citation':
                continue
            with ZipFile(editor_fixtures.ROOT / case['input']) as archive:
                document = archive.read('word/document.xml').decode()
                notes = archive.read('word/footnotes.xml').decode()
            self.assertEqual(1, document.count('<w:footnoteReference w:id="1"/>'), case['id'])
            self.assertIn('<w:footnote w:id="1">', notes)
            # The reproducer's document must come back as it was; the control's loses the space between the links.
            text = editor.package_facts(editor_fixtures.ROOT / case['input'])['text']
            between = editor_fixtures.BERTH_URL + (' ' if case['control'] else '') + editor_fixtures.CHART_URL
            self.assertEqual(case['expected']['text'].replace(editor_fixtures.BERTH_URL + editor_fixtures.CHART_URL, between),
                             text, case['id'])


if __name__ == '__main__':
    unittest.main()
