"""The core-v180 link cases: field links in notes and headers (Docxodus #1876), fields nested in another field's
code (#1875), field contents entries' page numbers (#1877), and a contents entry's own formatting, a note reference
inside a link and a complex field inside a simple one (#1878)."""
import copy
import re
import unittest
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from bench import html_artifacts, pdf, reference_controls
from bench.common import ROOT, read_json
from test_field_links import complex_to_element, simple_to_element

NOTE_REFERENCE = '<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteReference w:id="1"/></w:r>'
FENNEL_LINK = ('<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> HYPERLINK '
               '"https://example.com/fennel-linked" </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r>'
               '<w:r><w:rPr></w:rPr><w:t xml:space="preserve">FennelLinked</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r>')
DOM = {'type': 'marker-dom-attribute', 'version': 1, 'marker': 'BryonyAfter', 'attribute': 'href',
       'equals': 'https://example.com/bryony-link'}


def dom_observation(values, marker='BryonyAfter'):
    # Protocol geometry only, never a browser measurement or fidelity result.
    return {'index': 0, 'marker': marker, 'matches': 1, 'text': marker, 'before': [0, 0, 60, 14],
            'after': [0, 0, 60, 14], 'viewport': [0, 0, 1280, 1024], 'attribute': values, 'ports': []}


class LinkGapInputs(unittest.TestCase):
    def setUp(self):
        self.registry = read_json(ROOT / 'fixtures/manifest.json')
        self.cases = {c['id']: c for c in self.registry['cases']}

    def parts(self, case_id):
        with ZipFile(ROOT / self.cases[case_id]['input']) as package:
            return {name: package.read(name).decode() for name in package.namelist()}

    def test_the_suite_is_core_v180_with_twenty_one_new_cases(self):
        self.assertEqual(self.registry['suite']['id'], 'core-v185')
        # The 21 link cases stay together and in order; later suites add their own cases after them.
        ids = self.registry['suite']['cases']
        start = ids.index('field-link-note-header')
        self.assertEqual(ids[start:start + 21], [
            'field-link-note-header', 'field-link-note-header-control', 'field-link-endnote', 'field-link-endnote-control',
            'nested-field-code-if', 'nested-field-code-if-control', 'nested-field-code-hyperlink',
            'nested-field-code-hyperlink-control', 'field-link-toc-page-number-complex', 'field-link-toc-page-number-simple',
            'field-link-toc-page-number-element-control', 'toc-entry-own-format', 'toc-entry-own-format-control',
            'toc-entry-own-format-field', 'toc-entry-own-format-field-control', 'link-note-reference-inside',
            'link-note-reference-inside-control', 'link-note-reference-inside-field', 'link-note-reference-inside-field-control',
            'field-link-inside-simple-field', 'field-link-inside-simple-field-control'])

    def test_the_note_and_header_links_differ_from_the_control_only_in_their_form(self):
        case, control = self.parts('field-link-note-header'), self.parts('field-link-note-header-control')
        self.assertEqual(case.keys(), control.keys())
        for name in case:
            converted = complex_to_element(case[name]) if name in ('word/footnotes.xml', 'word/header1.xml') else case[name]
            self.assertEqual(converted, control[name], name)
        for name in ('word/footnotes.xml', 'word/header1.xml'):
            self.assertEqual(case[name].count(' HYPERLINK \\l "VetchMark" '), 1, name)
            self.assertNotIn('<w:hyperlink', case[name])
        self.assertNotIn('HYPERLINK', case['word/document.xml'])
        self.assertIn('w:name="VetchMark"', case['word/document.xml'])
        self.assertNotIn('hyperlink', case['word/_rels/document.xml.rels'])
        for key in ('tokens', 'assertions', 'htmlAssertions', 'fonts', 'profile'):
            self.assertEqual(self.cases['field-link-note-header'][key], self.cases['field-link-note-header-control'][key], key)
        self.assertEqual([(d['marker'], d['equals']) for d in self.cases['field-link-note-header']['htmlAssertions']],
                         [('VetchNote', '#VetchMark'), ('VetchHeader', '#VetchMark')])

    def test_the_endnote_link_differs_from_the_control_only_in_its_form(self):
        case, control = self.parts('field-link-endnote'), self.parts('field-link-endnote-control')
        self.assertEqual(case.keys(), control.keys())
        for name in case:
            self.assertEqual(complex_to_element(case[name]) if name == 'word/endnotes.xml' else case[name], control[name], name)
        self.assertEqual(case['word/endnotes.xml'].count(' HYPERLINK \\l "VetchMark" '), 1)
        self.assertIn('<w:endnoteReference w:id="1"/>', case['word/document.xml'])
        for key in ('tokens', 'assertions', 'htmlAssertions', 'fonts', 'profile'):
            self.assertEqual(self.cases['field-link-endnote'][key], self.cases['field-link-endnote-control'][key], key)
        self.assertEqual(self.cases['field-link-endnote']['htmlAssertions'],
                         [{'type': 'marker-attribute', 'version': 1, 'marker': 'VetchEndnote', 'attribute': 'href',
                           'equals': '#VetchMark'}])

    def test_the_simple_field_pair_differs_only_in_where_the_complex_field_sits(self):
        case, control = self.parts('field-link-inside-simple-field'), self.parts('field-link-inside-simple-field-control')
        document = case['word/document.xml']
        self.assertEqual(document.count(FENNEL_LINK), 1)
        self.assertTrue(document.index('<w:fldSimple w:instr=" QUOTE &quot;FennelLiteral&quot; ">') < document.index(FENNEL_LINK)
                        < document.index('</w:fldSimple>'))
        moved = document.replace(FENNEL_LINK, '', 1).replace('</w:fldSimple>', '</w:fldSimple>' + FENNEL_LINK, 1)
        self.assertEqual(moved, control['word/document.xml'])
        for name in case:
            if name != 'word/document.xml':
                self.assertEqual(case[name], control[name], name)
        for key in ('tokens', 'assertions', 'htmlAssertions', 'fonts', 'profile'):
            self.assertEqual(self.cases['field-link-inside-simple-field'][key], self.cases['field-link-inside-simple-field-control'][key])
        self.assertEqual([(d['type'], d['marker'], d['equals']) for d in self.cases['field-link-inside-simple-field']['htmlAssertions']],
                         [('marker-attribute', 'FennelLinked', 'https://example.com/fennel-linked'),
                          ('marker-dom-attribute', 'FennelQuoted', None)])

    def test_each_nested_field_is_proven_equal_to_its_control_with_the_result_in_the_code(self):
        for name, result in (('if', '1'), ('hyperlink', 'https://example.com/burdock-merged')):
            case_id = 'nested-field-code-' + name
            source = reference_controls.source(self.cases[case_id], self.registry, ROOT)
            self.assertEqual((source['kind'], source['caseId'], source['rule']),
                             ('equivalent-control', case_id + '-control', 'nested-field-result-in-code-v1'))
            document = self.parts(case_id)['word/document.xml']
            self.assertEqual(document.count('w:fldCharType="begin"'), 2)
            self.assertIn(f'<w:t xml:space="preserve">{result}</w:t>', document)
            self.assertIn(f'<w:instrText xml:space="preserve">{result}</w:instrText>', self.parts(case_id + '-control')['word/document.xml'])

    def test_the_nested_field_proof_rejects_anything_but_one_plain_nested_result(self):
        document = self.parts('nested-field-code-if')['word/document.xml'].encode()
        control = self.parts('nested-field-code-if-control')['word/document.xml'].encode()
        with self.assertRaisesRegex(ValueError, 'exactly one field nested'):
            reference_controls.nested_field_result_in_code(control)
        twice = document.replace(b'<w:r><w:rPr></w:rPr><w:t xml:space="preserve">1</w:t></w:r>',
                                 b'<w:r><w:rPr></w:rPr><w:t xml:space="preserve">1</w:t></w:r>' * 2)
        with self.assertRaisesRegex(ValueError, 'Nested field'):
            reference_controls.nested_field_result_in_code(twice)
        styled = document.replace(b'<w:r><w:rPr></w:rPr><w:t xml:space="preserve">1</w:t></w:r>',
                                  b'<w:r><w:rPr><w:b/></w:rPr><w:t xml:space="preserve">1</w:t></w:r>')
        with self.assertRaisesRegex(ValueError, 'one plain text run'):
            reference_controls.nested_field_result_in_code(styled)
        # The proof turns the reproducer into exactly the control; one changed word anywhere else breaks it.
        self.assertEqual(ET.tostring(reference_controls.nested_field_result_in_code(document)), ET.tostring(ET.fromstring(control)))
        changed = document.replace(b'BurdockLater', b'BurdockLate')
        self.assertNotEqual(ET.tostring(reference_controls.nested_field_result_in_code(changed)), ET.tostring(ET.fromstring(control)))

    def test_field_contents_entries_differ_from_the_control_only_in_their_form(self):
        control = self.parts('field-link-toc-page-number-element-control')
        for form, to_control in (('complex', complex_to_element),
                                 ('simple', lambda xml: simple_to_element(xml, lambda target: self.fail('no address')))):
            case_id = 'field-link-toc-page-number-' + form
            case = self.parts(case_id)
            for name in case:
                self.assertEqual(to_control(case[name]) if name == 'word/document.xml' else case[name], control[name], name)
            for key in ('tokens', 'assertions', 'fonts', 'profile', 'pdfTextNormalization'):
                self.assertEqual(self.cases[case_id].get(key), self.cases['field-link-toc-page-number-element-control'].get(key))
        record = self.cases['field-link-toc-page-number-complex']
        # Each heading starts its own page, so each page number is a unique word.
        self.assertEqual(control['word/document.xml'].count('<w:pageBreakBefore/>'), 3)
        self.assertEqual([record['tokens'][str(page)] for page in (2, 3, 4)], [1, 1, 1])
        self.assertEqual(record['assertions'], [{'type': 'marker-reference-position', 'version': 1, 'marker': str(page),
                                                 'tolerancePt': 1.5} for page in (2, 3, 4)])

    def test_a_short_leader_fails_the_page_number_position(self):
        # The leader policy is inspection state of a real PDF; these synthetic words have no leaders.
        case = {k: v for k, v in self.cases['field-link-toc-page-number-complex'].items() if k != 'pdfTextNormalization'}
        geometry = {'media': [0, 0, 612, 792], 'crop': [0, 0, 612, 792], 'rotation': 0, 'userUnit': 1}
        def info(x_end):
            words = [{'text': t, 'page': 1, 'rect': [72, 72 + 20 * i, 160, 84 + 20 * i]} for i, t in enumerate(case['tokens'])
                     if not t.isdigit()]
            words += [{'text': str(p), 'page': 1, 'rect': [x_end - 5.5, 72 + 20 * p, x_end, 84 + 20 * p]} for p in (2, 3, 4)]
            return {'geometry': [geometry], 'words': words, 'tokens': dict(case['tokens']), 'fonts': ['LiberationSerif']}
        failed = lambda reference, candidate: [c['name'] for c in pdf.correctness(case, reference, candidate) if not c['passed']]
        reference = info(539.6)
        self.assertEqual(failed(reference, info(539.5)), [])
        self.assertEqual(failed(reference, info(531.0)), ['assertion-marker-reference-position'] * 3)
        self.assertEqual(failed(reference, info(537.9)), ['assertion-marker-reference-position'] * 3)

    def test_the_field_own_format_pair_also_underlines_the_leader_tab(self):
        case, control = self.parts('toc-entry-own-format-field'), self.parts('toc-entry-own-format-field-control')
        document = case['word/document.xml']
        tab = '<w:r><w:rPr><w:rStyle w:val="Hyperlink"/><w:u w:val="double"/></w:rPr><w:tab/></w:r>'
        self.assertEqual(document.count(tab), 1)
        self.assertNotIn('<w:hyperlink', document)
        converted = (document.replace('<w:color w:val="C00000"/>', '').replace('<w:rPr><w:u w:val="double"/></w:rPr>', '<w:rPr></w:rPr>')
                     .replace(tab, '<w:r><w:rPr><w:rStyle w:val="Hyperlink"/></w:rPr><w:tab/></w:r>'))
        self.assertEqual(converted, control['word/document.xml'])
        # As w:hyperlink entries, the field pair is the element pair: only the link form and the tab's line differ.
        self.assertEqual(complex_to_element(converted), self.parts('toc-entry-own-format-control')['word/document.xml'])
        for key in ('tokens', 'htmlAssertions', 'assertions', 'pdfTextNormalization'):
            self.assertEqual(self.cases['toc-entry-own-format-field'][key], self.cases['toc-entry-own-format'][key], key)
            self.assertEqual(self.cases['toc-entry-own-format-field-control'][key], self.cases['toc-entry-own-format-control'][key], key)

    def test_the_own_format_pair_differs_only_in_the_two_direct_properties(self):
        case, control = self.parts('toc-entry-own-format'), self.parts('toc-entry-own-format-control')
        for name in case:
            converted = (case[name].replace('<w:color w:val="C00000"/>', '').replace('<w:rPr><w:u w:val="double"/></w:rPr>', '<w:rPr></w:rPr>')
                         if name == 'word/document.xml' else case[name])
            self.assertEqual(converted, control[name], name)
        self.assertEqual(case['word/document.xml'].count('<w:color w:val="C00000"/>'), 1)
        self.assertEqual(case['word/document.xml'].count('<w:u w:val="double"/>'), 1)
        reproducer, check = self.cases['toc-entry-own-format'], self.cases['toc-entry-own-format-control']
        for key in ('tokens', 'fonts', 'profile', 'pdfTextNormalization'):
            self.assertEqual(reproducer[key], check[key], key)
        # Only the red entry's colour and the double entry's lines differ; the red ink is the reproducer's PDF check.
        differ = [(a['marker'], a['property'], a['equals'], b['equals'])
                  for a, b in zip(reproducer['htmlAssertions'], check['htmlAssertions']) if a != b]
        self.assertEqual(differ, [('BryonyRed', 'color', 'rgb(192, 0, 0)', 'rgb(0, 0, 0)'),
                                  ('BryonyDouble', 'text-decoration-line', 'underline', 'none')])
        self.assertEqual(len(reproducer['htmlAssertions']), 6)
        self.assertEqual(check['assertions'], [])
        self.assertEqual(reproducer['assertions'], [{'type': 'color-reference-geometry', 'version': 1, 'page': 1,
                                                     'rgb': [192, 0, 0], 'tolerancePt': 1.5, 'coverageTolerance': 0.08}])

    def test_the_note_reference_pairs_differ_only_in_where_the_reference_sits(self):
        for case_id, opens, closes, ending in (
                ('link-note-reference-inside', '<w:hyperlink', '</w:hyperlink>', '</w:hyperlink>'),
                ('link-note-reference-inside-field', 'w:fldCharType="separate"', 'w:fldCharType="end"', '<w:r><w:fldChar w:fldCharType="end"/></w:r>')):
            case, control = self.parts(case_id), self.parts(case_id + '-control')
            document = case['word/document.xml']
            self.assertEqual(document.count(NOTE_REFERENCE), 1)
            self.assertTrue(document.index(opens) < document.index(NOTE_REFERENCE) < document.index(closes), case_id)
            moved = document.replace(NOTE_REFERENCE, '', 1).replace('</w:p>', NOTE_REFERENCE + '</w:p>', 1)
            self.assertEqual(moved, control['word/document.xml'], case_id)
            # A space separates the reference from BryonyAfter in both, so the label is a whole word.
            self.assertIn(f'BryonyAfter</w:t></w:r>{ending}<w:r><w:rPr></w:rPr><w:t xml:space="preserve"> </w:t></w:r>', document)
            for name in case:
                if name != 'word/document.xml':
                    self.assertEqual(case[name], control[name], name)
            for key in ('tokens', 'assertions', 'htmlAssertions', 'fonts', 'profile'):
                self.assertEqual(self.cases[case_id][key], self.cases[case_id + '-control'][key])
        self.assertNotIn('HYPERLINK', self.parts('link-note-reference-inside')['word/document.xml'])
        self.assertNotIn('<w:hyperlink', self.parts('link-note-reference-inside-field')['word/document.xml'])

    def test_every_html_label_is_a_unique_word(self):
        for case_id in ('field-link-note-header', 'field-link-endnote', 'nested-field-code-hyperlink', 'toc-entry-own-format',
                        'toc-entry-own-format-field', 'link-note-reference-inside', 'link-note-reference-inside-field',
                        'field-link-inside-simple-field'):
            case = self.cases[case_id]
            for declaration in case['htmlAssertions']:
                self.assertEqual(case['tokens'][declaration['marker']], 1, (case_id, declaration['marker']))


class DomAttribute(unittest.TestCase):
    def test_declarations_name_an_attribute_and_a_value_or_null(self):
        html_artifacts.validate_declaration(DOM)
        html_artifacts.validate_declaration(dict(DOM, equals=None))
        for change in [{'equals': ''}, {'equals': 1}, {'attribute': 'HREF'}, {'attribute': 'href]'}, {'attribute': ''},
                       {'version': 2}, {'extra': 1}]:
            with self.assertRaises(ValueError, msg=change):
                html_artifacts.validate_declaration(dict(DOM, **change))
        bare = dict(DOM); del bare['equals']
        with self.assertRaises(ValueError):
            html_artifacts.validate_declaration(bare)

    def test_every_fragment_must_carry_the_declared_value(self):
        self.assertTrue(html_artifacts.dom_attribute_pass(DOM, dom_observation([DOM['equals']]), 0))
        self.assertFalse(html_artifacts.dom_attribute_pass(DOM, dom_observation([None]), 0))
        self.assertFalse(html_artifacts.dom_attribute_pass(DOM, dom_observation([DOM['equals'], None]), 0))
        self.assertFalse(html_artifacts.dom_attribute_pass(DOM, dom_observation(['']), 0))
        absent = dict(DOM, equals=None)
        self.assertTrue(html_artifacts.dom_attribute_pass(absent, dom_observation([None, None]), 0))
        self.assertFalse(html_artifacts.dom_attribute_pass(absent, dom_observation([None, 'javascript:void(0)']), 0))
        self.assertFalse(html_artifacts.dom_attribute_pass(absent, dom_observation(['']), 0))

    def test_hidden_missing_or_duplicate_text_cannot_pass_and_missing_facts_are_unmeasured(self):
        absent = dict(DOM, equals=None)
        for count in (0, 2):
            value = dom_observation([None]); value.update(matches=count, text=' '.join(['BryonyAfter'] * count))
            self.assertFalse(html_artifacts.dom_attribute_pass(absent, value, 0))
        value = dom_observation([None]); value['ports'] = [{'overflowX': 'hidden', 'overflowY': 'hidden',
            'before': [0, 0, 60, 14], 'clipBefore': [0, 0, 30, 14], 'clipAfter': [0, 0, 30, 14],
            'scrollHeight': 14, 'clientHeight': 14}]
        self.assertFalse(html_artifacts.dom_attribute_pass(absent, value, 0))
        for facts in (None, [], [1], 'x'):
            value = dom_observation(facts)
            with self.assertRaises(ValueError):
                html_artifacts.dom_attribute_pass(absent, value, 0)

    def test_a_file_that_still_nests_links_reads_differently_as_written(self):
        # The export serializes the browser's parsed document, so in its files the two readings agree. A file that
        # still nests links (one written from a document built by API calls) does not: a browser's parser closes the
        # outer <a> at the inner one, so BryonyAfter is no link in the document a reader uses, while a reading of the
        # file as written still finds the outer href. The DOM check reads what the browser built.
        html = ('<p><a href="https://example.com/bryony-link">BryonyBefore <sup><a href="#note1">1</a></sup> BryonyAfter</a></p>')
        static = html_artifacts.check(html, [dict(DOM, type='marker-attribute')])
        self.assertTrue(static[0]['passed'])
        self.assertTrue(html_artifacts.needs_browser([DOM]))

    def test_runner_requests_dom_observations_and_aggregation_recomputes_them(self):
        from test_html_artifacts import HtmlRunnerIntegration
        from bench import runner
        declaration = dict(DOM, marker='FormatLabel', equals=None)
        value = dom_observation([None], marker='FormatLabel')
        result, request, _ = HtmlRunnerIntegration().measured('ignored', declaration=declaration,
            html_profile={'review': 'final', 'comments': 'margin'}, browser_facts={'observations': [value]})
        self.assertEqual(request['htmlAssertions'], [declaration])
        self.assertEqual(result['htmlSummary']['passed'], 1)
        self.assertEqual(result['cases'][0]['html']['checks'][0]['name'], 'html-dom-attribute-1')
        changed = copy.deepcopy(result)
        changed['cases'][0]['html']['checks'][0]['observation']['attribute'] = ['javascript:void(0)']
        with self.assertRaisesRegex(ValueError, 'coverage'):
            runner.validate_result(changed)
        # A record that drops what it expected cannot stand in for `equals: null`.
        changed = copy.deepcopy(result)
        del changed['cases'][0]['html']['checks'][0]['expected']
        with self.assertRaisesRegex(ValueError, 'coverage'):
            runner.validate_result(changed)


if __name__ == '__main__':
    unittest.main()
