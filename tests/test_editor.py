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
            self.assertEqual(9, sum(c['control'] for c in declared['cases']))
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


if __name__ == '__main__':
    unittest.main()
