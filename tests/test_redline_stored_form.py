"""The stored-form and list assertions of redline-v66: field-nesting, bookmark-names and list-starts.

Each mutant below reproduces what a Docxodus build wrote before its fix, made from the authored redline, and keeps
both independently resolved views where the defect leaves them unchanged, which is why the assertion is needed.
"""
import re
import unittest
import xml.etree.ElementTree as ET

from bench import redline, redline_fixtures, revisions
from test_redline import W, case, cases, load, members, views


def package(record, document=None, numbering=None):
    """The authored redline of `record` with its main document or numbering part replaced by literal XML."""
    parts = members(record['authored'])
    if document is not None:
        parts['word/document.xml'] = document.encode()
    if numbering is not None:
        parts['word/numbering.xml'] = numbering.encode()
    return revisions.Package(parts)


def xml(record, name='word/document.xml'):
    return members(record['authored'])[name].decode()


def check(record, kind, target, scope='redline'):
    parts = target.story_parts()
    resolved = {'accepted': revisions.resolve(parts, 'accept'), 'rejected': revisions.resolve(parts, 'reject')}
    declaration = next(a for a in record['assertions'] if a['type'] == kind and a['scope'] == scope)
    return redline._assertion(declaration, target, resolved)


def tracked(content, rev, kind):
    """`content` with each run and bookmark marker in a w:ins or w:del of its own, as Docxodus writes a copied
    paragraph; a hyperlink stays around its runs."""
    wrap = rev.ins if kind == 'ins' else rev.dele
    return re.sub(r'<w:r>.*?</w:r>|<w:bookmark(?:Start|End) [^>]*/>', lambda m: wrap(m.group(0)), content)


def issue(number):
    return [c for c in cases() if c['issue'] == f'JSv4/Docxodus#{number}']


class FieldNesting(unittest.TestCase):
    def test_authored_redlines_store_whole_fields(self):
        for record in issue(1952):
            with self.subTest(case=record['id']):
                self.assertTrue(check(record, 'field-nesting', load(record['authored']))['passed'])

    def test_a_replaced_opener_with_a_begin_per_copy_never_ends(self):
        # Docxodus 99ed626e: the first entry as an inserted and a deleted copy, each opening the field.
        record = case('redline-contents-opener-first-entry')
        document = xml(record)
        paragraph = re.search(r'<w:p><w:pPr><w:pStyle w:val="TOC1"/>.*?</w:p>', document).group(0)
        properties = re.search(r'<w:pPr>.*?</w:pPr>', paragraph).group(0)
        content = paragraph[len('<w:p>') + len(properties):-len('</w:p>')]
        old = re.sub(r'</?w:del(?: [^>]*)?>', '', re.sub(r'<w:ins [^>]*>.*?</w:ins>', '', content)).replace('w:delText', 'w:t')
        new = re.sub(r'</?w:ins(?: [^>]*)?>', '', re.sub(r'<w:del [^>]*>.*?</w:del>', '', content))
        rev = redline_fixtures.Revisions(900)
        mark = lambda kind: properties.replace('</w:pPr>', f'<w:rPr>{rev.mark(kind)}</w:rPr></w:pPr>')
        mutant = package(record, document.replace(paragraph, f'<w:p>{mark("ins")}{tracked(new, rev, "ins")}</w:p>'
                                                             f'<w:p>{mark("del")}{tracked(old, rev, "del")}</w:p>'))
        self.assertEqual(views(mutant), views(load(record['authored'])))
        self.assertEqual(check(record, 'field-nesting', mutant)['findings'], [{'part': 'word/document.xml', 'problem': '1 fields never end'}])

    def test_a_stray_end_and_a_second_separate_are_found(self):
        record = case('redline-contents-opener-in-place-control')
        document = xml(record)
        end = '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
        separate = '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        mutant = package(record, document.replace('<w:p><w:r><w:t xml:space="preserve">Contents', f'<w:p>{end}<w:r><w:t xml:space="preserve">Contents', 1))
        self.assertEqual(check(record, 'field-nesting', mutant)['findings'],
                         [{'part': 'word/document.xml', 'index': 0, 'problem': 'end closes no field'}])
        doubled = package(record, document.replace(separate, separate + separate, 1))
        self.assertEqual([f['problem'] for f in check(record, 'field-nesting', doubled)['findings']],
                         ['separate outside a field or a second one'])

    def test_whole_fields_side_by_side_pass(self):
        # Each version's copy of a field, whole, one after the other: what a redline that replaces a paragraph
        # holding both ends of a field stores.
        record = case('redline-contents-opener-in-place-control')
        field = redline_fixtures.field(' DATE ', redline_fixtures.t('1 May'))
        rev = redline_fixtures.Revisions(900)
        body = redline_fixtures.p(rev.ins(field)) + redline_fixtures.p(rev.dele(field))
        document = re.sub(r'<w:body>.*<w:sectPr', '<w:body>' + body + '<w:sectPr', xml(record), flags=re.S)
        self.assertTrue(check(record, 'field-nesting', package(record, document))['passed'])


class BookmarkNames(unittest.TestCase):
    def test_authored_redlines_name_each_bookmark_once_and_have_every_reference(self):
        for record in issue(1951) + issue(1953):
            with self.subTest(case=record['id']):
                self.assertTrue(check(record, 'bookmark-names', load(record['authored']))['passed'])

    def test_a_heading_replaced_whole_with_a_bookmark_per_copy_names_it_twice(self):
        # Docxodus 99ed626e: the reworded heading as an inserted and a deleted copy, each keeping the bookmark.
        record = case('redline-bookmarked-heading-reworded')
        document = xml(record)
        heading = re.search(r'<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr>.*?</w:p>', document).group(0)
        rev = redline_fixtures.Revisions(900)
        props = lambda kind: f'<w:pPr><w:pStyle w:val="Heading1"/><w:rPr>{rev.mark(kind)}</w:rPr></w:pPr>'
        copy = lambda kind, number, text: (f'<w:p>{props(kind)}' + tracked(f'<w:bookmarkStart w:id="{number}" w:name="_RefClause"/>'
                                           + redline_fixtures.t(text) + f'<w:bookmarkEnd w:id="{number}"/>', rev, kind) + '</w:p>')
        mutant = package(record, document.replace(heading, copy('ins', 7, 'Acceptance testing') + copy('del', 8, 'Delivery of the widgets')))
        self.assertEqual(views(mutant), views(load(record['authored'])))
        self.assertEqual(check(record, 'bookmark-names', mutant)['findings'], [{'name': '_RefClause', 'problem': 'named by 2 bookmarks'}])

    def test_dropped_original_bookmarks_leave_deleted_entries_naming_nothing(self):
        # Docxodus 99ed626e: only the revised headings' bookmarks are kept; the deleted PAGEREF instructions name the originals.
        record = case('redline-contents-rebuilt-bookmark-names')
        document = re.sub(r'<w:del [^>]*><w:bookmark(?:Start|End) [^>]*/></w:del>', '', xml(record))
        document = re.sub(r'<w:ins [^>]*>(<w:bookmark(?:Start|End) [^>]*/>)</w:ins>', r'\1', document)
        findings = check(record, 'bookmark-names', package(record, document))['findings']
        self.assertEqual([f['reference'] for f in findings], ['_Toc100', '_Toc101'])

    def test_each_side_of_a_tracked_instruction_must_name_a_bookmark(self):
        # The authored redline changes each PAGEREF's name in place; the inserted name is checked as well as the deleted one.
        record = case('redline-contents-rebuilt-bookmark-names')
        mutant = package(record, xml(record).replace('PAGEREF _Toc200 ', 'PAGEREF _Toc999 ', 1))
        self.assertEqual(check(record, 'bookmark-names', mutant)['findings'],
                         [{'part': 'word/document.xml', 'reference': '_Toc999', 'kind': 'field'}])

    def test_an_unpaired_bookmark_and_a_dangling_link_are_found(self):
        record = case('redline-bookmarked-heading-edited-control')
        document = xml(record)
        unpaired = package(record, document.replace('<w:bookmarkEnd w:id="7"/>', ''))
        self.assertEqual(check(record, 'bookmark-names', unpaired)['findings'],
                         [{'part': 'word/document.xml', 'id': '7', 'problem': '1 starts and 0 ends'}])
        dangling = package(record, document.replace('w:anchor="_RefClause"', 'w:anchor="_RefMissing"'))
        self.assertEqual(check(record, 'bookmark-names', dangling)['findings'],
                         [{'part': 'word/document.xml', 'reference': '_RefMissing', 'kind': 'hyperlink'}])


    def test_a_text_box_written_twice_for_compatibility_names_its_bookmark_once(self):
        # Word writes a text box in mc:Choice (DrawingML) and again in mc:Fallback (VML); a reader takes one of the two,
        # so the fallback copy's bookmark is not a second bookmark of that name.
        record = case('redline-bookmarked-heading-edited-control')
        box = ('<w:txbxContent><w:p><w:bookmarkStart w:id="5" w:name="BoxNote"/>' + redline_fixtures.t('Boxed')
               + '<w:bookmarkEnd w:id="5"/></w:p></w:txbxContent>')
        body = ('<w:p><w:r><mc:AlternateContent><mc:Choice Requires="wps"><w:drawing><wp:anchor><a:graphic>'
                '<a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"><wps:wsp><wps:txbx>'
                + box + '</wps:txbx></wps:wsp></a:graphicData></a:graphic></wp:anchor></w:drawing></mc:Choice>'
                '<mc:Fallback><w:pict><v:shape><v:textbox>' + box + '</v:textbox></v:shape></w:pict></mc:Fallback>'
                '</mc:AlternateContent></w:r></w:p><w:p><w:hyperlink w:anchor="BoxNote">' + redline_fixtures.t('see the box')
                + '</w:hyperlink></w:p>')
        namespaces = ('xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape" xmlns:v="urn:schemas-microsoft-com:vml" '
                      'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
                      'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" ')
        document = re.sub(r'<w:body>.*<w:sectPr', lambda m: '<w:body>' + body + '<w:sectPr', xml(record), flags=re.S)
        document = document.replace('<w:document ', '<w:document ' + namespaces, 1)
        self.assertEqual(check(record, 'bookmark-names', package(record, document))['findings'], [])

    def test_an_external_link_fragment_names_no_bookmark(self):
        # A hyperlink with an r:id goes to its relationship's target; its w:anchor is a location in that target.
        record = case('redline-bookmarked-heading-edited-control')
        parts = members(record['authored'])
        link = ('<w:p><w:hyperlink r:id="rLink" w:anchor="section-2" w:history="1">' + redline_fixtures.t('the published guide')
                + '</w:hyperlink></w:p>')
        parts['word/document.xml'] = xml(record).replace('<w:sectPr', link + '<w:sectPr', 1).encode()
        parts['word/_rels/document.xml.rels'] = parts['word/_rels/document.xml.rels'].replace(
            b'</Relationships>', b'<Relationship Id="rLink" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" '
                                 b'Target="https://example.com/guide" TargetMode="External"/></Relationships>')
        self.assertEqual(check(record, 'bookmark-names', revisions.Package(parts))['findings'], [])


class ListStarts(unittest.TestCase):
    def test_a_paragraph_whose_list_is_zero_is_not_a_list_item(self):
        # w:numId 0 removes a paragraph's numbering (ECMA-376 Part 1, the w:numId element), as a paragraph does that turns off
        # the list its style gives it.
        record = case('redline-consolidate-list-item-edit-control')
        heading = '<w:p><w:r><w:t xml:space="preserve">Weekly safety drill'
        document = xml(record).replace(heading, '<w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="0"/></w:numPr></w:pPr>'
                                       + heading[len('<w:p>'):], 1)
        self.assertNotEqual(document, xml(record))
        self.assertTrue(check(record, 'list-starts', package(record, document), 'rejected')['passed'])

    def test_authored_redlines_satisfy_both_endpoints(self):
        for record in issue(1949):
            for scope in ('accepted', 'rejected'):
                with self.subTest(case=record['id'], scope=scope):
                    self.assertTrue(check(record, 'list-starts', load(record['authored']), scope)['passed'])

    def test_a_restart_no_paragraph_moves_to_is_lost(self):
        # Docxodus 99ed626e: the restart is copied under a new w:num, but no paragraph moves to it.
        for name in ('redline-consolidate-list-restart', 'redline-consolidate-list-restart-second-alike'):
            with self.subTest(case=name):
                record = case(name)
                document = re.sub(r'<w:pPrChange [^>]*>.*?</w:pPrChange>', '', xml(record))
                mutant = package(record, document.replace('<w:numId w:val="3"/>', '<w:numId w:val="1"/>' if name.endswith('restart')
                                                          else '<w:numId w:val="2"/>'))
                self.assertEqual(views(mutant), views(load(record['authored'])))
                result = check(record, 'list-starts', mutant, 'accepted')
                self.assertFalse(result['passed'])
                self.assertEqual({item[4] for item in result['observed']}, {'1'})
                self.assertTrue(check(record, 'list-starts', mutant, 'rejected')['passed'])

    def test_a_restart_on_the_first_of_two_definitions_alike_is_another_list(self):
        # A review finding on the Docxodus fix: the restart of the second list copied onto the first list's definition.
        record = case('redline-consolidate-list-restart-second-alike')
        numbering = xml(record, 'word/numbering.xml').replace('<w:num w:numId="3"><w:abstractNumId w:val="1"/>',
                                                              '<w:num w:numId="3"><w:abstractNumId w:val="0"/>')
        result = check(record, 'list-starts', package(record, numbering=numbering), 'accepted')
        self.assertEqual([item[2] for item in result['observed']], [1, 1, 1, 1, 1])
        self.assertFalse(result['passed'])

    def test_a_level_override_states_the_start_when_it_has_no_start_override(self):
        record = case('redline-consolidate-list-item-edit-control')
        numbering = xml(record, 'word/numbering.xml').replace(
            '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>',
            '<w:num w:numId="1"><w:abstractNumId w:val="0"/><w:lvlOverride w:ilvl="0"><w:lvl w:ilvl="0"><w:start w:val="3"/>'
            '<w:numFmt w:val="upperRoman"/></w:lvl></w:lvlOverride></w:num>')
        result = check(record, 'list-starts', package(record, numbering=numbering), 'rejected')
        self.assertEqual({(item[3], item[4]) for item in result['observed']}, {('upperRoman', '3')})


class RewrittenMarkup(unittest.TestCase):
    def test_rewriting_keeps_every_element_and_attribute(self):
        record = case('redline-rewritten-definitions')
        for name in ('word/styles.xml', 'word/numbering.xml'):
            with self.subTest(part=name):
                left, right = (members(record['inputs'][i])[name].decode() for i in (0, 1))
                self.assertNotEqual(left, right)
                self.assertEqual(redline_fixtures.rewritten_markup(left), right)
                canonical = lambda text: [(e.tag, sorted(e.attrib.items())) for e in ET.fromstring(text).iter()]
                self.assertEqual(canonical(left), canonical(right))
                self.assertIn('w:val="decimal"' if 'numbering' in name else 'w:styleId="Normal" w:default="1" w:type="paragraph"', right)

    def test_text_content_is_refused(self):
        with self.assertRaises(ValueError):
            redline_fixtures.rewritten_markup('<w:t>text</w:t>')


if __name__ == '__main__':
    unittest.main()
