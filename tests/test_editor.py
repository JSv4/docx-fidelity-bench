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
            self.assertEqual(13, sum(c['control'] for c in declared['cases']))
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


if __name__ == '__main__':
    unittest.main()
