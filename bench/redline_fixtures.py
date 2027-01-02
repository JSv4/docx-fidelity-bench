"""Author the redline-track corpus: document pairs, expected results and correct redlines.

Every package is built here from literal text and original OOXML; no input documents, templates or
product test code are imported. For each case the generator writes the inputs, the documents a
correct operation must reproduce (accept-all equals the revised document, reject-all equals the
original), and an authored redline that is correct by construction. The authored redline is the
calibration candidate: it must score 100, which shows the scorer can be satisfied.
"""
from __future__ import annotations

import hashlib
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from .redline import RUN_TOGGLES, RUN_VALUED
from .fixtures import png, PACKAGE_LINK_TARGET, PACKAGE_SHAPES, package_shape, custom_xml_link, comment_view_cases, comment_view_mark, comment_view_note, comment_view_wrapper, duplicate_comment_cases, consolidated_field_cases, comment_identity_cases, removed_comment_cases, note_insertion_cases, bookmark_reviewer_cases, bookmark_review_container, bookmark_conflict_cases, complex_field as field

ROOT = Path(__file__).resolve().parents[1]
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
W15 = 'http://schemas.microsoft.com/office/word/2012/wordml'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
FONT = 'Liberation Serif'
AUTHOR = 'Bench'
DATE = '2026-01-01T00:00:00Z'
SUITE = {'id': 'redline-v74', 'version': 74}
NAMESPACES = (f'xmlns:w="{W}" xmlns:r="{R}" xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" '
              'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" '
              'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" mc:Ignorable="w14"')
SECTION = '<w:sectPr>{refs}<w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/></w:sectPr>'
CLOSING = 'Closing line remains unchanged.'
STYLE_NORMAL = '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
STYLE_TOC = '<w:style w:type="paragraph" w:styleId="TOC1"><w:name w:val="toc 1"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/></w:style>'


def styles_part(extra=''):
    return (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" '
            f'w:eastAsia="{FONT}" w:cs="{FONT}"/><w:sz w:val="22"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
            f'<w:spacing w:after="120"/></w:pPr></w:pPrDefault></w:docDefaults>{STYLE_NORMAL}{extra}</w:styles>')


class Revisions:
    """Revision markup with document-unique ids, as a correct redline writes it."""

    def __init__(self, start=100):
        self.next = start

    def attrs(self, author):
        self.next += 1
        return f'w:id="{self.next}" w:author={quoteattr(author)} w:date="{DATE}"'

    def ins(self, content, author=AUTHOR):
        return f'<w:ins {self.attrs(author)}>{content}</w:ins>'

    def dele(self, content, author=AUTHOR):
        content = content.replace('<w:t ', '<w:delText ').replace('<w:t>', '<w:delText>').replace('</w:t>', '</w:delText>')
        content = content.replace('<w:instrText', '<w:delInstrText').replace('</w:instrText>', '</w:delInstrText>')
        return f'<w:del {self.attrs(author)}>{content}</w:del>'

    def mark(self, kind, author=AUTHOR):
        return f'<w:{kind} {self.attrs(author)}/>'


def t(text, props=''):
    return f'<w:r>{"<w:rPr>" + props + "</w:rPr>" if props else ""}<w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def p(content='', props='', mark='', para_id=None):
    identity = f' w14:paraId="{para_id}"' if para_id else ''
    rpr = f'<w:rPr>{mark}</w:rPr>' if mark else ''
    ppr = f'<w:pPr>{props}{rpr}</w:pPr>' if props or rpr else ''
    return f'<w:p{identity}>{ppr}{content}</w:p>'



def bookmark(start, identifier, name=None):
    return f'<w:bookmarkStart w:id="{identifier}" w:name="{name}"/>' if start else f'<w:bookmarkEnd w:id="{identifier}"/>'


def comment_marks(kind, identifier):
    if kind == 'reference':
        return f'<w:r><w:commentReference w:id="{identifier}"/></w:r>'
    return f'<w:comment{kind[0].upper() + kind[1:]} w:id="{identifier}"/>'


def comment(identifier, text, para_id=None):
    return (f'<w:comment w:id="{identifier}" w:author="Reviewer" w:date="{DATE}" w:initials="RV">'
            + p('<w:r><w:annotationRef/></w:r>' + t(text), para_id=para_id) + '</w:comment>')


def sdt(blocks, tag, identifier=4100):
    return f'<w:sdt><w:sdtPr><w:alias w:val="{tag}"/><w:tag w:val="{tag}"/><w:id w:val="{identifier}"/></w:sdtPr><w:sdtContent>{blocks}</w:sdtContent></w:sdt>'


def custom_block(blocks, element):
    return f'<w:customXml w:element="{element}">{blocks}</w:customXml>'


def table(rows, widths=(4680, 4680), row_props=None):
    grid = ''.join(f'<w:gridCol w:w="{x}"/>' for x in widths)
    body = ''
    for index, cells in enumerate(rows):
        trpr = f'<w:trPr>{row_props[index]}</w:trPr>' if row_props and row_props[index] else ''
        body += '<w:tr>' + trpr + ''.join(f'<w:tc><w:tcPr><w:tcW w:w="{x}" w:type="dxa"/></w:tcPr>{c}</w:tc>' for x, c in zip(widths, cells)) + '</w:tr>'
    borders = ''.join(f'<w:{s} w:val="single" w:sz="4" w:space="0" w:color="444444"/>' for s in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'))
    return f'<w:tbl><w:tblPr><w:tblW w:w="{sum(widths)}" w:type="dxa"/><w:tblBorders>{borders}</w:tblBorders><w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid>{grid}</w:tblGrid>{body}</w:tbl>'


def zip_write(path, parts):
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, 'w', compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for name, payload in sorted(parts.items()):
            item = ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            item.compress_type = ZIP_DEFLATED
            item.external_attr = 0o100644 << 16
            item.create_system = 3  # Unix, as on Linux CI; ZipInfo otherwise records the host OS
            archive.writestr(item, payload.encode() if isinstance(payload, str) else payload)


def package(path, body, styles=None, header=None, comments=None, footnotes=None, settings_extra='', comments_extended=None, strict=False, people=None,
            relations_extra=(), content_types_extra='', extra_parts=None, section=None):
    """One minimal, valid WordprocessingML package. Optional story parts take literal XML.

    `relations_extra` appends main-document relationships as (id, type, target) or
    (id, type, target, 'External'); `content_types_extra` adds literal Default/Override elements;
    `extra_parts` adds literal parts. Package-shape cases use them to write deliberate defects."""
    relations = [('rStyles', 'styles', 'styles.xml'), ('rSettings', 'settings', 'settings.xml')]
    overrides = [('/word/document.xml', 'document.main'), ('/word/styles.xml', 'styles'), ('/word/settings.xml', 'settings')]
    refs = ''
    parts = {}
    if people is not None:
        parts['word/people.xml'] = f'<w15:people xmlns:w15="{W15}">{people}</w15:people>'
        relations.append(('rPeople', 'http://schemas.microsoft.com/office/2011/relationships/people', 'people.xml'))
        overrides.append(('/word/people.xml', 'people'))
    if header is not None:
        parts['word/header1.xml'] = f'<w:hdr {NAMESPACES}>{header}</w:hdr>'
        relations.append(('rHeader', 'header', 'header1.xml'))
        overrides.append(('/word/header1.xml', 'header'))
        refs = '<w:headerReference w:type="default" r:id="rHeader"/>'
    if comments is not None:
        parts['word/comments.xml'] = f'<w:comments {NAMESPACES}>{comments}</w:comments>'
        relations.append(('rComments', 'comments', 'comments.xml'))
        overrides.append(('/word/comments.xml', 'comments'))
    if comments_extended is not None:
        parts['word/commentsExtended.xml'] = f'<w15:commentsEx xmlns:w15="{W15}">{comments_extended}</w15:commentsEx>'
        relations.append(('rCommentsEx', 'http://schemas.microsoft.com/office/2011/relationships/commentsExtended', 'commentsExtended.xml'))
        overrides.append(('/word/commentsExtended.xml', 'commentsExtended'))
    if footnotes is not None:
        separators = ('<w:footnote w:type="separator" w:id="-1"><w:p><w:r><w:separator/></w:r></w:p></w:footnote>'
                      '<w:footnote w:type="continuationSeparator" w:id="0"><w:p><w:r><w:continuationSeparator/></w:r></w:p></w:footnote>')
        parts['word/footnotes.xml'] = f'<w:footnotes {NAMESPACES}>{separators}{footnotes}</w:footnotes>'
        relations.append(('rFootnotes', 'footnotes', 'footnotes.xml'))
        overrides.append(('/word/footnotes.xml', 'footnotes'))
    relations.extend(relations_extra)
    parts.update(extra_parts or {})
    parts['word/document.xml'] = f'<w:document {NAMESPACES}><w:body>{body}{section if section is not None else SECTION.format(refs=refs)}</w:body></w:document>'
    parts['word/styles.xml'] = styles if styles is not None else styles_part()
    parts['word/settings.xml'] = (f'<w:settings xmlns:w="{W}">{settings_extra}<w:compat><w:compatSetting w:name="compatibilityMode" '
                                  'w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat></w:settings>')
    parts['word/_rels/document.xml.rels'] = ('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                                             + ''.join(f'<Relationship Id="{i}" Type="{k if "://" in k else R + "/" + k}" Target={quoteattr(target)}'
                                                       + ''.join(f' TargetMode="{m}"' for m in mode) + '/>' for i, k, target, *mode in relations)
                                             + '</Relationships>')
    parts['_rels/.rels'] = ('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                            f'<Relationship Id="rDocument" Type="{R}/officeDocument" Target="word/document.xml"/></Relationships>')
    parts['[Content_Types].xml'] = ('<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                                    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                                    '<Default Extension="xml" ContentType="application/xml"/>' + content_types_extra
                                    + ''.join(f'<Override PartName="{n}" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.{k}+xml"/>' for n, k in overrides)
                                    + '</Types>')
    if strict:
        parts = {name: xml.replace(W, 'http://purl.oclc.org/ooxml/wordprocessingml/main')
                 .replace(R, 'http://purl.oclc.org/ooxml/officeDocument/relationships')
                 for name, xml in parts.items()}
    zip_write(path, parts)


# Comparisons LibreOffice 25.8.7.3 cannot make, established by running the authored redlines. A
# declared-ineligible comparison is not applied; the run fails as unmeasured if the calibration
# disagrees with this table in either direction.
LIBREOFFICE_INELIGIBLE = {
    **{'redline-revised-stories-' + shape: (('accepted', 'rejected') if shape in {'first-page', 'latent-first-page'} else ('accepted',),
       'LibreOffice 25.8.7.3 retains a deleted empty boundary paragraph and its running-story section after authored Accept All; First-story rejection also materializes extra empty header references. Independent endpoints, flags, exact review stories, and SDK validity remain mandatory')
       for shape in ('rewrite', 'first-page', 'latent-first-page', 'default-after-first', 'retained-control')},
    **{'redline-retained-section-' + shape: ((endpoint,),
       'LibreOffice 25.8.7.3 retains an empty paragraph and its section/footer binding when resolving the independently authored whole-paragraph boundary replacement; independent markup endpoints and SDK checks remain mandatory')
       for shape, endpoint in (('add', 'rejected'), ('remove', 'accepted'))},
    **{'redline-inserted-section-' + story: (('rejected',),
       'LibreOffice 25.8.7.3 retains the inserted empty section after rejecting its authored paragraph revisions, including an empty paragraph and running-story bindings; independent markup endpoints, exact review-story text and SDK checks remain mandatory')
       for story in ('header', 'footer')},
    **{'redline-textbox-geometry' + suffix: (('accepted', 'rejected'),
       'LibreOffice 25.8.7.3 retains an extra empty paragraph after resolving the authored whole textbox-carrier replacement; independent markup, exact VML geometry/text and SDK checks remain mandatory')
       for suffix in ('', '-control')},
    **{'redline-visible-atom-' + kind: (('accepted',),
       'LibreOffice 25.8.7.3 resolves the schema-valid authored page/column-break deletion but keeps the break and splits the paragraph; independent markup, exact native atoms, schema and LibreOffice rejection remain mandatory')
       for kind in ('page', 'column')},
    'redline-visible-atom-symbol': (('rejected',),
        'LibreOffice 25.8.7.3 imports trailing Birch text under the source Symbol font as five w:sym carriers, while authored rejection keeps w:t; its text-only view omits those symbols. Independent markup, exact native atom/font/char, schema and LibreOffice acceptance remain mandatory'),
    **{'redline-revision-owner-' + name: (('accepted', 'rejected'),
       'LibreOffice 25.8.7.3 does not resolve the schema-valid authored insertion containing a deletion: accept retains and joins the proposal to the closing paragraph, and reject retains the proposal; raw insertion/deletion, people, schema and benchmark-markup round trips remain mandatory')
       for name in ('namesake-account', 'unattributed-name')},
    **{'redline-table-column-widths-' + shape: (('accepted', 'rejected'),
       'LibreOffice 25.8.7.3 exposes zero revisions in the schema-valid authored table-property-only width edit; independent resolved widths, registry count and schema checks remain mandatory')
       for shape in ('full', 'partial')},
    **{'redline-reviewer-bookmark-' + kind: (('accepted', 'rejected'),
       'LibreOffice exposes zero revisions for the authored bookmark-only removal/movement; semantic, reviewer and schema checks remain mandatory')
       for kind in ('move-and-remove', 'single-remove-control')},
    **{case: (('accepted', 'rejected'),
       'LibreOffice 25.8.7.3 exposes zero revisions for the authored section-property-only change; independent markup endpoints, the declared section assertions, revision count and SDK checks remain mandatory')
       for case in ('redline-section-orientation-default', 'redline-section-orientation-stated-control',
                    'redline-inline-section-orientation-default', 'redline-section-title-page-off',
                    'redline-section-title-page-off-stated-control', 'redline-section-page-width-runs')},
    **{case: (('accepted', 'rejected'),
       'LibreOffice 25.8.7.3 exposes zero revisions for the authored section-property-only change; independent markup endpoints, section flags and SDK checks remain mandatory')
       for case in ('redline-inline-title-page-off', 'redline-inline-title-page-off-margin-control')},
    'redline-mark-size-text': (('accepted', 'rejected'),
        'LibreOffice 25.8.7.3 exposes zero revisions for the authored mark-only change on a text paragraph; independent markup endpoints, declared marks, revision count and SDK checks remain mandatory'),
    'redline-cell-mark-size': (('accepted', 'rejected'),
        'LibreOffice 25.8.7.3 exposes zero revisions for the authored mark-only change on an empty paragraph in a table cell; independent markup endpoints, declared marks, revision count and SDK checks remain mandatory'),
    **{f'redline-untyped-{story}-changed': (('accepted', 'rejected'),
       f'LibreOffice 25.8.7.3 does not import a {story} reference without w:type, so neither document shows the {story} and the authored redline exposes zero revisions; independent markup endpoints, the section story, revision count and SDK checks remain mandatory')
       for story in ('header', 'footer')},
    **{case: (('accepted',),
       'LibreOffice 25.8.7.3 keeps an empty paragraph and its section break when accepting the authored deleted paragraph that holds the break, so its accepted document has two sections; independent markup endpoints, section stories, revision count and SDK checks remain mandatory')
       for case in ('redline-removed-break-inherited-header', 'redline-removed-break-inherited-footer',
                    'redline-removed-break-named-header-control', 'redline-removed-break-deleted-paragraph-control')},
    **{'redline-break-paragraph-' + shape: (('accepted',),
       'LibreOffice 25.8.7.3 keeps the section break on the authored deleted paragraph or paragraph mark when accepting, with an empty paragraph or the merged paragraphs apart, so its accepted document has two sections; independent markup endpoints, section stories, section boundaries and values, and SDK checks remain mandatory')
       for shape in ('merged', 'kept-merge-control', 'moved', 'kept-move-control', 'split', 'kept-split-control')},
    'redline-control-row-moves-on': (('rejected',),
        'LibreOffice 25.8.7.3 rewrites table-level content controls on load and save: after rejecting the authored redline it writes the last row without the control its load of the original keeps, so the text views differ only in that path; independent markup endpoints, table state, revision count and SDK checks remain mandatory'),
    **{case: (('rejected',), 'LibreOffice keeps the comment whose markers are in rejected insertion revisions; independent markup endpoints, reviewer projections, revision count and SDK checks remain mandatory')
       for case in ('redline-consolidate-comment-beside-edit', 'redline-consolidate-comment-other-paragraph-control',
                    'redline-consolidate-comment-in-table', 'redline-consolidate-comment-in-table-control')},
    **{case: (('accepted', 'rejected'), 'LibreOffice 25.8.7.3 exposes zero revisions for the authored table-property change and bookmark insertion; independent markup endpoints, reviewer projections, revision count and SDK checks remain mandatory')
       for case in ('redline-consolidate-table-format-bookmark', 'redline-consolidate-bookmark-table-format',
                    'redline-consolidate-table-format-outside-bookmark-control')},
    'redline-consolidated-note-prefix': (('rejected',),
        'LibreOffice leaves an empty first paragraph when rejecting the authored inserted paragraph; note contents and all other views calibrate'),
    'redline-removed-comment-body-edited': (('accepted',),
        'LibreOffice retains the removed comment after accepting its deletion markers'),
    'redline-removed-comment-body-unchanged-control': (('accepted', 'rejected'),
        'LibreOffice exposes zero revisions for comment-marker changes without a text edit'),
    **{'redline-comment-reply-' + kind: (('accepted', 'rejected'),
       'LibreOffice exposes zero revisions for an added reply whose markers are the only change, and keeps the reply on reject')
       for kind in ('id-less-root', 'renumbered-root', 'root-para-id-control')},
    **{'redline-comment-identity-' + kind:
       (('accepted', 'rejected') if kind == 'replaced-id' else ('rejected',),
        'LibreOffice retains comment definitions after their insertion/deletion markers are resolved; independent markup and schema checks remain required')
       for kind in ('reused-id', 'replaced-id', 'distinct-control', 'reviewer-collision', 'reviewer-identical', 'reviewer-control')},
    **{'redline-duplicate-comment-' + wrapper + suffix: (('accepted', 'rejected'),
       'LibreOffice retains both revision-scoped comments and an empty paragraph after resolving the replaced wrapper copies')
       for wrapper in ('sdt', 'customxml') for suffix in ('', '-control')},
    'redline-comment-add-customxml': (('accepted', 'rejected'), 'LibreOffice retains both revision-scoped comments and an empty paragraph after resolving the replaced paragraph/wrapper copies'),
    'redline-comment-remove-sdt': (('accepted', 'rejected'), 'LibreOffice retains both revision-scoped comments and an empty paragraph after resolving the replaced paragraph/wrapper copies'),
    'redline-reviewer-added-comment': (('rejected',), 'LibreOffice keeps the comment whose markers are in rejected insertion revisions'),
    'redline-field-result-beside-edit': (('accepted',), 'LibreOffice recomputes a PAGEREF result on import and ignores revisions inside it'),
    'redline-field-result-end-control': (('accepted', 'rejected'), 'LibreOffice recomputes a PAGEREF result on import and ignores revisions inside it'),
    'redline-field-result-tab-control': (('accepted', 'rejected'), 'LibreOffice recomputes a PAGEREF result on import and ignores revisions inside it'),
    'redline-comment-straddles-sdt': (('accepted', 'rejected'), 'LibreOffice keeps a comment whose markers lie in resolved revisions and leaves an empty paragraph where a replaced wrapper copy is removed'),
    'redline-comment-straddles-customxml': (('accepted', 'rejected'), 'LibreOffice keeps a comment whose markers lie in resolved revisions and leaves an empty paragraph where a replaced wrapper copy is removed'),
    'redline-comment-para-id-collision': (('accepted', 'rejected'), 'LibreOffice keeps a comment whose markers lie in resolved revisions and leaves an empty paragraph where a replaced wrapper copy is removed'),
    'redline-wrapper-para-id-copies': (('accepted', 'rejected'), 'LibreOffice keeps a comment whose markers lie in resolved revisions and leaves an empty paragraph where a replaced wrapper copy is removed'),
    'redline-comment-para-id-control': (('accepted', 'rejected'), 'LibreOffice keeps a comment whose markers lie in resolved revisions and leaves an empty paragraph where a replaced wrapper copy is removed'),
    'redline-boundary-bookmark-compare-tbl': (('accepted', 'rejected'), 'LibreOffice has no tracked bookmark changes; the authored redline exposes zero revisions'),
    'redline-boundary-bookmark-compare-tr': (('accepted', 'rejected'), 'LibreOffice has no tracked bookmark changes; the authored redline exposes zero revisions'),
    'redline-header-bookmark-only': (('accepted', 'rejected'), 'LibreOffice has no tracked bookmark changes; the redline holds no revision it can see'),
    'redline-body-bookmark-only-control': (('accepted', 'rejected'), 'LibreOffice has no tracked bookmark changes; the redline holds no revision it can see'),
}


# Authored 1421 calibration: LibreOffice keeps both whole-equation alternatives after either resolution.
# Keep independent OOXML/source-order and SDK checks mandatory; this is not a candidate-specific exemption.
for _case in ('redline-tab-equation', 'redline-tab-equation-control',
              'redline-tab-equation-consolidate', 'redline-tab-equation-consolidate-control',
              'redline-field-source-text', 'redline-field-source-text-control'):
    LIBREOFFICE_INELIGIBLE[_case] = (('accepted', 'rejected'),
        'LibreOffice 25.8.7.3 retains both whole-equation alternatives in the authored redline after accept and reject')
LIBREOFFICE_INELIGIBLE['redline-captured-field-source'] = (('rejected',),
    'LibreOffice 25.8.7.3 drops the tab from the authored unfinished instruction-only field on reject')
LIBREOFFICE_INELIGIBLE['redline-textbox-marker-gap'] = (('accepted', 'rejected'),
    'LibreOffice 25.8.7.3 retains an extra empty paragraph after resolving the independently authored whole textbox-carrier replacement')
LIBREOFFICE_INELIGIBLE['redline-shared-drawing-source'] = (('accepted', 'rejected'),
    'LibreOffice 25.8.7.3 retains an extra empty paragraph after resolving the authored whole drawing-carrier replacement')
LIBREOFFICE_INELIGIBLE['redline-contents-rebuilt-bookmark-names'] = (('accepted', 'rejected'),
    'LibreOffice 25.8.7.3 reads no revision in the authored redline, whose only changes are deleted and inserted bookmarks and '
    'PAGEREF instruction text, and its text view has no bookmarks; independent markup endpoints, the stored-bookmark check and '
    'SDK validity remain mandatory. Docxodus 99ed626e and the #1941-#1953 fix head 94150efa both replace each contents entry '
    'whole where the authored redline tracks only the PAGEREF name, and LibreOffice Reject All of either leaves an extra '
    'empty paragraph after the contents, so a candidate passing this case does so with LibreOffice not compared')
LIBREOFFICE_INELIGIBLE['redline-contents-opener-own-paragraph'] = (('rejected',),
    'LibreOffice 25.8.7.3 drops the contents\' own opening paragraph when it rejects the authored change of the field '
    'instruction; independent markup endpoints, the stored-field check and SDK validity remain mandatory')
LIBREOFFICE_INELIGIBLE['redline-contents-both-ends-replaced-control'] = (('rejected',),
    'LibreOffice 25.8.7.3 ends its index before the restored last entry when it rejects the authored whole replacement of '
    'the paragraph holding the field\'s end, leaves an empty paragraph in the index and recomputes that entry\'s PAGEREF; '
    'independent markup endpoints, the stored-field check and SDK validity remain mandatory')
LIBREOFFICE_INELIGIBLE['redline-field-part-delete-tracked-control'] = (('accepted', 'rejected'),
    'LibreOffice 25.8.7.3 ignores revisions inside a field result, so it exposes zero revisions in the authored deletion of the '
    'REF result\'s last word; independent markup endpoints and SDK checks remain mandatory')




class Corpus:
    def __init__(self, root):
        self.root = root
        self.cases = []
        self.generator = {'path': 'bench/redline_fixtures.py', 'sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}

    def file(self, case_id, name, **document):
        path = self.root / 'fixtures' / 'redline' / case_id / (name + '.docx')
        package(path, **document)
        return {'path': path.relative_to(self.root).as_posix(), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}

    def add(self, case_id, category, kind, issue, description, operation, inputs, expected, authored, assertions=(), assets=None):
        ineligible, reason = LIBREOFFICE_INELIGIBLE.get(case_id, ((), None))
        libreoffice = {key: key not in ineligible for key in expected}
        if reason:
            libreoffice['note'] = reason
        self.cases.append({
            'id': case_id, 'version': 1, 'category': category, 'kind': kind, 'issue': issue,
            'description': description, 'operation': operation, 'inputs': inputs, 'expected': expected,
            'authored': authored, 'assertions': list(assertions), 'libreoffice': libreoffice,
            'rights': {'author': 'John Scrudato IV', 'license': 'MIT', 'origin': 'Authored by bench/redline_fixtures.py in this repository',
                       'assets': assets or 'All text is generated here; no images or embedded font files'},
            'generator': self.generator})

    def compare(self, case_id, category, kind, issue, description, left, right, redline, assertions=(), assets=None):
        """A two-way case: accept-all of a correct redline equals right, reject-all equals left."""
        a = self.file(case_id, 'left', **left)
        b = self.file(case_id, 'right', **right)
        c = self.file(case_id, 'authored-redline', **redline)
        self.add(case_id, category, kind, issue, description, 'compare',
                 [dict(a, role='left'), dict(b, role='right')], {'accepted': b, 'rejected': a}, c, assertions, assets)


def untracked(*texts, story='body'):
    return {'type': 'untracked-text', 'version': 1, 'scope': 'redline', 'story': story, 'texts': list(texts)}


def paragraph_count(count, scope='redline'):
    return {'type': 'paragraph-count', 'version': 1, 'scope': scope, 'story': 'body', 'count': count}


def generate():
    corpus = Corpus(ROOT)
    fields(corpus)
    sdt_fields(corpus)
    comments(corpus)
    para_ids(corpus)
    header_bookmarks(corpus)
    folds(corpus)
    styles(corpus)
    rejects(corpus)
    consolidate(corpus)
    table_boundary_bookmarks(corpus)
    identity(corpus)
    inline_custom_xml(corpus)
    comment_views(corpus)
    duplicate_comments(corpus)
    consolidated_fields(corpus)
    comment_identities(corpus)
    removed_comments(corpus)
    inserted_notes(corpus)
    reviewer_bookmarks(corpus)
    bookmark_conflicts(corpus)
    reply_parents(corpus)
    semantic_limits(corpus)
    column_widths(corpus)
    pending_grid_columns(corpus)
    block_insertions(corpus)
    mixed_run_edits(corpus)
    tracked_column_gaps(corpus)
    revision_ownership(corpus)
    move_range_membership(corpus)
    external_links(corpus)
    package_shapes(corpus)
    visible_atom_edits(corpus)
    inline_control_rewrites(corpus)
    moved_from_text(corpus)
    atomic_source_positions(corpus)
    textbox_geometry(corpus)
    composed_bookmark_deltas(corpus)
    regrouped_textbox_markers(corpus)
    weak_replacement_anchors(corpus)
    field_default_spacing(corpus)
    complete_rewrites(corpus)
    inserted_section_stories(corpus)
    retained_section_boundaries(corpus)
    revised_stories_deleted_boundary(corpus)
    alternate_textbox_edits(corpus)
    header_textbox_redlines(corpus)
    default_spacing_history(corpus)
    cell_revision_shapes(corpus)
    cell_revision_geometry(corpus)
    struck_cell_deletions(corpus)
    math_control_revisions(corpus)
    missing_default_spacing(corpus)
    strict_rejects(corpus)
    strict_chart_parts(corpus)
    deleted_textbox_text(corpus)
    picture_bullet_lists(corpus)
    mixed_section_stories(corpus)
    strict_values(corpus)
    tab_break_edits(corpus)
    shared_header_removal(corpus)
    revision_part_two_stories(corpus)
    inline_title_page(corpus)
    section_change_values(corpus)
    format_only_run_formatting(corpus)
    paragraph_mark_formatting(corpus)
    indented_copies(corpus)
    cell_formatting(corpus)
    untyped_story_references(corpus)
    content_control_rows(corpus)
    removed_section_breaks(corpus)
    numbered_entries(corpus)
    cached_reference_results(corpus)
    labelled_entries_with_edit(corpus)
    field_edge_edits(corpus)
    unkept_note_citations(corpus)
    edited_moves(corpus)
    rewritten_clauses(corpus)
    section_break_paragraph_shapes(corpus)
    content_control_changes(corpus)
    content_control_consolidation(corpus)
    reviewer_markers(corpus)
    identical_pending_inputs(corpus)
    reindented_definitions(corpus)
    rewritten_definitions(corpus)
    consolidated_list_restarts(corpus)
    contents_openers(corpus)
    reworded_bookmarked_headings(corpus)
    rebuilt_contents_bookmarks(corpus)
    moved_bookmarks(corpus)
    restyled_deleted_endings(corpus)
    reformatted_insertions(corpus)
    deleted_moved_tables(corpus)
    respelled_spaces(corpus)
    inline_control_edges(corpus)
    empty_controls_and_equation_links(corpus)
    renumbered_pictures(corpus)
    registry ={'schema': 1, 'suite': dict(SUITE, cases=[c['id'] for c in corpus.cases]), 'cases': corpus.cases}
    target = ROOT / 'fixtures' / 'redline' / 'manifest.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(registry, indent=2) + '\n', newline='\n')
    return registry


def weak_replacement_anchors(corpus):
    """An unrelated leading rewrite must not acquire correspondence from function words."""
    old = 'Daylight guides polish the copper compass before closing the cabin.'
    new = 'Evening porters arrange the willow baskets before opening the depot.'
    middle_old = 'The steward records a quiet inspection beside the western gate.'
    middle_new = 'The clerk records a red ledger beside the eastern quay.'
    last_old = 'At dusk the ropes cover the crates and the cart returns inland.'
    last_new = 'At dawn the cranes carry the barrels and the barge leaves seaward.'
    variants = [(interior, crossing, '') for interior in (False, True) for crossing in (False, True)]
    variants += [(False, False, 'left'), (False, False, 'right')]
    for interior, crossing, compound in variants:
        name = 'redline-weak-replacement-' + ('interior' if interior else 'final') + ('-crossing' if crossing else '') + ('-compound-' + compound if compound else '')
        left = [old, middle_old + (' Saffron cargo' if crossing else ''), last_old]
        right = [new, middle_new, ('Saffron cargo ' if crossing else '') + last_new]
        if compound:
            left[0] = left[0].replace('before closing', 'before-closing')
            if compound == 'right':
                left, right = right, left
        rev = Revisions()
        tracked = p(rev.ins(t(right[0])), mark=rev.mark('ins')) + p(rev.dele(t(left[0])), mark=rev.mark('del'))
        tracked += ''.join(p(rev.ins(t(b)) + rev.dele(t(a))) for a, b in zip(left[1:], right[1:]))
        if interior:
            left.append(CLOSING); right.append(CLOSING); tracked += p(t(CLOSING))
        corpus.compare(name, 'revisions', 'reproducer', 'JSv4/Docxodus#1526',
                       'A weakly related leading rewrite stays in complete revision spans beside an edited paragraph'
                       + (' and a real later paragraph crossing' if crossing else ''),
                       {'body': ''.join(p(t(x)) for x in left)}, {'body': ''.join(p(t(x)) for x in right)},
                       {'body': tracked},
                       [{'type': 'revision-text', 'version': 1, 'scope': 'redline', 'kind': 'del', 'text': left[0]},
                        paragraph_count(len(left), 'accepted'), paragraph_count(len(left), 'rejected')])

    retained = 'Copper instruments remain under the watch of the harbor steward. '
    rev = Revisions()
    corpus.compare('redline-weak-replacement-retained-control', 'revisions', 'control', 'JSv4/Docxodus#1526',
                   'A strong retained sentence still supports a fine-grained paragraph edit',
                   {'body': p(t(retained + 'Cabin shutters close.')) + p(t(CLOSING))},
                   {'body': p(t(retained + 'Depot shutters close.')) + p(t(CLOSING))},
                   {'body': p(t(retained) + rev.dele(t('Cabin')) + rev.ins(t('Depot')) + t(' shutters close.')) + p(t(CLOSING))},
                   [untracked(retained, CLOSING), paragraph_count(2)])
    rev = Revisions()
    corpus.compare('redline-weak-replacement-unrelated-control', 'revisions', 'control', 'JSv4/Docxodus#1526',
                   'Completely unrelated interior paragraphs remain whole insertions and deletions',
                   {'body': p(t('Copper compass.')) + p(t(CLOSING))},
                   {'body': p(t('Willow baskets.')) + p(t(CLOSING))},
                   {'body': p(rev.ins(t('Willow baskets.')), mark=rev.mark('ins'))
                            + p(rev.dele(t('Copper compass.')), mark=rev.mark('del')) + p(t(CLOSING))},
                   [untracked(CLOSING), paragraph_count(3)])
    for merge in (False, True):
        rev = Revisions()
        first, second = 'Copper instruments', ' remain beside the quay.'
        joined = p(t(first + second)) + p(t(CLOSING))
        split = p(t(first)) + p(t(second)) + p(t(CLOSING))
        corpus.compare('redline-weak-replacement-' + ('merge' if merge else 'split') + '-control',
                       'revisions', 'control', 'JSv4/Docxodus#1526', 'An intentional paragraph boundary edit preserves retained text',
                       {'body': split if merge else joined}, {'body': joined if merge else split},
                       {'body': p(t(first), mark=rev.mark('del' if merge else 'ins')) + p(t(second)) + p(t(CLOSING))},
                       [untracked(first, second, CLOSING), paragraph_count(2 if merge else 3, 'accepted'),
                        paragraph_count(3 if merge else 2, 'rejected')])


def regrouped_textbox_markers(corpus):
    """A removed point between unchanged shapes, with and without carrier regrouping."""
    def shape(text, offset):
        return ('<v:shape xmlns:v="urn:schemas-microsoft-com:vml" '
                f'style="position:absolute;margin-left:{offset}pt;margin-top:18pt;width:90pt;height:40pt" '
                'coordsize="21600,21600" path="m,l,21600r21600,l21600,xe" strokecolor="#226688" fillcolor="#eef6f8">'
                '<v:textbox><w:txbxContent>' + p(t(text)) + '</w:txbxContent></v:textbox></v:shape>')
    def pict(shapes):
        return '<w:r><w:pict>' + shapes + '</w:pict></w:r>'
    first, second = shape('Spruce first.', 0), shape('Spruce second.', 120)
    start, end = bookmark(True, 29, 'SpruceGap'), bookmark(False, 29)
    spacing = '<w:spacing w:after="1200"/>'
    for control in (False, True):
        case_id = 'redline-textbox-marker-gap' + ('-control' if control else '')
        old = pict(first) + start + end + pict(second) + t(' Spruce old ledger.')
        new = (pict(first) + pict(second) if control else pict(first + second)) + t(' Spruce new ledger.')
        rev = Revisions()
        if control:
            tracked = p(pict(first) + rev.dele(start) + rev.dele(end) + pict(second) + t(' Spruce ')
                        + rev.dele(t('old')) + rev.ins(t('new')) + t(' ledger.'), props=spacing)
        else:
            tracked = p(rev.dele(old), props=spacing, mark=rev.mark('del')) + p(rev.ins(new), props=spacing, mark=rev.mark('ins'))
        assertions = [untracked(CLOSING)]
        for scope, content in (('rejected', old), ('accepted', new)):
            root = ET.fromstring(f'<root {NAMESPACES}>' + content + '</root>')
            assertions.append({'type': 'inline-trees', 'version': 1, 'scope': scope, 'name': 'pict',
                               'trees': [ET.tostring(e, encoding='unicode') for e in root.iter('{' + W + '}pict')], 'images': {}})
        corpus.compare(case_id, 'bookmarks', 'control' if control else 'reproducer', 'JSv4/Docxodus#1428',
                       'Remove the point bookmark between two unchanged textboxes and edit the tail; ' +
                       ('keep the two separate carriers' if control else 'regroup both shapes into one indivisible carrier'),
                       {'body': p(old, props=spacing) + p(t(CLOSING))},
                       {'body': p(new, props=spacing) + p(t(CLOSING))},
                       {'body': tracked + p(t(CLOSING))}, assertions)


def composed_bookmark_deltas(corpus):
    """Authored reviewer deltas on unchanged inline content, independent of product fixtures."""
    tab = '<w:r><w:tab/></w:r>'
    equation = '<m:oMath><m:r><m:t>x</m:t></m:r></m:oMath>'
    for addition in (False, True):
        for control in (False, True):
            case_id = 'redline-composed-bookmark-' + ('add' if addition else 'remove') + ('-control' if control else '')
            before = not addition
            after = before if control else addition
            def body(marked, prefix, tail):
                content = (bookmark(True, 17, 'MapleTab') if marked else '') + tab + (bookmark(False, 17) if marked else '')
                return p(t(prefix) + content + equation + t(' survey ' + tail + '.')) + p(t(CLOSING))
            documents = [('base', body(before, 'Maple', 'archive')),
                         ('alice', body(after, 'Cedar', 'archive')),
                         ('bob', body(before, 'Maple', 'register')),
                         ('accepted', body(after, 'Cedar', 'register'))]
            files = {role: corpus.file(case_id, role, body=content) for role, content in documents}
            rev = Revisions()
            def endpoint(start):
                marker = bookmark(start, 17, 'MapleTab' if start else None)
                if control: return marker if before else ''
                return (rev.ins if addition else rev.dele)(marker, 'Alice')
            content = rev.dele(t('Maple'), 'Alice') + rev.ins(t('Cedar'), 'Alice')
            content += endpoint(True) + tab + endpoint(False) + equation + t(' survey ')
            content += rev.dele(t('archive'), 'Bob') + rev.ins(t('register'), 'Bob') + t('.')
            authored = corpus.file(case_id, 'authored-redline', body=p(content) + p(t(CLOSING)))
            corpus.add(case_id, 'consolidate', 'control' if control else 'reproducer', 'JSv4/Docxodus#1426',
                       'Alice edits the prefix and ' + ('keeps' if control else 'adds' if addition else 'removes') +
                       ' a bookmark around an unchanged tab; Bob edits the suffix beside an unchanged equation',
                       'consolidate', [dict(files['base'], role='base'), dict(files['alice'], role='reviewer', author='Alice'),
                                       dict(files['bob'], role='reviewer', author='Bob')],
                       {'accepted': files['accepted'], 'rejected': files['base']}, authored,
                       [untracked(CLOSING, ' survey ')])
            corpus.cases[-1]['reviewerExpected'] = {'Alice': files['alice'], 'Bob': files['bob']}


def textbox_geometry(corpus):
    """Pure VML geometry versus a body-only edit, independently authored for #1425."""
    def shapes(width, words):
        def shape(size, offset, text):
            return ('<v:shape xmlns:v="urn:schemas-microsoft-com:vml" '
                    f'style="position:absolute;margin-left:{offset}pt;margin-top:18pt;width:{size}pt;height:40pt" '
                    'coordsize="21600,21600" path="m,l,21600r21600,l21600,xe" strokecolor="#226688" fillcolor="#eef6f8"><v:textbox><w:txbxContent>' +
                    p(t(text)) + '</w:txbxContent></v:textbox></v:shape>')
        return '<w:r><w:pict>' + shape(width, 0, words) + shape(100, 150, 'Juniper second.') + '</w:pict></w:r>'
    for control in (False, True):
        before = shapes(80, 'Juniper first.')
        after = shapes(80 if control else 120, 'Juniper edited.' if control else 'Juniper first.')
        left, right = t('Juniper carrier ') + before + t(' remains here.'), t('Juniper carrier ') + after + t(' remains here.')
        rev = Revisions()
        spacing = '<w:spacing w:after="1200"/>'
        tracked = p(rev.dele(left), props=spacing, mark=rev.mark('del')) + p(rev.ins(right), props=spacing, mark=rev.mark('ins'))
        assertions = [untracked(CLOSING)]
        for scope, content in (('rejected', before), ('accepted', after)):
            root = ET.fromstring(f'<root {NAMESPACES}>' + content + '</root>')
            assertions.append({'type': 'inline-trees', 'version': 1, 'scope': scope, 'name': 'pict',
                               'trees': [ET.tostring(e, encoding='unicode') for e in root.iter('{' + W + '}pict')], 'images': {}})
        corpus.compare('redline-textbox-geometry' + ('-control' if control else ''), 'revisions',
                       'control' if control else 'reproducer', 'JSv4/Docxodus#1425',
                       'Two textboxes share a VML carrier; ' + ('only the first body changes' if control else 'only the first width changes'),
                       {'body': p(left, props=spacing) + p(t(CLOSING))}, {'body': p(right, props=spacing) + p(t(CLOSING))},
                       {'body': tracked + p(t(CLOSING))}, assertions)


def atomic_source_positions(corpus):
    """Source ownership beside atoms, field normalization, and indivisible drawings."""
    issue = 'JSv4/Docxodus#1421'
    tab = '<w:r><w:tab/></w:r>'
    def equation(limit):
        return ('<m:oMath><m:nary><m:naryPr><m:chr m:val="∑"/><m:limLoc m:val="undOvr"/></m:naryPr>'
                '<m:sub><m:r><m:t>i=1</m:t></m:r></m:sub><m:sup><m:r><m:t>' + limit + '</m:t></m:r></m:sup>'
                '<m:e><m:r><m:t>x</m:t></m:r></m:e></m:nary></m:oMath>')
    def close(body):
        return body + p(t(CLOSING))
    def trees(name, before, after, images=None):
        namespace = 'http://schemas.openxmlformats.org/officeDocument/2006/math' if name == 'oMath' else W
        result = []
        for scope, content in (('rejected', before), ('accepted', after)):
            root = ET.fromstring(f'<root {NAMESPACES}>' + content + '</root>')
            result.append({'type': 'inline-trees', 'version': 1, 'scope': scope, 'name': name,
                           'trees': [ET.tostring(e, encoding='unicode') for e in root.iter('{' + namespace + '}' + name)],
                           'images': images or {}})
        return result
    for control in (False, True):
        lead = t('III.') + (t(' ') if control else tab)
        def body(limit, tail):
            return close(p(lead + equation(limit) + t(' Survey ' + tail + '.')))
        left, right = body('n', 'ledger'), body('k', 'ledger')
        rev = Revisions()
        tracked = close(p(lead + rev.dele(equation('n')) + rev.ins(equation('k')) + t(' Survey ledger.')))
        suffix = '-control' if control else ''
        case_id = 'redline-tab-equation' + suffix
        corpus.compare(case_id, 'revisions', 'control' if control else 'reproducer', issue,
                       'An equation edit after ' + ('a space' if control else 'a retained tab'),
                       {'body': left}, {'body': right}, {'body': tracked},
                       [untracked('III.', ' Survey ledger.', CLOSING)] + trees('oMath', equation('n'), equation('k')))
        case_id = 'redline-tab-equation-consolidate' + suffix
        base = corpus.file(case_id, 'base', body=left)
        alice = corpus.file(case_id, 'equation-reviewer', body=right)
        bob = corpus.file(case_id, 'text-reviewer', body=body('n', 'schedule'))
        accepted = corpus.file(case_id, 'accepted', body=body('k', 'schedule'))
        rev = Revisions()
        authored = corpus.file(case_id, 'authored-redline', body=close(p(lead +
            rev.dele(equation('n')) + rev.ins(equation('k')) + t(' Survey ') +
            rev.dele(t('ledger'), 'Other') + rev.ins(t('schedule'), 'Other') + t('.'))))
        corpus.add(case_id, 'consolidate', 'control' if control else 'reproducer', issue,
                   'Two reviewers edit an equation and following text after ' + ('a space' if control else 'a tab'),
                   'consolidate', [dict(base, role='base'), dict(alice, role='reviewer', author=AUTHOR),
                                   dict(bob, role='reviewer', author='Other')],
                   {'accepted': accepted, 'rejected': base}, authored,
                   [untracked('III.', ' Survey ', CLOSING)] + trees('oMath', equation('n'), equation('k')))

    for control in (False, True):
        # Word's field reader omits instruction-phase w:t from the visible result; it remains source content.
        prefix = ('<w:r><w:fldChar w:fldCharType="begin"/>' + ('' if control else '<w:t>code note</w:t>') +
                  '<w:instrText xml:space="preserve"> PAGE </w:instrText><w:fldChar w:fldCharType="separate"/>'
                  '<w:t>1</w:t><w:fldChar w:fldCharType="end"/></w:r>' + t(' '))
        rev = Revisions()
        corpus.compare('redline-field-source-text' + ('-control' if control else ''), 'fields',
                       'control' if control else 'reproducer', issue,
                       'Equation following a field ' + ('without' if control else 'with') + ' instruction-phase text',
                       {'body': close(p(prefix + equation('n')))}, {'body': close(p(prefix + equation('k')))},
                       {'body': close(p(prefix + rev.dele(equation('n')) + rev.ins(equation('k'))))},
                       [untracked(CLOSING)] + trees('oMath', equation('n'), equation('k')))

    for control in (False, True):
        prefix = ('<w:r><w:fldChar w:fldCharType="begin"/>' +
                  ('<w:instrText> PAGE </w:instrText><w:fldChar w:fldCharType="separate"/><w:t>1</w:t><w:fldChar w:fldCharType="end"/>' if control else '') +
                  '</w:r><w:hyperlink w:anchor="reference">' + tab + '</w:hyperlink>')
        suffix = ''
        left, right = prefix + t('Alder') + suffix, prefix + t('Birch') + suffix
        rev = Revisions()
        tracked = (p(prefix + rev.dele(t('Alder')) + rev.ins(t('Birch')) + suffix) if control else
                   p(rev.dele('<w:r><w:fldChar w:fldCharType="begin"/></w:r>') +
                     '<w:hyperlink w:anchor="reference">' + rev.dele(tab) + '</w:hyperlink>' + rev.dele(t('Alder')), mark=rev.mark('del')) +
                   p(rev.ins('<w:r><w:fldChar w:fldCharType="begin"/></w:r>') +
                     '<w:hyperlink w:anchor="reference">' + rev.ins(tab) + '</w:hyperlink>' + rev.ins(t('Birch')), mark=rev.mark('ins')))
        corpus.compare('redline-captured-field-source' + ('-control' if control else ''), 'fields',
                       'control' if control else 'reproducer', issue,
                       ('Text following a closed field' if control else 'Unfinished instruction-only field') + ' with a hyperlink and edited text',
                       {'body': close(p(left))}, {'body': close(p(right))}, {'body': close(tracked)}, [untracked(CLOSING)])

    from .fixtures import png
    image = png(8, 8, lambda x, y: (0x22, 0x66, 0x88))
    assets = 'Original 8 by 8 solid-color PNG generated here; literal text and OOXML; no embedded fonts'
    image_parts = {'relations_extra': [('rFill', 'image', 'media/fill.png')],
                   'content_types_extra': '<Default Extension="png" ContentType="image/png"/>',
                   'extra_parts': {'word/media/fill.png': image}}
    def drawing(image_fill, text):
        fill = ('<a:blipFill><a:blip r:embed="rFill"/><a:stretch><a:fillRect/></a:stretch></a:blipFill>' if image_fill else
                '<a:solidFill><a:srgbClr val="226688"/></a:solidFill>')
        return ('<w:r><w:drawing xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
                'xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape">'
                '<wp:inline><wp:extent cx="1828800" cy="457200"/><wp:docPr id="1" name="Survey box"/>'
                '<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape">'
                '<wps:wsp><wps:cNvSpPr txBox="1"/><wps:spPr><a:xfrm><a:off x="0" y="0"/>'
                '<a:ext cx="1828800" cy="457200"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>' + fill +
                '</wps:spPr><wps:txbx><w:txbxContent>' + p(text) + '</w:txbxContent></wps:txbx><wps:bodyPr/>'
                '</wps:wsp></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')
    for control in (False, True):
        rev = Revisions()
        left = t('Card Alder ') + drawing(True, t('Survey box'))
        right = t('Card Birch ') + drawing(control, t('Survey box'))
        tracked = (p(t('Card ') + rev.dele(t('Alder')) + rev.ins(t('Birch')) + t(' ') + drawing(True, t('Survey box'))) if control else
                   p(rev.dele(left), mark=rev.mark('del')) + p(rev.ins(right.replace('docPr id="1"', 'docPr id="2"')), mark=rev.mark('ins')))
        corpus.compare('redline-shared-drawing-source' + ('-control' if control else ''), 'revisions',
                       'control' if control else 'reproducer', issue,
                       'Image-filled textbox ' + ('beside an ordinary text edit' if control else 'changes to solid fill beside a text edit'),
                       dict(image_parts, body=close(p(left))), dict(image_parts, body=close(p(right))),
                       dict(image_parts, body=close(tracked)), [untracked(CLOSING)] +
                       trees('drawing', left, right, {'rFill': hashlib.sha256(image).hexdigest()}), assets=assets)


def moved_from_text(corpus):
    """A paragraph moves; a same-position edit controls ordinary revision text."""
    first = 'Alder introduction stays in place.'
    moved = 'Birch paragraph moves after the final paragraph in this revision.'
    last = 'Cedar conclusion stays in place.'
    rev = Revisions()
    def half(kind, content):
        end = rev.next + 1
        begin = f'<w:{kind}RangeStart {rev.attrs(AUTHOR)} w:name="move1"/>'
        wrapper = f'<w:{kind} {rev.attrs(AUTHOR)}>{t(content)}</w:{kind}>'
        return begin + wrapper + f'<w:{kind}RangeEnd w:id="{end}"/>'
    left = p(t(first)) + p(t(moved)) + p(t(last))
    right = p(t(first)) + p(t(last)) + p(t(moved))
    recorded = (p(t(first)) + p(half('moveFrom', moved), mark=rev.mark('del')) + p(t(last))
                + p(half('moveTo', moved), mark=rev.mark('ins')))
    corpus.compare('redline-moved-from-text', 'revisions', 'reproducer', 'JSv4/Docxodus#1420',
                   'A moved paragraph keeps ordinary text in its source move',
                   {'body': left}, {'body': right}, {'body': recorded},
                   [untracked(first, last), {'type': 'revision-text', 'version': 1, 'scope': 'redline', 'kind': 'moveFrom', 'text': moved}])
    rev = Revisions()
    prefix = moved.removesuffix('revision.')
    control_right = p(t(first)) + p(t(prefix + 'agreement.')) + p(t(last))
    control_redline = p(t(first)) + p(t(prefix) + rev.dele(t('revision')) + rev.ins(t('agreement')) + t('.')) + p(t(last))
    control_assertions = [untracked(first, last), {'type': 'revision-text', 'version': 1, 'scope': 'redline', 'kind': 'del', 'text': 'revision'}]
    corpus.compare('redline-moved-from-text-control', 'revisions', 'control', 'JSv4/Docxodus#1420',
                   'An ordinary replacement leaves the paragraph in place',
                   {'body': left}, {'body': control_right}, {'body': control_redline}, control_assertions)
    for control, revised, redline in ((False, right, recorded), (True, control_right, control_redline)):
        case_id = 'redline-moved-from-text-consolidate' + ('-control' if control else '')
        base = corpus.file(case_id, 'base', body=left)
        reviewer = corpus.file(case_id, 'reviewer', body=revised)
        unchanged = corpus.file(case_id, 'unchanged-reviewer', body=left)
        authored = corpus.file(case_id, 'authored-redline', body=redline)
        assertions = control_assertions if control else [
            untracked(first, last), {'type': 'revision-text', 'version': 1, 'scope': 'redline', 'kind': 'moveFrom', 'text': moved}]
        corpus.add(case_id, 'consolidate', 'control' if control else 'reproducer', 'JSv4/Docxodus#1420',
                   'A reviewer ' + ('replaces text in place' if control else 'moves a paragraph'), 'consolidate',
                   [dict(base, role='base'), dict(reviewer, role='reviewer', author=AUTHOR),
                    dict(unchanged, role='reviewer', author='Other')],
                   {'accepted': reviewer, 'rejected': base}, authored, assertions)


def edited_moves(corpus):
    """A paragraph that moves and is edited moves the same text in both halves (Docxodus #1716).

    Word 2024 rejects a move by carrying each destination range's moved text back to the source range it
    pairs with in order, and ignores what w:moveFrom holds. A redline with the whole old paragraph in its
    source and the whole new one in its destination therefore rejects to the new wording in the old place.
    A correct redline moves the text both versions share and deletes and inserts the renumbered ordinal
    beside the ranges. The control moves the same paragraph unedited."""
    first = 'Medlar lease opens with the parties named.'
    shared = '. Upkeep. The tenant keeps the garden and the gate in good repair.'
    last = 'Medlar lease closes with both signatures.'
    left = p(t(first)) + p(t('THIRD' + shared)) + p(t(last))
    for control in (False, True):
        rev = Revisions()
        def half(kind, text, edit=''):
            end = rev.next + 1
            begin = f'<w:{kind}RangeStart {rev.attrs(AUTHOR)} w:name="move1"/>'
            return edit + begin + f'<w:{kind} {rev.attrs(AUTHOR)}>{t(text)}</w:{kind}><w:{kind}RangeEnd w:id="{end}"/>'
        moved = shared if not control else 'THIRD' + shared
        right = p(t(first)) + p(t(last)) + p(t(('THIRD' if control else 'FIFTH') + shared))
        source = half('moveFrom', moved, '' if control else rev.dele(t('THIRD')))
        destination = half('moveTo', moved, '' if control else rev.ins(t('FIFTH')))
        redline = p(t(first)) + p(source, mark=rev.mark('del')) + p(t(last)) + p(destination, mark=rev.mark('ins'))
        assertions = [untracked(first, last), {'type': 'move-pairs', 'version': 1, 'scope': 'redline'}]
        kind = 'control' if control else 'reproducer'
        what = 'moves unedited' if control else 'moves and its ordinal is renumbered'
        suffix = '-control' if control else ''
        corpus.compare('redline-edited-move' + suffix, 'revisions', kind, 'JSv4/Docxodus#1716',
                       'A paragraph ' + what + '; each move range holds the same text in source and destination',
                       {'body': left}, {'body': right}, {'body': redline}, assertions)
        case_id = 'redline-edited-move-consolidate' + suffix
        base = corpus.file(case_id, 'base', body=left)
        reviewer = corpus.file(case_id, 'reviewer', body=right)
        unchanged = corpus.file(case_id, 'unchanged-reviewer', body=left)
        authored = corpus.file(case_id, 'authored-redline', body=redline)
        corpus.add(case_id, 'consolidate', kind, 'JSv4/Docxodus#1716',
                   'A reviewer\'s paragraph ' + what + '; each move range holds the same text in source and destination',
                   'consolidate', [dict(base, role='base'), dict(reviewer, role='reviewer', author=AUTHOR),
                                   dict(unchanged, role='reviewer', author='Other')],
                   {'accepted': reviewer, 'rejected': base}, authored, assertions)


def inline_control_rewrites(corpus):
    """Keep native metadata when only the surrounding paragraph text is rewritten."""
    for kind in ('binding', 'citation'):
        props = ('<w:dataBinding w:xpath="/ledger[1]/edition[1]" '
                 'w:storeItemID="{00000000-0000-0000-0000-000000000021}"/><w:text/>'
                 if kind == 'binding' else '<w:citation/>')
        content = (t('7.2') if kind == 'binding' else
                   '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
                   '<w:r><w:instrText xml:space="preserve"> CITATION Pine </w:instrText></w:r>'
                   '<w:r><w:fldChar w:fldCharType="separate"/></w:r>' + t('7.2') +
                   '<w:r><w:fldChar w:fldCharType="end"/></w:r>')
        envelope = '<w:sdt><w:sdtPr><w:id w:val="21"/>' + props + '</w:sdtPr><w:sdtContent>' + content + '</w:sdtContent></w:sdt>'
        for outside in (False, True):
            for control in (False, True):
                case_id = 'redline-control-rewrite-' + kind + ('-outside' if outside else '-echo') + ('-control' if control else '')
                middle = t('7.2') if control else envelope
                source = corpus.file(case_id, 'source', body=p(t('Edition ') + middle + t(' registered.')))
                prefix, suffix = ('Revised edition ', ' registered today.') if outside else ('Edition ', ' registered.')
                expected = corpus.file(case_id, 'expected', body=p(t(prefix) + middle + t(suffix)))
                controls = [] if control else [envelope.replace('<w:sdt>', f'<w:sdt xmlns:w="{W}">', 1)]
                assertions = [dict(type='content-controls', version=1, scope=scope, controls=controls)
                              for scope in ('accepted', 'rejected')]
                assertions.append(dict(type='revision-count', version=1, scope='redline', max=0))
                corpus.add(case_id, 'fields', 'control' if control else 'reproducer', 'JSv4/Docxodus#1406',
                           ('Outside edit' if outside else 'Unchanged echo') + ' beside ' + kind + (' ordinary-text control' if control else ' native control'),
                           'replace-text', [dict(source, role='source')],
                           {'accepted': expected, 'rejected': expected}, expected, assertions)
                corpus.cases[-1]['paragraphRewrite'] = dict(version=1, paragraphIndex=0, markdown=prefix + '7.2' + suffix)


    # Opaque inline spans must consume the projector's hard-break marker too.
    for kind in ('strike', 'code', 'link'):
        for control in (False, True):
            case_id = 'redline-control-rewrite-' + kind + '-break' + ('-control' if control else '')
            props = '<w:strike/>' if kind == 'strike' else '<w:rStyle w:val="Code"/>' if kind == 'code' else ''
            value = 'A B' if control else 'A  \nB'
            run = t('A B', props) if control else '<w:r>' + ('<w:rPr>' + props + '</w:rPr>' if props else '') + '<w:t>A</w:t><w:br/><w:t>B</w:t></w:r>'
            relations = [('rLink', 'hyperlink', 'https://example.com/document', 'External')] if kind == 'link' else []
            content = '<w:hyperlink r:id="rLink">' + run + '</w:hyperlink>' if kind == 'link' else run
            envelope = '<w:sdt><w:sdtPr><w:id w:val="22"/></w:sdtPr><w:sdtContent>' + content + '</w:sdtContent></w:sdt>'
            middle = content if control else envelope
            styles = styles_part('<w:style w:type="character" w:styleId="Code"><w:name w:val="Code"/></w:style>') if kind == 'code' else None
            source = corpus.file(case_id, 'source', body=p(t('Edition ') + middle + t(' registered.')), relations_extra=relations, styles=styles)
            controls = [] if control else [envelope.replace('<w:sdt>', f'<w:sdt xmlns:w="{W}" xmlns:r="{R}">', 1)]
            assertions = [dict(type='content-controls', version=1, scope=scope, controls=controls) for scope in ('accepted', 'rejected')]
            assertions.append(dict(type='revision-count', version=1, scope='redline', max=0))
            payload = ('~~' + value + '~~' if kind == 'strike' else '`' + value + '`' if kind == 'code'
                       else '[' + value + '](https://example.com/document)')
            corpus.add(case_id, 'fields', 'control' if control else 'reproducer', 'JSv4/Docxodus#1406',
                       'Echo a ' + kind + (' single-line ordinary-text control' if control else ' multiline native control'),
                       'replace-text', [dict(source, role='source')], {'accepted': source, 'rejected': source}, source, assertions)
            corpus.cases[-1]['paragraphRewrite'] = dict(version=1, paragraphIndex=0, markdown='Edition ' + payload + ' registered.')


def visible_atom_edits(corpus):
    """One visible character is replaced, including native atoms and an inline XML envelope."""
    atoms = [
        ('tab', '<w:tab/>', '\t', {}),
        ('br', '<w:br/>', '\n', {}),
        ('cr', '<w:cr/>', '\n', {}),
        ('page', '<w:br w:type="page" w:clear="all"/>', '\n', {'type': 'page', 'clear': 'all'}),
        ('column', '<w:br w:type="column"/>', '\n', {'type': 'column'}),
        ('ptab', '<w:ptab w:alignment="right" w:relativeTo="margin" w:leader="dot"/>', '\t',
         {'alignment': 'right', 'relativeTo': 'margin', 'leader': 'dot'}),
        ('nonbreaking-hyphen', '<w:noBreakHyphen/>', '‑', {}),
        ('soft-hyphen', '<w:softHyphen/>', '­', {}),
        ('symbol', '<w:sym w:font="Symbol" w:char="03A9"/>', 'Ω', {'font': 'Symbol', 'char': '03A9'}),
    ]
    def document(content):
        return p(t('Willow register.')) + p(content) + p(t('Willow complete.'))
    for name, atom, literal, attributes in atoms:
        for control in (False, True):
            control_text = {'\t': '_', '\n': '|'}.get(literal, literal)
            case_id = 'redline-visible-atom-' + name + ('-control' if control else '')
            original = t('Aster' + control_text + 'Birch') if control else '<w:r><w:t>Aster</w:t>' + atom + '<w:t>Birch</w:t></w:r>'
            rev = Revisions()
            selected = t(control_text) if control else '<w:r>' + atom + '</w:r>'
            recorded = t('Aster') + rev.dele(selected) + rev.ins(t(':')) + t('Birch')
            source = corpus.file(case_id, 'source', body=document(original))
            accepted = corpus.file(case_id, 'accepted', body=document(t('Aster:Birch')))
            rejected = corpus.file(case_id, 'rejected', body=document(original))
            authored = corpus.file(case_id, 'authored-redline', body=document(recorded))
            carrier_name = atom.split()[0].split(':')[1].rstrip('/>')
            assertions = [dict(type='run-atoms', version=1, scope='accepted', atoms=[]),
                          dict(type='run-atoms', version=1, scope='rejected',
                               atoms=[] if control else [dict(name=carrier_name, attributes=attributes)])]
            corpus.add(case_id, 'revisions', 'control' if control else 'reproducer',
                       'JSv4/Docxodus#1387' if name == 'tab' else 'JSv4/Docxodus#1409',
                       'Tracked replacement of one ' + name + (' ordinary-text control' if control else ' native run atom'),
                       'replace-span', [dict(source, role='source')],
                       {'accepted': accepted, 'rejected': rejected}, authored, assertions)
            corpus.cases[-1]['spanEdit'] = dict(version=1, tracked=True, paragraphIndex=1, start=5, length=1, replacement=':')
    for control in (False, True):
        case_id = 'redline-visible-inline-xml' + ('-control' if control else '')
        def envelope(content):
            return content if control else '<w:customXml w:uri="urn:willow" w:element="clause">' + content + '</w:customXml>'
        rev = Revisions()
        source = corpus.file(case_id, 'source', body=document(envelope(t('Willow value'))))
        accepted = corpus.file(case_id, 'accepted', body=document(envelope(t('Willow term'))))
        authored = corpus.file(case_id, 'authored-redline', body=document(envelope(
            t('Willow ') + rev.dele(t('value')) + rev.ins(t('term')))))
        corpus.add(case_id, 'revisions', 'control' if control else 'reproducer', 'JSv4/Docxodus#1409',
                   'Replace visible text inside ' + ('ordinary runs' if control else 'inline custom XML'),
                   'replace-span', [dict(source, role='source')], {'accepted': accepted, 'rejected': source}, authored)
        corpus.cases[-1]['spanEdit'] = dict(version=1, tracked=True, paragraphIndex=1, start=7, length=5, replacement='term')



def move_range_membership(corpus):
    """Ordinary runs inside named move ranges survive rejection, as native Word does."""
    def mark(tag, identifier, content='', name=None):
        attrs = f'w:id="{identifier}"' + (f' w:name="{name}"' if name else '')
        if tag in {'moveFrom', 'moveTo', 'moveFromRangeStart', 'moveToRangeStart'}:
            attrs += f' w:author="Alex" w:date="2026-05-01T09:00:00Z"'
        return f'<w:{tag} {attrs}>{content}</w:{tag}>' if content else f'<w:{tag} {attrs}/>'

    source = p(t('Old: ') + mark('moveFromRangeStart', 1, name='move1')
               + mark('moveFrom', 2, '<w:r><w:delText>amount</w:delText></w:r>')
               + mark('moveFromRangeEnd', 1) + t(' end'))
    for shape in ('unsplit-control', 'plain-tail-inside', 'plain-between-move-elements',
                  'split-destination', 'plain-outside-control', 'cross-paragraph-split'):
        start = mark('moveToRangeStart', 3, name='move1')
        end = mark('moveToRangeEnd', 3)
        if shape == 'unsplit-control':
            destination = p(t('Fee ') + start + mark('moveTo', 4, t('amount')) + end + t(' due'))
        elif shape == 'plain-tail-inside':
            destination = p(t('Fee ') + start + mark('moveTo', 4, t('amount')) + t('XY') + end + t(' due'))
        elif shape == 'plain-between-move-elements':
            destination = p(t('Fee ') + start + mark('moveTo', 4, t('amo')) + t('XY')
                            + mark('moveTo', 6, t('unt')) + end + t(' due'))
        elif shape == 'plain-outside-control':
            destination = p(t('Fee ') + start + mark('moveTo', 4, t('amount')) + end + t('XY due'))
        else:
            split = (mark('moveTo', 4, t('amo')) + end + t('XY')
                     + mark('moveToRangeStart', 5, name='move1') + mark('moveTo', 6, t('unt'))
                     + mark('moveToRangeEnd', 5) + t(' due'))
            destination = (p(t('Fee ') + start + split) if shape == 'split-destination'
                           else p(t('Fee ') + start) + p(split))
        case_id = 'redline-move-range-' + shape
        tracked = corpus.file(case_id, 'input', body=source + destination)
        # Authored explicitly from Word's observed endpoints, never from a candidate result.
        tails = (['Fee ', 'XY due'] if shape == 'cross-paragraph-split'
                 else ['Fee  due'] if shape == 'unsplit-control' else ['Fee XY due'])
        expected = corpus.file(case_id, 'expected', body=p(t('Old: amount end')) + ''.join(p(t(text)) for text in tails))
        corpus.add(case_id, 'revisions', 'control' if shape.endswith('control') else 'reproducer',
                   'JSv4/Docxodus#1340', 'Reject a named move: ' + shape.replace('-', ' '), 'reject',
                   [dict(tracked, role='input')], {'output': expected}, expected,
                   [{'type': 'revision-count', 'version': 1, 'scope': 'output', 'max': 0}])


def revision_ownership(corpus):
    actor = 'Taylor'
    account = 'S::taylor@summit.example::55555555-5555-5555-5555-555555555555'
    other = 'S::taylor@valley.example::66666666-6666-6666-6666-666666666666'
    identity = {'providerId': 'AD', 'userId': account}
    before, proposal, after = 'Summit opening.', 'Summit proposed clause.', 'Summit closing.'

    def people(author, user):
        return (f'<w15:person w15:author={quoteattr(author)}><w15:presenceInfo w15:providerId="AD" '
                f'w15:userId={quoteattr(user)}/></w15:person>') if user is not None else None

    def body(content=None, mark=''):
        return p(t(before)) + (p(content, mark=mark) if content is not None else '') + p(t(after))

    for suffix, author, user, own, configure in [
            ('namesake-account', actor, other, False, 'open'),
            ('unattributed-name', actor, None, False, 'operation'),
            ('upn-alias', 'Word Taylor', 'S::TAYLOR@SUMMIT.EXAMPLE::77777777-7777-7777-7777-777777777777', True, 'open'),
            ('object-id-alias', 'Word Taylor', 'S::old@summit.example::55555555-5555-5555-5555-555555555555', True, 'operation'),
            ('legacy-name-control', actor, other, True, 'open')]:
        case_id = 'redline-revision-owner-' + suffix
        rev = Revisions()
        source_doc = dict(body=body(rev.ins(t(proposal), author), rev.mark('ins', author)), people=people(author, user))
        source = corpus.file(case_id, 'source', **source_doc)
        red = Revisions()
        recorded = body() if own else body(red.ins(red.dele(t(proposal), actor), author), red.mark('ins', author) + red.mark('del', actor))
        authored = corpus.file(case_id, 'authored-redline', body=recorded, people=people(author, user))
        expected = corpus.file(case_id, 'resolved', body=body(), people=people(author, user))
        assertions = [untracked(before, after), paragraph_count(2 if own else 3),
                      {'type': 'people-identity', 'version': 1, 'scope': 'redline', 'author': author,
                       'identities': [] if user is None else [{'providerId': 'AD', 'userId': user}]}]
        if own:
            assertions.append({'type': 'revision-count', 'version': 1, 'scope': 'redline', 'max': 0})
        else:
            assertions.append({'type': 'pending-insertion-deletion', 'version': 1, 'scope': 'redline',
                               'author': author, 'deletedBy': actor, 'text': proposal})
        legacy = suffix == 'legacy-name-control'
        corpus.add(case_id, 'identity', 'control' if legacy else 'reproducer', 'JSv4/Docxodus#1317',
                   'Delete a pending paragraph: ' + suffix.replace('-', ' '), 'revision-ownership',
                   [dict(source, role='source')], {'accepted': expected, 'rejected': expected}, authored, assertions)
        corpus.cases[-1]['revisionOwnership'] = {'version': 1, 'author': actor, 'identities': None if legacy else [identity],
            'configure': configure, 'action': 'delete-block', 'paragraphIndex': 1, 'text': '', 'queryAuthor': None if legacy else author}
        if not legacy:
            corpus.cases[-1]['authorNameStatus'] = {'version': 1, 'before': 'own' if own else 'taken', 'after': 'own' if own else 'taken'}

    # A free name is registered only by the first attributed revision or comment. Expected
    # documents and markup are literal declarations, never copied from a candidate's output.
    comment_styles = styles_part(
        '<w:style w:type="paragraph" w:styleId="CommentText"><w:name w:val="annotation text"/><w:basedOn w:val="Normal"/></w:style>'
        '<w:style w:type="character" w:styleId="CommentReference"><w:name w:val="annotation reference"/></w:style>')
    for action, suffix in [('replace-text', 'first-revision'), ('add-comment', 'first-comment')]:
        case_id = 'redline-revision-owner-' + suffix
        plain = p(t(before)) + p(t(proposal)) + p(t(after))
        source = corpus.file(case_id, 'source', body=plain, styles=comment_styles)
        metadata = people(actor, account)
        if action == 'replace-text':
            rev = Revisions()
            recorded = p(rev.dele(t(before), actor) + rev.ins(t('Summit revised opening.'), actor)) + p(t(proposal)) + p(t(after))
            accepted_doc = dict(body=p(t('Summit revised opening.')) + p(t(proposal)) + p(t(after)))
            rejected_doc = dict(body=plain)
            authored_doc = dict(body=recorded)
            text = 'Summit revised opening.'
        else:
            text = 'Summit account note.'
            reference = '<w:r><w:rPr><w:rStyle w:val="CommentReference"/></w:rPr><w:commentReference w:id="1"/></w:r>'
            marked = p(comment_marks('rangeStart', 1) + t(before) + comment_marks('rangeEnd', 1) + reference) + p(t(proposal)) + p(t(after))
            note = (f'<w:comment w:id="1" w:author="{actor}" w:date="{DATE}">'
                    + p('<w:r><w:rPr><w:rStyle w:val="CommentReference"/></w:rPr><w:annotationRef/></w:r>' + t(text),
                        props='<w:pStyle w:val="CommentText"/>') + '</w:comment>')
            accepted_doc = rejected_doc = authored_doc = dict(body=marked, comments=note)
        accepted = corpus.file(case_id, 'accepted', **accepted_doc, styles=comment_styles, people=metadata)
        rejected = corpus.file(case_id, 'rejected', **rejected_doc, styles=comment_styles, people=metadata)
        authored = corpus.file(case_id, 'authored-redline', **authored_doc, styles=comment_styles, people=metadata)
        corpus.add(case_id, 'identity', 'reproducer', 'JSv4/Docxodus#1317',
                   'Register a free reviewer name on its ' + suffix.replace('-', ' '), 'revision-ownership',
                   [dict(source, role='source')], {'accepted': accepted, 'rejected': rejected}, authored,
                   [paragraph_count(3), {'type': 'people-identity', 'version': 1, 'scope': 'redline', 'author': actor, 'identities': [identity]}])
        corpus.cases[-1]['revisionOwnership'] = {'version': 1, 'author': actor, 'identities': [identity],
            'configure': 'operation' if action == 'add-comment' else 'open', 'action': action,
            'paragraphIndex': 0, 'text': text, 'queryAuthor': actor}
        corpus.cases[-1]['authorNameStatus'] = {'version': 1, 'before': 'free', 'after': 'own'}


def semantic_limits(corpus):
    body = p(t('Marsh station agreement.')) + p(t(' '.join(['Each survey crew records the water level.'] * 24))) + p(t(CLOSING))
    for strict, kind, suffix in [(True, 'reproducer', 'strict'), (False, 'control', 'transitional-control')]:
        case_id = 'redline-semantic-raw-limits-' + suffix
        left = corpus.file(case_id, 'left', body=body, strict=strict)
        right = corpus.file(case_id, 'right', body=body, strict=strict)
        expected = corpus.file(case_id, 'expected', body=body)
        authored = corpus.file(case_id, 'authored-redline', body=body)
        corpus.add(case_id, 'identity', kind, 'JSv4/Docxodus#1352',
                   'Identical ' + ('Strict' if strict else 'Transitional') + ' inputs remain comparable at their raw package limits',
                   'compare', [dict(left, role='left'), dict(right, role='right')],
                   {'accepted': expected, 'rejected': expected}, authored,
                   [untracked('Marsh station agreement.', CLOSING), paragraph_count(3)])
        corpus.cases[-1]['semanticPreflight'] = {'version': 1, 'limits': 'raw-boundaries', 'changeCount': 0}


def column_widths(corpus):
    original = [2400, 3200]

    def document(widths, tracked=False):
        revisions = Revisions()
        def properties(values):
            return f'<w:tblW w:w="{sum(values)}" w:type="dxa"/><w:tblLayout w:type="fixed"/>'
        def grid(values):
            return '<w:tblGrid>' + ''.join(f'<w:gridCol w:w="{v}"/>' for v in values) + '</w:tblGrid>'
        pr = properties(widths)
        if tracked and sum(widths) != sum(original):
            pr += f'<w:tblPrChange {revisions.attrs(AUTHOR)}><w:tblPr>{properties(original)}</w:tblPr></w:tblPrChange>'
        columns = grid(widths)
        if tracked:
            identifier = revisions.next
            revisions.next += 1
            columns = columns.replace('</w:tblGrid>', f'<w:tblGridChange w:id="{identifier}">{grid(original)}</w:tblGridChange></w:tblGrid>', 1)
        rows = ''
        for labels in [('North gauge', 'East gauge'), ('South gauge', 'West gauge')]:
            cells = ''
            for index, label in enumerate(labels):
                cell_pr = f'<w:tcW w:w="{widths[index]}" w:type="dxa"/>'
                if tracked and widths[index] != original[index]:
                    cell_pr += f'<w:tcPrChange {revisions.attrs(AUTHOR)}><w:tcPr><w:tcW w:w="{original[index]}" w:type="dxa"/></w:tcPr></w:tcPrChange>'
                cells += f'<w:tc><w:tcPr>{cell_pr}</w:tcPr>{p(t(label))}</w:tc>'
            rows += '<w:tr>' + cells + '</w:tr>'
        return {'body': p(t('Gauge register column widths.')) + f'<w:tbl><w:tblPr>{pr}</w:tblPr>{columns}{rows}</w:tbl>' + p(t(CLOSING))}

    def assertion(values, scope):
        return {'type': 'table-widths', 'version': 1, 'scope': scope, 'grid': values,
                'cells': [values, values], 'table': sum(values)}

    for suffix, values in [('full', [2600, 3000]), ('partial', [2400, 3000])]:
        for tracked, kind, tail in [(True, 'reproducer', ''), (False, 'control', '-untracked-control')]:
            case_id = 'redline-table-column-widths-' + suffix + tail
            source = corpus.file(case_id, 'source', **document(original))
            updated = corpus.file(case_id, 'updated', **document(values))
            authored = corpus.file(case_id, 'authored-redline', **document(values, tracked))
            corpus.add(case_id, 'tables', kind, 'JSv4/Docxodus#1322',
                       ('Tracked' if tracked else 'Untracked') + ' column widths change ' + ('both columns' if suffix == 'full' else 'only the second column'),
                       'table-widths', [dict(source, role='source')],
                       {'accepted': updated, 'rejected': source if tracked else updated}, authored,
                       [untracked('Gauge register column widths.', 'North gauge', 'East gauge', 'South gauge', 'West gauge', CLOSING),
                        assertion(values, 'accepted'), assertion(original if tracked else values, 'rejected')])
            corpus.cases[-1]['tableWidths'] = {'version': 1, 'widths': values, 'tracked': tracked}
            corpus.cases[-1]['revisionRegistry'] = {'version': 1, 'count': 1 if tracked else 0}


def tracked_column_gaps(corpus):
    def cell(text, width, span=1, fill=None):
        return {'text': text, 'span': span, 'width': width, 'type': 'dxa', 'fill': fill}
    def row(cells, before=0, after=0):
        return {'before': before, 'after': after, 'height': None, 'cells': cells}
    def document(grid, rows):
        body = '<w:tbl><w:tblPr/><w:tblGrid>' + ''.join(f'<w:gridCol w:w="{w}"/>' for w in grid) + '</w:tblGrid>'
        for r in rows:
            properties = ''.join(f'<w:{name} w:val="{r[key]}"/>' for name, key in [('gridBefore', 'before'), ('gridAfter', 'after')] if r[key])
            body += '<w:tr>' + (f'<w:trPr>{properties}</w:trPr>' if properties else '')
            for c in r['cells']:
                cp = f'<w:tcW w:w="{c["width"]}" w:type="dxa"/>'
                if c['span'] > 1: cp += f'<w:gridSpan w:val="{c["span"]}"/>'
                if c['fill'] is not None: cp += f'<w:shd w:val="clear" w:fill="{c["fill"]}"/>'
                body += '<w:tc><w:tcPr>' + cp + '</w:tcPr>' + p(t(c['text'])) + '</w:tc>'
            body += '</w:tr>'
        return p(t('Waterway inspection.')) + body + '</w:tbl>' + p(t('Inspection complete.'))
    for scenario, resolution in [('leading', 'reject-all'), ('trailing', 'accept-all'),
                                 ('merged-reject', 'reject-each'), ('merged-accept', 'accept-all')]:
        mixed = scenario.startswith('merged')
        if mixed:
            grid, expanded_grid = [2100, 1300, 2600], [2100, 2100, 1300, 2600]
            north, center, south = [cell(name, width) for name, width in [('North buoy', 2100), ('Central buoy', 1300), ('South buoy', 2600)]]
            rows = [row([north, center, south]), row([cell('Bridge reach', 6000, 3, 'D9EAD3')]),
                    row([south], before=2), row([north, center, south])]
            expanded = [row([north, cell('', 2100), center, south]), row([cell('Bridge reach', 8100, 4, 'D9EAD3')]),
                        row([south], before=3), row([north, cell('', 2100), center, south])]
            index, position = 0, 'after'
        else:
            a, b, c, d, e = [cell(name, width) for name, width in [('East marker', 2400), ('West marker', 1600),
                ('Center marker', 1600 if scenario == 'leading' else 2400), ('Upper marker', 2400), ('Lower marker', 1600)]]
            grid = [2400, 1600]
            if scenario == 'leading':
                rows = [row([a, b]), row([c], before=1), row([d, e])]
                expanded_grid = [2400, 2400, 1600]
                expanded = [row([cell('', 2400), a, b]), row([c], before=2), row([cell('', 2400), d, e])]
                index, position = 0, 'before'
            else:
                rows = [row([a, b]), row([c], after=1), row([d, e])]
                expanded_grid = [2400, 1600, 1600]
                expanded = [row([a, b, cell('', 1600)]), row([c], after=2), row([d, e, cell('', 1600)])]
                index, position = 1, 'after'
        for tracked, kind, suffix in [(True, 'reproducer', ''), (False, 'control', '-control')]:
            case_id = 'redline-column-gap-' + scenario + suffix
            source = corpus.file(case_id, 'source', body=document(grid, rows))
            accepted = not tracked or resolution == 'accept-all'
            resolved_grid, resolved_rows = (expanded_grid, expanded) if accepted else (grid, rows)
            expected = corpus.file(case_id, 'expected', body=document(resolved_grid, resolved_rows))
            authored = corpus.file(case_id, 'authored-output', body=document(resolved_grid, resolved_rows))
            state = {'grid': resolved_grid, 'rows': [dict(r, cells=[{k: v for k, v in c.items() if k != 'text'} for c in r['cells']]) for r in resolved_rows]}
            corpus.add(case_id, 'tables', kind, 'JSv4/Docxodus#1330',
                       f'{scenario} column insertion followed by {resolution}, ' + ('tracked' if tracked else 'direct control'),
                       'column-edit', [dict(source, role='source')], {'output': expected}, authored,
                       [{'type': 'table-state', 'version': 1, 'scope': 'output', 'state': state},
                        {'type': 'revision-count', 'version': 1, 'scope': 'output', 'max': 0}])
            corpus.cases[-1]['columnEdit'] = {'version': 2, 'tracked': tracked, 'action': 'insert',
                                             'cellIndex': index, 'position': position, 'resolution': resolution}
            corpus.cases[-1]['columnReview'] = {'version': 1, 'beforeCount': 1 if tracked else 0,
                                               'supported': True, 'resolutionSuccess': True}
            corpus.cases[-1]['revisionRegistry'] = {'version': 1, 'count': 0}


def mixed_run_edits(corpus):
    def document(content):
        return p(t('Marina register.')) + p(content) + p(t('Survey complete.'))
    for marker in ('tab', 'br'):
        mark = f'<w:r><w:{marker}/></w:r>'
        for tracked in (False, True):
            for cut in ('before', 'across'):
                for reproducer, kind, suffix in [(True, 'reproducer', ''), (False, 'control', '-control')]:
                    mode = 'tracked' if tracked else 'direct'
                    case_id = f'redline-mixed-run-{marker}-{mode}-{cut}{suffix}'
                    length = 1 if cut == 'before' else 2
                    replacement = ('' if tracked else 'o') if cut == 'before' else 'ur'
                    source_content = ('<w:r><w:t>ca</w:t>' + f'<w:{marker}/>' + '<w:t>ve</w:t></w:r>') if reproducer else t('cave') + mark
                    if reproducer:
                        accepted_content = t('c' + replacement) + mark + t('ve' if cut == 'before' else 'e')
                    else:
                        accepted_content = t('c' + replacement + ('ve' if cut == 'before' else 'e')) + mark
                    rev = Revisions()
                    if tracked:
                        if reproducer:
                            recorded = t('c') + rev.dele(t('a')) + (rev.ins(t(replacement)) if replacement else '') + mark
                            recorded += (t('ve') if cut == 'before' else rev.dele(t('v')) + t('e'))
                        else:
                            recorded = t('c') + rev.dele(t('a' if cut == 'before' else 'av'))
                            recorded += (rev.ins(t(replacement)) if replacement else '') + t('ve' if cut == 'before' else 'e') + mark
                    else:
                        recorded = accepted_content
                    source = corpus.file(case_id, 'source', body=document(source_content))
                    accepted = corpus.file(case_id, 'accepted', body=document(accepted_content))
                    rejected = corpus.file(case_id, 'rejected', body=document(source_content if tracked else accepted_content))
                    authored = corpus.file(case_id, 'authored-redline', body=document(recorded))
                    corpus.add(case_id, 'revisions', kind, 'JSv4/Docxodus#1337',
                        f'{mode} text edit {cut} a {marker}, ' + ('between two text nodes in one run' if reproducer else 'after the selected text'),
                        'replace-span', [dict(source, role='source')], {'accepted': accepted, 'rejected': rejected}, authored,
                        [{'type': 'paragraph-count', 'version': 1, 'scope': scope, 'story': 'body', 'count': 3} for scope in ('accepted', 'rejected')])
                    corpus.cases[-1]['spanEdit'] = {'version': 1, 'tracked': tracked, 'paragraphIndex': 1,
                        'start': 1, 'length': length, 'replacement': replacement}


def block_insertions(corpus):
    def table(text):
        return ('<w:tbl><w:tblPr/><w:tblGrid><w:gridCol w:w="2000"/></w:tblGrid><w:tr><w:tc>'
                '<w:tcPr><w:tcW w:w="2000" w:type="dxa"/><w:shd w:val="clear" w:fill="D9EAD3"/></w:tcPr>'
                + p(t(text)) + '</w:tc></w:tr></w:tbl>')
    opening, original, closing = p(t('Harbor opening.')), table('Harbor cell.'), p(t('Harbor closing.'))
    state = {'grid': [2000], 'rows': [{'before': 0, 'after': 0, 'height': None,
             'cells': [{'span': 1, 'width': 2000, 'type': 'dxa', 'fill': 'D9EAD3'}]}]}
    for operation in ('paragraph', 'rule', 'table'):
        for success, kind, suffix in [(False, 'reproducer', ''), (True, 'control', '-control')]:
            case_id = 'redline-block-insert-' + operation + suffix
            source = corpus.file(case_id, 'source', body=opening + original + closing)
            # The controls insert after the first body paragraph, before the existing table.
            extra = p(t('Harbor register note.')) if operation == 'paragraph' else p('') if operation == 'rule' else table('') + p('')
            body = opening + (extra if success else '') + original + closing
            expected = corpus.file(case_id, 'expected', body=body)
            authored = corpus.file(case_id, 'authored-output', body=body)
            assertions = [{'type': 'revision-count', 'version': 1, 'scope': 'output', 'max': 0},
                          {'type': 'paragraph-count', 'version': 1, 'scope': 'output', 'story': 'body', 'count': (5 if operation == 'table' else 4) if success else 3}]
            if not success:
                assertions.append({'type': 'table-state', 'version': 1, 'scope': 'output', 'state': state})
            corpus.add(case_id, 'tables', kind, 'JSv4/Docxodus#1331',
                       'Insert a ' + operation + ' beside ' + ('a valid body paragraph' if success else 'a cell anchor without block siblings'),
                       'block-insert', [dict(source, role='source')], {'output': expected}, authored, assertions)
            corpus.cases[-1]['blockInsert'] = {'version': 1, 'operation': operation,
                'anchorKind': 'p' if success else 'tc', 'position': 'after', 'markdown': 'Harbor register note.'}
            corpus.cases[-1]['editOutcome'] = {'success': success, 'errorCode': None if success else 'AnchorWrongKind',
                                             'versionDelta': 1 if success else 0, 'undoAvailable': success}


def pending_grid_columns(corpus):
    import copy

    def cell(text, width=2000, span=1, fill=None):
        return {'text': text, 'width': width, 'span': span, 'type': 'dxa', 'fill': fill}

    def row(cells, before=0, height=None):
        return {'before': before, 'after': 0, 'height': height, 'cells': cells}

    def document(grid, rows, previous_grid=None):
        rev = Revisions()
        def cell_properties(c):
            result = f'<w:tcW w:w="{c["width"]}" w:type="dxa"/>'
            if c['span'] > 1:
                result += f'<w:gridSpan w:val="{c["span"]}"/>'
            if c['fill'] is not None:
                result += f'<w:shd w:val="clear" w:fill="{c["fill"]}"/>'
            return result
        def row_properties(r):
            result = ''.join(f'<w:{name} w:val="{r[key]}"/>' for name, key in [('gridBefore', 'before'), ('gridAfter', 'after')] if r[key])
            return result + (f'<w:trHeight w:val="{r["height"]}"/>' if r['height'] is not None else '')
        def columns(values):
            return ''.join(f'<w:gridCol w:w="{v}"/>' for v in values)
        grid_xml = columns(grid)
        if previous_grid is not None:
            identifier = rev.next
            rev.next += 1
            grid_xml += f'<w:tblGridChange w:id="{identifier}"><w:tblGrid>{columns(previous_grid)}</w:tblGrid></w:tblGridChange>'
        row_xml = ''
        for r in rows:
            properties = row_properties(r)
            if 'previous' in r:
                properties += f'<w:trPrChange {rev.attrs("Prior Survey Reviewer")}><w:trPr>{row_properties(r["previous"])}</w:trPr></w:trPrChange>'
            cells = ''
            for c in r['cells']:
                cp = cell_properties(c)
                if 'previous' in c:
                    cp += f'<w:tcPrChange {rev.attrs("Prior Survey Reviewer")}><w:tcPr>{cell_properties(c["previous"])}</w:tcPr></w:tcPrChange>'
                cells += f'<w:tc><w:tcPr>{cp}</w:tcPr>{p(t(c["text"]))}</w:tc>'
            row_xml += '<w:tr>' + (f'<w:trPr>{properties}</w:trPr>' if properties else '') + cells + '</w:tr>'
        return {'body': p(t('Survey channel register.')) + f'<w:tbl><w:tblPr/><w:tblGrid>{grid_xml}</w:tblGrid>{row_xml}</w:tbl>' + p(t('Register closing remains.'))}

    for shape in ('plain', 'no-op', 'merged', 'omitted', 'merged-before', 'merged-after'):
        for action in (('insert',) if shape in {'merged-before', 'merged-after'} else ('insert', 'delete')):
            for pending, kind, suffix in [(True, 'reproducer', ''), (False, 'control', '-control')]:
                grid = [2000, 2000, 2000] if shape == 'omitted' else [2000, 2000]
                prior = grid if shape == 'no-op' else ([3000, 1000, 2000] if shape == 'omitted' else [3000, 1000])
                a, b, c, d, e = [cell(label) for label in ('Canal marker', 'Quay marker', 'Ridge marker', 'Jetty marker', 'Marsh marker')]
                rows = [row([a, b]), row([c, d])]
                index, position = 0, 'after'
                if shape.startswith('merged'):
                    merged = cell('Long reach marker', 4000, 2, 'D9EAD3')
                    if pending:
                        merged['previous'] = cell('Long reach marker', 4000, 2, 'FFF2CC')
                    rows = [row([merged]), row([a, b])]
                    index = 1 if shape == 'merged' else 0
                    position = 'before' if shape == 'merged-before' else 'after'
                elif shape == 'omitted':
                    rows = [row([a, b], 1, 480), row([c, d, e])]
                    if pending:
                        rows[0]['previous'] = row([], 1, 240)
                    index, position = 2, 'before'

                source = document(grid, copy.deepcopy(rows), prior if pending else None)
                expected_grid = prior if pending else grid
                if shape in {'plain', 'no-op'}:
                    if action == 'insert':
                        expected_grid = [expected_grid[0], expected_grid[0], expected_grid[1]]
                        expected_rows = [row([a, cell(''), b]), row([c, cell(''), d])]
                    else:
                        expected_grid = [expected_grid[1]]
                        expected_rows = [row([b]), row([d])]
                elif shape.startswith('merged'):
                    fill = 'FFF2CC' if pending else 'D9EAD3'
                    if action == 'insert':
                        if shape == 'merged-after':
                            previous_width = expected_grid[1]
                            expected_grid = [expected_grid[0], expected_grid[1], expected_grid[1]]
                            expected_rows = [row([cell('Long reach marker', 4000, 2, fill), cell('', previous_width, 1, fill)]), row([a, b, cell('')])]
                        elif shape == 'merged-before':
                            previous_width = expected_grid[0]
                            expected_grid = [expected_grid[0], expected_grid[0], expected_grid[1]]
                            expected_rows = [row([cell('', previous_width, 1, fill), cell('Long reach marker', 4000, 2, fill)]), row([cell(''), a, b])]
                        else:
                            expected_grid = [expected_grid[0], expected_grid[0], expected_grid[1]]
                            expected_rows = [row([cell('Long reach marker', 7000 if pending else 6000, 3, fill)]), row([a, cell(''), b])]
                    else:
                        expected_grid = [expected_grid[1]]
                        expected_rows = [row([cell('Long reach marker', 1000 if pending else 2000, 1, fill)]), row([b])]
                else:
                    height = 240 if pending else 480
                    if action == 'insert':
                        expected_grid = [expected_grid[0], expected_grid[0], expected_grid[1], expected_grid[2]]
                        expected_rows = [row([a, b], 2, height), row([cell(''), c, d, e])]
                    else:
                        expected_grid = expected_grid[1:]
                        expected_rows = [row([a, b], 0, height), row([d, e])]

                case_id = f'redline-pending-grid-{shape}-{action}{suffix}'
                input_record = corpus.file(case_id, 'source', **source)
                expected = corpus.file(case_id, 'expected', **document(expected_grid, expected_rows))
                authored = corpus.file(case_id, 'authored-output', **document(expected_grid, expected_rows))
                state = {'grid': expected_grid, 'rows': [dict(r, cells=[{k: value for k, value in item.items() if k != 'text'} for item in r['cells']]) for r in expected_rows]}
                corpus.add(case_id, 'tables', kind, 'JSv4/Docxodus#1342',
                           f'Untracked column {action}, {shape} rows, followed by resolving ' + ('pending formatting' if pending else 'a revision-free control'),
                           'column-edit', [dict(input_record, role='source')], {'output': expected}, authored,
                           [{'type': 'table-state', 'version': 1, 'scope': 'output', 'state': state},
                            {'type': 'revision-count', 'version': 1, 'scope': 'output', 'max': 0}])
                resolution = 'reject-each' if (action == 'delete') != (shape == 'merged') else 'reject-all'
                corpus.cases[-1]['columnEdit'] = {'version': 1, 'action': action, 'position': position,
                                                  'cellIndex': index, 'resolution': resolution}
                corpus.cases[-1]['revisionRegistry'] = {'version': 1, 'count': 0}


# ---------------------------------------------------------------------------------------------
# Docxodus #1165: a field's characters where its result changes beside a boundary both sides share
# ---------------------------------------------------------------------------------------------

def fields(corpus):
    opening = p(t('Survey register for the north ridge.'))
    target = p(bookmark(True, 1, '_RefRidge') + t('Ridge station inspected.') + bookmark(False, 1))
    instruction = ' PAGEREF _RefRidge \\h '
    tab = '<w:r><w:tab/></w:r>'
    for name, before, after, kind, description in [
            ('redline-field-result-beside-edit', t('Alpha beta '), t('Alpha '), 'reproducer',
             'PAGEREF result changes from 1 to 7 while the word before the field is deleted'),
            ('redline-field-result-end-control', t('Alpha '), t('Alpha '), 'control',
             'PAGEREF result that ends its paragraph changes from 1 to 7; nothing else in the paragraph changes'),
            ('redline-field-result-tab-control', t('Alpha') + tab, t('Alpha') + tab, 'control',
             'PAGEREF result after a tab changes from 1 to 7; nothing else in the paragraph changes')]:
        def body(state, rev=None):
            if rev is not None:
                lead = before if before == after else t('Alpha ') + rev.dele(t('beta '))
                runs = rev.dele(t('1')) + rev.ins(t('7'))
            else:
                lead = before if state == 'left' else after
                runs = t('1' if state == 'left' else '7')
            return opening + target + p(lead + field(instruction, runs)) + p(t(CLOSING))
        corpus.compare(name, 'fields', kind, 'JSv4/Docxodus#1165', description,
                       {'body': body('left')}, {'body': body('right')}, {'body': body('right', Revisions())},
                       [untracked('Survey register for the north ridge.', 'Alpha', CLOSING)])
    # Table-of-contents entries end with a nested PAGEREF whose result is the entry's page number.
    headings = [('_Toc101', 'Ridge survey'), ('_Toc102', 'Valley survey')]
    def toc(pages, titles, rev=None, changed=()):
        def heading(title, revised):
            if rev is None or title == revised:
                return t(revised)
            a, b = title.split(' '), revised.split(' ')
            head = next(i for i in range(len(a) + 1) if i == len(a) or i == len(b) or a[i] != b[i])
            tail = next(i for i in range(len(a) + 1) if i == len(a) - head or i == len(b) - head or a[-1 - i] != b[-1 - i])
            before = ' '.join(a[:head]) + ' ' if head else ''
            after = ' ' + ' '.join(a[len(a) - tail:]) if tail else ''
            old, new = ' '.join(a[head:len(a) - tail]), ' '.join(b[head:len(b) - tail])
            middle = (rev.dele(t(old)) if old else '') + (rev.ins(t(new + (' ' if not old and after else ''))) if new else '')
            if not old and after:
                after = after[1:]
            return (t(before) if before else '') + middle + (t(after) if after else '')
        entries = []
        for index, ((name, title), page, revised) in enumerate(zip(headings, pages, titles)):
            if rev is not None and index in changed:
                old, new = page
                result = rev.dele(t(old)) + rev.ins(t(new))
            else:
                result = t(page if isinstance(page, str) else page[1])
            label = heading(title, revised)
            content = (field(' TOC \\o "1-1" \\h \\z \\u ', '', end=False) if index == 0 else '') + label + '<w:r><w:tab/></w:r>' + field(f' PAGEREF {name} \\h ', result)
            entries.append(p(content, '<w:pStyle w:val="TOC1"/><w:tabs><w:tab w:val="right" w:leader="dot" w:pos="9350"/></w:tabs>'))
        entries.append(p(field('', '', begin=False)))
        # Each bookmarked heading carries the title its entry shows.
        sections = ''.join(p(bookmark(True, 10 + i, name) + heading(title, revised) + bookmark(False, 10 + i)) + p(t(f'{title} notes are filed.'))
                           for i, ((name, title), revised) in enumerate(zip(headings, titles)))
        return ''.join(entries) + sections + p(t(CLOSING))
    styles = styles_part(STYLE_TOC)
    names = [title for _, title in headings]
    for name, left_pages, right_pages, right_titles, kind, description in [
            ('redline-field-toc-page-numbers', ['1', '2'], ['2', '3'], names, 'reproducer',
             'Table of contents whose two entry page numbers change from 1 and 2 to 2 and 3'),
            ('redline-field-toc-entry-retitled-control', ['1', '2'], ['1', '3'], ['Ridge survey', 'Valley ridge survey'], 'control',
             'A word is inserted inside the second heading, away from its bookmark ends; its table-of-contents entry changes both its title and its page number'),
            ('redline-field-toc-page-number-control', ['1', '2'], ['1', '3'], names, 'control',
             'Table of contents whose second entry page number alone changes from 2 to 3')]:
        changed = [i for i, (a, b) in enumerate(zip(left_pages, right_pages)) if a != b]
        redline_pages = [(a, b) if a != b else a for a, b in zip(left_pages, right_pages)]
        right_body = toc(right_pages, right_titles)
        corpus.compare(name, 'fields', kind, 'JSv4/Docxodus#1165', description,
                       {'body': toc(left_pages, names), 'styles': styles}, {'body': right_body, 'styles': styles},
                       {'body': toc(redline_pages, right_titles, Revisions(), changed), 'styles': styles},
                       [untracked('Ridge survey', 'Ridge survey notes are filed.', CLOSING)])
    # A field opens in one paragraph and closes in the next; text changes beside its end.
    quote = ' QUOTE "First line" '
    for name, before, after, description in [
            ('redline-field-shared-end-append', 'Second line', ' today', 'appends text before the shared field end'),
            ('redline-field-shared-end-trim', 'Second line extended', None, 'trims text before the shared field end'),
            ('redline-field-shared-end-control', 'Second line', 'opening', 'edits the opening paragraph away from the field end')]:
        def body(state, rev=None):
            if rev is not None:
                if after == 'opening':
                    p1, p2 = t('Opening line ') + rev.ins(t('now ')), t(before)
                elif after is None:
                    p1, p2 = t('Opening line '), t('Second line') + rev.dele(t(' extended'))
                else:
                    p1, p2 = t('Opening line '), t(before) + rev.ins(t(after))
            elif state == 'right':
                p1 = t('Opening line now ') if after == 'opening' else t('Opening line ')
                p2 = t('Second line') if after is None else t(before) if after == 'opening' else t(before + after)
            else:
                p1, p2 = t('Opening line '), t(before)
            return (p(t('Field register opening paragraph.')) + p(p1 + field(quote, t('First line'), end=False))
                    + p(field('', p2, begin=False)) + p(t(CLOSING)))
        kind = 'control' if name.endswith('control') else 'reproducer'
        corpus.compare(name, 'fields', kind, 'JSv4/Docxodus#1165', 'Field spanning two paragraphs; the revision ' + description,
                       {'body': body('left')}, {'body': body('right')}, {'body': body('right', Revisions())},
                       [untracked('Field register opening paragraph.', CLOSING)])


# ---------------------------------------------------------------------------------------------
# Docxodus #1166: a paragraph closing one field and opening another
# ---------------------------------------------------------------------------------------------

def sdt_fields(corpus):
    first, second = ' QUOTE "first result" ', ' QUOTE "second result" '
    for name, wrapped, split, description in [
            ('redline-field-close-open-sdt', True, False, 'inside a block content control, one paragraph closes the first field and opens the second'),
            ('redline-field-close-open-body', False, False, 'one body paragraph closes the first field and opens the second'),
            ('redline-field-close-open-sdt-control', True, True, 'inside a block content control, the first field closes and the second opens in separate paragraphs')]:
        def body(state, rev=None):
            middle = t(' middle ')
            if state == 'right':
                middle = t(' middle ') + (rev.ins(t('part ')) if rev else t('part '))
            lead = p(t('Lead ') + field(first, t('first result'), end=False))
            if split:
                inner = p(field('', t('first tail'), begin=False) + middle) + p(field(second, t('second result'), end=False))
            else:
                inner = p(field('', t('first tail'), begin=False) + middle + field(second, t('second result'), end=False))
            tail = p(field('', t('second tail'), begin=False) + t(' ending.'))
            return p(t('Register opening paragraph.')) + lead + (sdt(inner, 'FieldBlock') if wrapped else inner) + tail + p(t(CLOSING))
        corpus.compare(name, 'fields', 'control' if split else 'reproducer', 'JSv4/Docxodus#1166',
                       'Two paragraph-spanning fields where ' + description + '; text is inserted beside the closing field character',
                       {'body': body('left')}, {'body': body('right')}, {'body': body('right', Revisions())},
                       [untracked('Register opening paragraph.', 'Lead', 'ending.', CLOSING)])


# ---------------------------------------------------------------------------------------------
# Docxodus #1167: a comment opening before a wrapper the comparison replaces and closing inside it
# ---------------------------------------------------------------------------------------------

def comments(corpus):
    note = comment(1, 'Check the clause wording.')
    for wrapper in ('sdt', 'customxml'):
        wrap = (lambda blocks: sdt(blocks, 'Clause')) if wrapper == 'sdt' else (lambda blocks: custom_block(blocks, 'clause'))
        for straddle in (True, False):
            def body(state, rev=None):
                revised = t('Clause text first.')
                if state == 'right':
                    revised = t('Clause text first') + (rev.ins(t(', revised')) if rev else t(', revised')) + t('.')
                if straddle:
                    lead = p(t('Before the clause ') + comment_marks('rangeStart', 1) + t('the review begins.'))
                    inner = p(revised) + comment_marks('rangeEnd', 1) + p(t('Clause text second.') + comment_marks('reference', 1))
                else:
                    lead = p(t('Before the clause ') + comment_marks('rangeStart', 1) + t('the review begins.')
                             + comment_marks('rangeEnd', 1) + comment_marks('reference', 1))
                    inner = p(revised) + p(t('Clause text second.'))
                return lead + wrap(inner) + p(t(CLOSING))
            def replaced(rev):
                # The comparison replaces this wrapper whole. One shared range start cannot serve both
                # copies, so the authored redline splits the comment: the original for the deleted
                # copy and reject, a copy with its own start for the inserted copy and accept.
                lead = p(t('Before the clause ') + rev.dele(comment_marks('rangeStart', 1)) + rev.ins(comment_marks('rangeStart', 2)) + t('the review begins.'))
                def copy(kind, identifier, first):
                    wrap = rev.dele if kind == 'del' else rev.ins
                    return wrap_block(p(wrap(t(first)), mark=rev.mark(kind)) + wrap(comment_marks('rangeEnd', identifier))
                                      + p(wrap(t('Clause text second.')) + wrap(comment_marks('reference', identifier)), mark=rev.mark(kind)))
                return lead + copy('del', 1, 'Clause text first.') + copy('ins', 2, 'Clause text first, revised.') + p(t(CLOSING))
            wrap_block = wrap
            label = 'block content control' if wrapper == 'sdt' else 'block custom XML element'
            name = f'redline-comment-straddles-{wrapper}' + ('' if straddle else '-control')
            authored = ({'body': replaced(Revisions()), 'comments': note + comment(2, 'Check the clause wording.')} if straddle
                        else {'body': body('right', Revisions()), 'comments': note})
            corpus.compare(name, 'comments', 'reproducer' if straddle else 'control', 'JSv4/Docxodus#1167',
                           ('Comment opening before a ' + label + ' and ending between its paragraphs, with its reference inside it' if straddle
                            else 'Comment wholly before a ' + label) + '; text is inserted inside the wrapper',
                           {'body': body('left'), 'comments': note}, {'body': body('right'), 'comments': note}, authored,
                           [untracked('Before the clause', CLOSING)])


# ---------------------------------------------------------------------------------------------
# Docxodus #1170: paragraph ids in a redline stay unique across the package and in range
# ---------------------------------------------------------------------------------------------

def para_ids(corpus):
    for name, body_id, wrapped_ids, kind, description in [
            ('redline-comment-para-id-collision', '00000013', False, 'reproducer',
             'the first body paragraph id is one past the largest comment paragraph id'),
            ('redline-wrapper-para-id-copies', '00004000', True, 'reproducer',
             'every paragraph inside the content control carries a paragraph id'),
            ('redline-comment-para-id-control', '00004000', False, 'control',
             'only the paragraphs outside the content control carry ids, far from the comment ids')]:
        notes = comment(1, 'Inside the clause.', para_id='00000011') + comment(2, 'Spans the clause blocks.', para_id='00000012')
        def body(state, rev=None):
            second = t('Clause text second.')
            if state == 'right':
                second = t('Clause text second') + (rev.ins(t(', amended')) if rev else t(', amended')) + t('.')
            ids = ['00000020', '00000021', '00000022'] if wrapped_ids else [None, None, None]
            inner = (p(comment_marks('rangeStart', 1) + t('Clause text first.') + comment_marks('rangeEnd', 1) + comment_marks('reference', 1), para_id=ids[0])
                     + comment_marks('rangeStart', 2) + p(second, para_id=ids[1])
                     + p(t('Clause text third.') + comment_marks('rangeEnd', 2) + comment_marks('reference', 2), para_id=ids[2]))
            return p(t('Register opening paragraph.'), para_id=body_id) + sdt(inner, 'Clause') + p(t(CLOSING), para_id='00004001')
        def replaced(rev):
            # The authored redline replaces the content control whole, as the comparison does for a
            # comment range between its blocks: the deleted copy keeps the original comments and
            # paragraph ids, the inserted copy carries comment copies under fresh ids.
            def copy(kind, ids, first, second, text):
                wrap = rev.dele if kind == 'del' else rev.ins
                return sdt(p(wrap(comment_marks('rangeStart', first)) + wrap(t('Clause text first.')) + wrap(comment_marks('rangeEnd', first))
                             + wrap(comment_marks('reference', first)), mark=rev.mark(kind), para_id=ids[0])
                           + wrap(comment_marks('rangeStart', second)) + p(wrap(t(text)), mark=rev.mark(kind), para_id=ids[1])
                           + p(wrap(t('Clause text third.')) + wrap(comment_marks('rangeEnd', second)) + wrap(comment_marks('reference', second)),
                               mark=rev.mark(kind), para_id=ids[2]), 'Clause')
            old_ids = ['00000020', '00000021', '00000022'] if wrapped_ids else [None] * 3
            new_ids = ['00000023', '00000024', '00000025'] if wrapped_ids else [None] * 3
            return (p(t('Register opening paragraph.'), para_id=body_id) + copy('del', old_ids, 1, 2, 'Clause text second.')
                    + copy('ins', new_ids, 3, 4, 'Clause text second, amended.') + p(t(CLOSING), para_id='00004001'))
        copies = notes + comment(3, 'Inside the clause.', para_id='00000014') + comment(4, 'Spans the clause blocks.', para_id='00000015')
        corpus.compare(name, 'comments', kind, 'JSv4/Docxodus#1170',
                       'Comments inside a content control the comparison replaces whole; ' + description,
                       {'body': body('left'), 'comments': notes}, {'body': body('right'), 'comments': notes},
                       {'body': replaced(Revisions()), 'comments': copies},
                       [untracked('Register opening paragraph.', CLOSING), {'type': 'para-ids-valid', 'version': 1, 'scope': 'redline'}])


# ---------------------------------------------------------------------------------------------
# Docxodus #1174: a bookmark-only change in an otherwise unchanged header
# ---------------------------------------------------------------------------------------------

def header_bookmarks(corpus):
    for name, story in [('redline-header-bookmark-only', 'header'), ('redline-body-bookmark-only-control', 'body')]:
        def blocks(state, rev=None, prefix='Header'):
            first, second = p(t(f'{prefix} first line.')), p(t(f'{prefix} second line.'))
            if state == 'left':
                return first + second
            start, end = bookmark(True, 40, 'MarkedLine'), bookmark(False, 40)
            if rev is not None:
                start, end = rev.ins(start), rev.ins(end)
            return first + start + second + end
        def document(state, rev=None):
            if story == 'header':
                return {'body': p(t('Body text is unchanged.')) + p(t(CLOSING)), 'header': blocks(state, rev)}
            return {'body': blocks(state, rev, 'Body') + p(t(CLOSING)), 'header': p(t('Header first line.'))}
        corpus.compare(name, 'bookmarks', 'reproducer' if story == 'header' else 'control', 'JSv4/Docxodus#1174',
                       'The only difference is a bookmark around the second ' + story + ' paragraph',
                       document('left'), document('right'), document('right', Revisions()),
                       [untracked(f'{story.title()} first line.', f'{story.title()} second line.', story='headers' if story == 'header' else 'body')])


# ---------------------------------------------------------------------------------------------
# Docxodus #1183: a bookmark ending between blocks must not stop the paragraph fold
# ---------------------------------------------------------------------------------------------

def folds(corpus):
    rest = ['Budget review is scheduled for Monday.', 'Hiring plan is attached.']
    heading = 'Quarterly planning notes'
    cells = [['R1C1', 'R1C2'], ['R2C1', 'R2C2']]
    # Found while authoring this suite: replacing the last word of a bookmarked paragraph puts the
    # bookmark end before the deleted word on reject. The control inserts a word inside the range.
    for name, revised, kind in [('redline-bookmark-end-after-replaced-word', 'Valley study', 'reproducer'),
                                ('redline-bookmark-end-after-replaced-word-control', 'Valley ridge survey', 'control')]:
        def marked(content):
            return p(t('Opening line of the survey.')) + p(bookmark(True, 5, '_Toc5') + content + bookmark(False, 5)) + p(t(CLOSING))
        rev = Revisions()
        tracked = (t('Valley ') + rev.dele(t('survey')) + rev.ins(t('study'))) if kind == 'reproducer' else (t('Valley ') + rev.ins(t('ridge ')) + t('survey'))
        corpus.compare(name, 'bookmarks', kind, 'JSv4/Docxodus#1218',
                       'Bookmarked paragraph whose ' + ('last word is replaced' if kind == 'reproducer' else 'text gains a word inside the bookmark'),
                       {'body': marked(t('Valley survey'))}, {'body': marked(t(revised))}, {'body': marked(tracked)},
                       [untracked('Opening line of the survey.', 'Valley', CLOSING)])
    for name, between, right_kind in [('redline-bookmark-between-blocks-fold-text', True, 'text'),
                                      ('redline-bookmark-between-blocks-fold-text-control', False, 'text'),
                                      ('redline-bookmark-between-blocks-fold-table', True, 'table'),
                                      ('redline-bookmark-between-blocks-fold-table-control', False, 'table')]:
        def left_body():
            start, end = bookmark(True, 0, '_Toc1'), bookmark(False, 0)
            return p(start + t(heading) + ('' if between else end)) + (end if between else '') + ''.join(p(t(x)) for x in rest)
        def right_body():
            if right_kind == 'text':
                return p(t('Draft agenda for the offsite.'))
            return table([[p(t(c)) for c in row] for row in cells], (3000, 3000)) + p()
        def redline_body(rev):
            # The revised document's last paragraph folds into the deleted heading: one paragraph
            # mark is reused, the later deleted paragraphs merge into the final one.
            start, end = rev.dele(bookmark(True, 0, '_Toc1')), rev.dele(bookmark(False, 0))
            inserted = rev.ins(t('Draft agenda for the offsite.')) if right_kind == 'text' else ''
            # In the table case the right document's empty final paragraph is the original's final
            # mark, so the heading's mark is deleted too.
            first = p(start + inserted + rev.dele(t(heading)) + ('' if between else end),
                      mark=rev.mark('del') if right_kind == 'table' else '') + (end if between else '')
            gone = p(rev.dele(t(rest[0])), mark=rev.mark('del')) + p(rev.dele(t(rest[1])))
            lead = ''
            if right_kind == 'table':
                lead = table([[p(rev.ins(t(c)), mark=rev.mark('ins')) for c in row] for row in cells], (3000, 3000),
                             row_props=[rev.mark('ins'), rev.mark('ins')])
            return lead + first + gone
        expected = 3 + (4 if right_kind == 'table' else 0)
        corpus.compare(name, 'bookmarks', 'control' if name.endswith('control') else 'reproducer', 'JSv4/Docxodus#1183',
                       'Three paragraphs whose heading bookmark ends ' + ('between blocks' if between else 'inside the paragraph')
                       + ', replaced by ' + ('one paragraph' if right_kind == 'text' else 'a two-by-two table and an empty paragraph')
                       + '; the redline keeps the folded paragraph count',
                       {'body': left_body()}, {'body': right_body()}, {'body': redline_body(Revisions())},
                       [paragraph_count(expected)])


# ---------------------------------------------------------------------------------------------
# Docxodus #1184: one style id used for styles of different types
# ---------------------------------------------------------------------------------------------

def styles(corpus):
    paragraph_style = '<w:style w:type="paragraph" w:customStyle="1" w:styleId="DocID"><w:name w:val="DocID"/><w:basedOn w:val="Normal"/><w:rPr><w:sz w:val="16"/></w:rPr></w:style>'
    character_style = '<w:style w:type="character" w:customStyle="1" w:styleId="DocID"><w:name w:val="DocID"/><w:rPr><w:b w:val="0"/><w:sz w:val="16"/></w:rPr></w:style>'
    other_paragraph = '<w:style w:type="paragraph" w:customStyle="1" w:styleId="DocID"><w:name w:val="DocID"/><w:basedOn w:val="Normal"/><w:rPr><w:sz w:val="18"/></w:rPr></w:style>'
    for name, right_style in [('redline-style-id-cross-type', character_style), ('redline-style-id-same-type-control', other_paragraph)]:
        def body(word, rev=None):
            text = t('The ') + (rev.dele(t('original')) + rev.ins(t('revised')) if rev else t(word)) + t(' paragraph.')
            return p(text) + p(t(CLOSING))
        corpus.compare(name, 'styles', 'reproducer' if right_style is character_style else 'control', 'JSv4/Docxodus#1184',
                       'Unreferenced style id DocID is a paragraph style in the original and a '
                       + ('character' if right_style is character_style else 'different paragraph') + ' style in the revision',
                       {'body': body('original'), 'styles': styles_part(paragraph_style)},
                       {'body': body('revised'), 'styles': styles_part(right_style)},
                       {'body': body(None, Revisions()), 'styles': styles_part(paragraph_style)},
                       [untracked('The', 'paragraph.', CLOSING), {'type': 'style-ids-unique', 'version': 1, 'scope': 'redline'}])


# ---------------------------------------------------------------------------------------------
# Docxodus #1176: rejecting revisions held by an inline customXml, math or a ruby base
# ---------------------------------------------------------------------------------------------

def rejects(corpus):
    def math_run(text):
        return f'<m:r><m:t>{escape(text)}</m:t></m:r>'
    def holder(kind, inner):
        if kind == 'customxml':
            return f'<w:customXml w:element="term">{inner}</w:customXml>'
        if kind == 'math':
            return f'<m:oMath>{inner}</m:oMath>'
        if kind == 'ruby':
            return ('<w:r><w:ruby><w:rubyPr><w:rubyAlign w:val="center"/><w:hps w:val="11"/><w:hpsRaise w:val="20"/>'
                    '<w:hpsBaseText w:val="22"/><w:lid w:val="en-US"/></w:rubyPr>'
                    f'<w:rt>{t("gloss")}</w:rt><w:rubyBase>{inner}</w:rubyBase></w:ruby></w:r>')
        return inner
    for kind, label in [('customxml', 'an inline custom XML element'), ('math', 'an Office Math zone'),
                        ('ruby', 'a ruby base'), ('direct', 'the paragraph itself')]:
        def content(tracked, rev=None):
            if kind == 'math':
                middle = rev.ins(math_run('+y')) + rev.dele(math_run('-z')) if tracked else math_run('-z')
                return math_run('x') + middle + math_run('=w')
            middle = (rev.ins(t('added ')) + rev.dele(t('removed '))) if tracked else t('removed ')
            return t('alpha ') + middle + t('omega')
        def body(tracked, rev=None):
            return p(t('Ledger ') + holder(kind, content(tracked, rev)) + t(' closes.')) + p(t(CLOSING))
        name = 'redline-reject-' + kind + ('-control' if kind == 'direct' else '')
        original = corpus.file(name, 'original', body=body(False))
        tracked = corpus.file(name, 'tracked', body=body(True, Revisions()))
        corpus.add(name, 'revisions', 'control' if kind == 'direct' else 'reproducer', 'JSv4/Docxodus#1176',
                   'Rejecting one insertion and one deletion held by ' + label, 'reject',
                   [dict(tracked, role='input')], {'output': original}, original,
                   [{'type': 'revision-count', 'version': 1, 'scope': 'output', 'max': 0}])


# ---------------------------------------------------------------------------------------------
# Docxodus #1189: a math object follows the revision marks on its control character
# ---------------------------------------------------------------------------------------------

def math_control_revisions(corpus):
    """A fraction whose control character (m:fPr/m:ctrlPr) was inserted and later deleted, the only
    nesting CT_MathCtrlIns allows, beside a fraction that was only deleted. Word 2024 removes the
    whole object on Accept All in both, and on Reject All of the nested form; the expected documents
    are authored from those endpoints, never from a candidate result."""
    def math_run(text):
        return f'<m:r><m:t>{escape(text)}</m:t></m:r>'

    def body(fraction=''):
        return (p(t('Juniper ratio ledger.')) + p(f'<m:oMath>{math_run("A=")}{fraction}{math_run("+B")}</m:oMath>')
                + p(t(CLOSING)))

    def fraction(shape, rev):
        deleted = shape == 'deleted-control'
        control = (f'<w:del {rev.attrs(AUTHOR)}><w:rPr/></w:del>' if deleted else
                   f'<w:ins {rev.attrs(AUTHOR)}><w:del {rev.attrs("Second Reviewer")}><w:rPr/></w:del></w:ins>')
        wrap = (lambda run: f'<w:del {rev.attrs(AUTHOR)}>{run}</w:del>') if deleted else rev.ins
        return (f'<m:f><m:fPr><m:ctrlPr>{control}</m:ctrlPr></m:fPr><m:num>{wrap(math_run("1"))}</m:num>'
                f'<m:den>{wrap(math_run("2"))}</m:den></m:f>')

    for operation, shape, kind in [('accept', 'inserted-deleted', 'reproducer'), ('accept', 'deleted-control', 'control'),
                                   ('reject', 'inserted-deleted', 'control')]:
        name = f'redline-{operation}-math-control-{shape}'
        tracked = corpus.file(name, 'tracked', body=body(fraction(shape, Revisions())))
        expected = corpus.file(name, 'expected', body=body())
        label = ('inserted and then deleted' if shape == 'inserted-deleted' else 'deleted')
        corpus.add(name, 'revisions', kind, 'JSv4/Docxodus#1189',
                   f'{operation.capitalize()}ing a fraction whose control character was {label}', operation,
                   [dict(tracked, role='input')], {'output': expected}, expected,
                   [{'type': 'revision-count', 'version': 1, 'scope': 'output', 'max': 0}])


# ---------------------------------------------------------------------------------------------
# Docxodus #1175: N-way consolidation keeps a reviewer's block-level bookmarks
# ---------------------------------------------------------------------------------------------

def consolidate(corpus):
    for name, change in [('redline-consolidate-cell-bookmark', 'bookmark'), ('redline-consolidate-cell-text-control', 'text')]:
        def body(first_edit, second_edit, rev=None):
            opening = t('Ledger opening')
            if second_edit:
                opening += rev.ins(t(' revised'), 'Reviewer2') if rev else t(' revised')
            first = p(t('Entry alpha first.'))
            second_text = t('Entry alpha second')
            if first_edit and change == 'text':
                second_text += rev.ins(t(', checked'), 'Reviewer1') if rev else t(', checked')
            second = p(second_text + t('.'))
            if first_edit and change == 'bookmark':
                start, end = bookmark(True, 60, 'ReviewedEntry'), bookmark(False, 60)
                if rev:
                    start, end = rev.ins(start, 'Reviewer1'), rev.ins(end, 'Reviewer1')
                second = start + second + end
            return p(opening + t('.')) + table([[first + second, p(t('Entry beta.'))]]) + p(t(CLOSING))
        files = {role: corpus.file(name, role, body=body(*edits)) for role, edits in
                 [('base', (False, False)), ('reviewer1', (True, False)), ('reviewer2', (False, True)), ('merged', (True, True))]}
        authored = corpus.file(name, 'authored-redline', body=body(True, True, Revisions()))
        label = {'bookmark': 'adds a bookmark around an entry', 'text': 'edits an entry'}[change]
        corpus.add(name, 'consolidate', 'control' if change == 'text' else 'reproducer', 'JSv4/Docxodus#1175',
                   'Two reviewers: the first ' + label + ' inside a table cell, the second edits the opening paragraph', 'consolidate',
                   [dict(files['base'], role='base'), dict(files['reviewer1'], role='reviewer', author='Reviewer1'),
                    dict(files['reviewer2'], role='reviewer', author='Reviewer2')],
                   {'accepted': files['merged'], 'rejected': files['base']}, authored,
                   [untracked('Ledger opening', 'Entry alpha first.', CLOSING)])


def table_boundary_bookmarks(corpus):
    for operation in ('compare', 'consolidate'):
        for level in ('tbl', 'tr', 'p'):
            name = 'redline-boundary-bookmark-' + operation + '-' + ('paragraph-control' if level == 'p' else level)
            def body(marked, edited, rev=None):
                start, end = (bookmark(True, 73, 'HazelBoundary'), bookmark(False, 73)) if marked and level != 'p' else ('', '')
                if marked and rev and level != 'p':
                    start, end = rev.ins(start, 'Reviewer1'), rev.ins(end, 'Reviewer1')
                value = t('Hazel lower') + ((rev.ins(t(' revised'), 'Reviewer2') if rev else t(' revised')) if edited else '')
                content = table([[p(t('Hazel upper')), p(t('Birch upper'))], [p(value), p(t('Birch lower'))]])
                if level == 'tbl':
                    content = content.replace('</w:tr><w:tr>', '</w:tr>' + start + '<w:tr>', 1).replace('</w:tbl>', end + '</w:tbl>')
                elif level == 'tr':
                    content = content.replace('</w:tc><w:tc>', '</w:tc>' + start + '<w:tc>', 1).replace('</w:tc></w:tr>', '</w:tc>' + end + '</w:tr>', 1)
                else:
                    content = content.replace(t('Birch upper'), start + t('Birch upper') +
                        ((rev.ins(t(' checked'), 'Reviewer1') if rev else t(' checked')) if marked else '') + end, 1)
                return p(t('Hazel boundary ledger')) + content + p(t(CLOSING))
            variants = [(False, False), (True, False)] + ([(False, True)] if operation == 'consolidate' else [])
            inputs = []
            for index, variant in enumerate(variants):
                record = corpus.file(name, 'source-' + str(index), body=body(*variant))
                role = ('left' if index == 0 else 'right') if operation == 'compare' else ('base' if index == 0 else 'reviewer')
                inputs.append(dict(record, role=role, **({'author': 'Reviewer' + str(index)} if role == 'reviewer' else {})))
            accepted = corpus.file(name, 'accepted', body=body(True, operation == 'consolidate'))
            authored = corpus.file(name, 'authored-redline', body=body(True, operation == 'consolidate', Revisions()))
            corpus.add(name, 'bookmarks', 'control' if level == 'p' else 'reproducer', 'JSv4/Docxodus#1190',
                       operation.title() + (' independent plain-text edits (control)' if level == 'p' else
                           ' a bookmark directly in ' + level + ', with an independent table edit for consolidation'),
                       operation, inputs, {'accepted': accepted, 'rejected': {k: inputs[0][k] for k in ('path', 'sha256')}}, authored,
                       [untracked('Hazel upper', 'Birch upper', CLOSING)])


# ---------------------------------------------------------------------------------------------
# Identity calibration: an exact package and a differently serialized equal document
# ---------------------------------------------------------------------------------------------

def inline_custom_xml(corpus):
    for wrapped in (True, False):
        name = 'redline-inline-customxml' if wrapped else 'redline-inline-hyperlink-control'
        def body(content):
            return (p(t('MapleBefore ') + custom_xml_link(content, wrapped) + t(' MapleAfter'))
                    + p(bookmark(True, 91, 'BirchTarget') + t('BirchTarget.') + bookmark(False, 91)))
        rev = Revisions()
        corpus.compare(name, 'revisions', 'reproducer' if wrapped else 'control', 'JSv4/Docxodus#1188',
                       'Edited inline custom XML inside a hyperlink' if wrapped else 'The same edit inside a plain hyperlink',
                       {'body': body(t('OakOpened'))}, {'body': body(t('OakClosed'))},
                       {'body': body(rev.dele(t('OakOpened')) + rev.ins(t('OakClosed')))},
                       [untracked('MapleBefore', 'MapleAfter', 'BirchTarget.')])



def comment_views(corpus):
    for case in comment_view_cases():
        name = 'redline-' + case['id']
        def file(role, document):
            return corpus.file(name, role, body=document['body'], comments=document['comments_xml'])
        inputs = [file(str(i), document) for i, document in enumerate(case['sources'])]
        expected = {view: file(view, document) for view, document in zip(('accepted', 'rejected'), case['expected'])}
        rev = Revisions()
        if case['operation'] == 'compare':
            before, after = case['wrappers']
            if case['control']:
                body = case['sources'][0]['body']
                # Replace only the literal inner word, retaining one wrapper and one comment.
                from .fixtures import run
                body = body.replace(run('Cedar inner clause'), t('Cedar ') + rev.dele(t('inner')) + rev.ins(t('revised')) + t(' clause'))
                notes = comment_view_note()
            else:
                body = p(t('Maple opening') + rev.dele(comment_view_mark('RangeStart', 11))
                         + rev.ins(comment_view_mark('RangeStart', 12)))
                for wrapper, kind, identifier in [(before, 'del', 11), (after, 'ins', 12)]:
                    mark = rev.dele if kind == 'del' else rev.ins
                    body += comment_view_wrapper(wrapper, p(mark(t('Cedar inner clause'))
                        + mark(comment_view_mark('RangeEnd', identifier)) + mark(comment_view_mark('Reference', identifier)),
                        mark=rev.mark(kind)))
                body += p(t('Birch closing'))
                notes = comment_view_note(11) + comment_view_note(12)
            roles = [dict(inputs[0], role='left'), dict(inputs[1], role='right')]
        else:
            opening = t('Maple clause')
            if not case['control']:
                opening = (rev.ins(comment_view_mark('RangeStart'), 'Reviewer1') + opening
                           + rev.ins(comment_view_mark('RangeEnd'), 'Reviewer1')
                           + rev.ins(comment_view_mark('Reference'), 'Reviewer1'))
            body = p(opening) + p(t('Birch closing') + rev.ins(t(' revised'), 'Reviewer2'))
            notes = None if case['control'] else comment_view_note()
            roles = [dict(inputs[0], role='base')] + [dict(item, role='reviewer', author=f'Reviewer{i}')
                                                     for i, item in enumerate(inputs[1:], 1)]
        authored = corpus.file(name, 'authored-redline', body=body, comments=notes)
        corpus.add(name, 'comments', 'control' if case['control'] else 'reproducer', f"JSv4/Docxodus#{case['issue']}",
                   'Exact comment anchors across a one-sided wrapper' if case['operation'] == 'compare' else
                   'A reviewer adds a comment to unchanged text while another edits a separate paragraph',
                   case['operation'], roles, expected, authored)


def removed_comments(corpus):
    for case in removed_comment_cases():
        rev = Revisions()
        content = (rev.dele(comment_view_mark('RangeStart', 0)) + p(t('Dune clause'))
                   + rev.dele(comment_view_mark('RangeEnd', 0))
                   + p(t('Reed tail') + (rev.ins(t(' revised')) if case['edited'] else '')
                       + rev.dele(comment_view_mark('Reference', 0))))
        authored = dict(body=content, comments=comment_view_note(0, 'Check dune clause'))
        corpus.compare('redline-' + case['id'], 'comments', 'control' if case['control'] else 'reproducer',
                       'JSv4/Docxodus#1211', case['description'],
                       *[dict(body=s['body'], comments=s['comments_xml']) for s in case['sources']], authored)


def duplicate_comments(corpus):
    for case in duplicate_comment_cases():
        name = 'redline-' + case['id']
        def file(role, document):
            return corpus.file(name, role, body=document['body'], comments=document['comments_xml'])
        inputs = [dict(file(role, document), role=role)
                  for role, document in zip(('left', 'right'), case['sources'])]
        expected = {view: file(view, document) for view, document in zip(('accepted', 'rejected'), case['expected'])}
        rev = Revisions()
        body = p(t('Maple opening'))
        for tag, kind, identifier in [('Maple', 'del', 11), ('Birch', 'ins', 12)]:
            mark = rev.dele if kind == 'del' else rev.ins
            content = (mark(comment_view_mark('RangeStart', identifier)) + mark(t('Cedar clause' if tag == 'Maple' else 'Cedar revised clause'))
                       + mark(comment_view_mark('RangeEnd', identifier)) + mark(comment_view_mark('Reference', identifier)))
            body += comment_view_wrapper(case['wrapper'], p(content, mark=rev.mark(kind)), tag)
        body += p(t('Birch closing'))
        authored = corpus.file(name, 'authored-redline', body=body,
                               comments=comment_view_note(11) + comment_view_note(12))
        corpus.add(name, 'comments', 'control' if case['control'] else 'reproducer', 'JSv4/Docxodus#1197',
                   'One comment per resolved wrapper despite duplicate references in the source' if not case['control'] else
                   'The same wrapper replacement with one valid comment reference', 'compare', inputs, expected, authored)


def consolidated_fields(corpus):
    for case in consolidated_field_cases():
        name = 'redline-' + case['id']
        inputs = [dict(corpus.file(name, str(i), **document), role='base' if i == 0 else 'reviewer',
                       **({'author': f'Reviewer{i}'} if i else {}))
                  for i, document in enumerate(case['sources'])]
        expected = {view: corpus.file(name, view, **document)
                    for view, document in zip(('accepted', 'rejected'), case['expected'])}
        rev = Revisions()
        prefix = t('Alder ') + (rev.dele(t('birch '), 'Reviewer1') if case['kind'] == 'prefix-delete' else t('birch '))
        result = t('1') if case['kind'] == 'prefix-delete' else rev.dele(t('1'), 'Reviewer1') + rev.ins(t('7'), 'Reviewer1')
        content = result if case['control'] else field(' PAGE ', result)
        if case['kind'] == 'bookmark-added':
            content = rev.ins(bookmark(True, 5, 'CedarRange'), 'Reviewer1') + content + rev.ins(bookmark(False, 5), 'Reviewer1')
        authored = corpus.file(name, 'authored-redline', body=p(prefix + content + t(' tail') + rev.ins(t(' more'), 'Reviewer2')))
        corpus.add(name, 'fields', 'control' if case['control'] else 'reproducer', 'JSv4/Docxodus#1206',
                   case['description'] + ': ' + case['kind'], 'consolidate', inputs, expected, authored,
                   [untracked('Alder', 'tail')])


def comment_identities(corpus):
    for case in comment_identity_cases():
        name = 'redline-' + case['id']
        def file(role, document):
            return corpus.file(name, role, body=document['body'], comments=document['comments_xml'])
        inputs = [file(str(i), document) for i, document in enumerate(case['sources'])]
        expected = {view: file(view, document) for view, document in zip(('accepted', 'rejected'), case['expected'])}
        rev = Revisions()
        def annotated(content, identifier, mark=lambda value: value):
            return mark(comment_view_mark('RangeStart', identifier)) + content + mark(comment_view_mark('RangeEnd', identifier)) + mark(comment_view_mark('Reference', identifier))
        if case['operation'] == 'compare':
            opening = annotated(t('AlderFirst'), 2, rev.ins)
            previous = annotated(t('BirchSecond'), 0)
            if case['kind'] == 'replaced-id':
                previous = annotated(t('BirchSecond'), 0, rev.dele)
            body = p(opening + t(' ') + previous + t(' tail') + rev.ins(t(' revised')))
            notes = comment_view_note(0, 'Old cedar note') + comment_view_note(2, 'New willow note')
            roles = [dict(item, role=role) for item, role in zip(inputs, ('left', 'right'))]
        else:
            body, notes = '', ''
            for identifier, word in enumerate(('Alder', 'Birch')):
                author = f'Reviewer{identifier + 1}'
                body += p(annotated(t(word) + rev.ins(t(' revised'), author), identifier,
                                    lambda value: rev.ins(value, author)))
                notes += comment_view_note(identifier, 'Check clause' if case['kind'] == 'reviewer-identical' else 'Check ' + word.lower())
            roles = [dict(inputs[0], role='base')] + [dict(item, role='reviewer', author=f'Reviewer{i}')
                                                     for i, item in enumerate(inputs[1:], 1)]
        authored = corpus.file(name, 'authored-redline', body=body, comments=notes)
        corpus.add(name, 'comments', 'control' if case['control'] else 'reproducer', 'JSv4/Docxodus#1210',
                   case['description'] + ': ' + case['kind'], case['operation'], roles, expected, authored)


def identity(corpus):
    texts = ['Survey register for the north ridge.', 'The crew compares the notes and keeps the route open.', CLOSING]
    plain = ''.join(p(t(x)) for x in texts)
    left = corpus.file('redline-identity-bytes', 'left', body=plain)
    corpus.add('redline-identity-bytes', 'identity', 'identity', None, 'Byte-identical packages', 'compare',
               [dict(left, role='left'), dict(left, role='right')], {'accepted': left, 'rejected': left}, left,
               [{'type': 'revision-count', 'version': 1, 'scope': 'redline', 'max': 0}, untracked(*texts)])
    split = ''.join(p(''.join(t(word + ' ') for word in x.split(' ')[:-1]) + t(x.split(' ')[-1])).replace('<w:p>', f'<w:p w:rsidR="00A1B2C{i}" w:rsidRDefault="00A1B2C{i}">', 1)
                    for i, x in enumerate(texts))
    a = corpus.file('redline-identity-reserialized', 'left', body=plain)
    b = corpus.file('redline-identity-reserialized', 'right', body=split)
    corpus.add('redline-identity-reserialized', 'identity', 'identity', None,
               'Equal text, styles and structure serialized with different run splits and revision-save ids',
               'compare', [dict(a, role='left'), dict(b, role='right')], {'accepted': b, 'rejected': a}, a,
               [{'type': 'revision-count', 'version': 1, 'scope': 'redline', 'max': 0}, untracked(*texts)])


def inserted_notes(corpus):
    for case in note_insertion_cases():
        name = 'redline-' + case['id']
        def file(role, document):
            notes = ''.join(f'<w:footnote w:id="{i}">{xml}</w:footnote>' for i, xml in document['footnote_list'])
            return corpus.file(name, role, body=document['body'], footnotes=notes)
        inputs = [dict(file(str(i), document), role='base' if i == 0 else 'reviewer',
                       **({'author': f'Reviewer{i}'} if i else {})) for i, document in enumerate(case['sources'])]
        expected = {view: file(view, document) for view, document in zip(('accepted', 'rejected'), case['expected'])}
        rev = Revisions()
        # Author sequential ids in redline body order, independently of the candidate.
        first, second, added = (2, 3, 1) if case['before'] else (1, 2, 3)
        def ref(i):
            return f'<w:r><w:footnoteReference w:id="{i}"/></w:r>'
        body = p(t('Cedar lead')) + p(t('Dune citation') + rev.ins(t(' revised'), 'Reviewer2') + ref(first))
        body += p(t('Reed citation') + ref(second)) + p(t('Willow tail'))
        inserted = p(rev.ins(t('Birch inserted clause') + ref(added), 'Reviewer1'), mark=rev.mark('ins', 'Reviewer1'))
        body = inserted + body if case['before'] else body + inserted
        notes = []
        for identifier, text in ((first, 'Cobalt reference'), (second, 'Amber reference'), (added, 'Birch added reference')):
            content = '<w:r><w:footnoteRef/></w:r>' + t(' ' + text)
            content = p(rev.ins(content, 'Reviewer1'), mark=rev.mark('ins', 'Reviewer1')) if identifier == added else p(content)
            notes.append((identifier, f'<w:footnote w:id="{identifier}">{content}</w:footnote>'))
        authored = corpus.file(name, 'authored-redline', body=body, footnotes=''.join(xml for _, xml in sorted(notes)))
        corpus.add(name, 'consolidate', 'control' if case['control'] else 'reproducer', 'JSv4/Docxodus#1212',
                   case['description'], 'consolidate', inputs, expected, authored)


def reviewer_bookmarks(corpus):
    for case in bookmark_reviewer_cases():
        name = 'redline-' + case['id']
        inputs = [dict(corpus.file(name, str(i), **document), role='base' if i == 0 else 'reviewer',
                       **({'author': f'Reviewer{i}'} if i else {})) for i, document in enumerate(case['sources'])]
        expected = {view: corpus.file(name, view, **document)
                    for view, document in zip(('accepted', 'rejected'), case['expected'])}
        rev = Revisions()
        if 'container' in case:
            content = (rev.ins(bookmark(True, 7, 'CedarRange'), 'Reviewer1') if case['edited'] else bookmark(True, 7, 'CedarRange')) + t('Cedar ')
            content += rev.dele(t('grove'), 'Reviewer2') + rev.ins(t('meadow'), 'Reviewer2') if case['edited'] else t('grove')
            content += rev.ins(bookmark(False, 7), 'Reviewer1') if case['edited'] else bookmark(False, 7)
            body = bookmark_review_container(case['container'], p(content))
            body += p(t('Willow tail') + (rev.ins(t(' revised'), 'Reviewer2') if not case['edited'] else ''))
        else:
            def removed(marker):
                return rev.dele(rev.dele(marker, 'Reviewer2') if case['moved'] else marker, 'Reviewer1')
            body = removed(bookmark(True, 7, 'CedarRange')) + p(t('Cedar clause')) + removed(bookmark(False, 7))
            body += (rev.ins(bookmark(True, 9, 'CedarRange'), 'Reviewer2') if case['moved'] else '') + p(t('Dune clause'))
            body += (rev.ins(bookmark(False, 9), 'Reviewer2') if case['moved'] else '') + p(t('Willow tail'))
        authored = corpus.file(name, 'authored-redline', body=body)
        corpus.add(name, 'consolidate', 'control' if case['control'] else 'reproducer', 'JSv4/Docxodus#1212',
                   case['description'], 'consolidate', inputs, expected, authored)


def bookmark_conflicts(corpus):
    for case in bookmark_conflict_cases():
        name = 'redline-' + case['id']
        inputs = [dict(corpus.file(name, str(i), **document), role='base' if i == 0 else 'reviewer',
                       **({'author': f'Reviewer{i}'} if i else {})) for i, document in enumerate(case['sources'])]
        expected = {view: corpus.file(name, view, **document)
                    for view, document in zip(('accepted', 'rejected'), case['expected'])}
        rev = Revisions()
        body = (rev.ins(bookmark(True, 7, 'SharedRange'), 'Reviewer1') if case['control'] else '') + p(t('Cedar clause'))
        body += rev.ins(bookmark(False, 7), 'Reviewer1') if case['control'] else ''
        body += p(t('Dune clause')) + p(t('Reed tail') + rev.ins(t(' revised'), 'Reviewer2'))
        authored = corpus.file(name, 'authored-redline', body=body)
        corpus.add(name, 'consolidate', 'control' if case['control'] else 'reproducer', 'JSv4/Docxodus#1212',
                   case['description'], 'consolidate', inputs, expected, authored)
        # BaseWins removes both contested ranges. Consensus is credited to the first reviewer.
        corpus.cases[-1]['reviewerExpected'] = {
            'Reviewer1': corpus.file(name, 'reviewer1', **(case['sources'][1] if case['control'] else case['sources'][0])),
            'Reviewer2': corpus.file(name, 'reviewer2', body=p(t('Cedar clause')) + p(t('Dune clause')) + p(t('Reed tail revised'))),
        }


if __name__ == '__main__':
    print(f'Authored {len(generate()["cases"])} deterministic redline cases')


# ---------------------------------------------------------------------------------------------
# Docxodus #1312: a reply the revision adds to a comment the original numbers differently or not at all
# ---------------------------------------------------------------------------------------------

def reply_parents(corpus):
    root_text, reply_text = 'Check the delivery date.', 'Friday is confirmed.'
    def thread_entry(para_id, parent=None):
        return f'<w15:commentEx w15:paraId="{para_id}"' + (f' w15:paraIdParent="{parent}"' if parent else '') + ' w15:done="0"/>'
    def body(replied, rev=None):
        mark = rev.ins if rev else (lambda content: content)
        start = comment_marks('rangeStart', 1) + (mark(comment_marks('rangeStart', 2)) if replied else '')
        end = (comment_marks('rangeEnd', 1) + comment_marks('reference', 1)
               + (mark(comment_marks('rangeEnd', 2)) + mark(comment_marks('reference', 2)) if replied else ''))
        return p(t('Register opening paragraph.')) + p(start + t('The seller delivers the goods.') + end) + p(t(CLOSING))
    def document(root_id, reply_id=None, rev=None):
        notes = comment(1, root_text, para_id=root_id) + (comment(2, reply_text, para_id=reply_id) if reply_id else '')
        threads = None if root_id is None else thread_entry(root_id) + (thread_entry(reply_id, root_id) if reply_id else '')
        return {'body': body(reply_id is not None, rev), 'comments': notes, 'comments_extended': threads}
    for name, kind, original_id, revised_ids, redline_ids, description in [
            ('redline-comment-reply-id-less-root', 'reproducer', None, ('00000001', '00000002'), ('00000001', '00000002'),
             'the original root comment has no paragraph id and no commentsExtended part'),
            ('redline-comment-reply-renumbered-root', 'reproducer', '0000000A', ('0000000B', '0000000C'), ('0000000A', '0000000C'),
             'the revision numbers the root comment\'s paragraph id differently from the original'),
            ('redline-comment-reply-root-para-id-control', 'control', '00000001', ('00000001', '00000002'), ('00000001', '00000002'),
             'both documents give the root comment the same paragraph id')]:
        corpus.compare(name, 'comments', kind, 'JSv4/Docxodus#1312',
                       'The revision adds a threaded reply to an unchanged comment; ' + description,
                       document(original_id), document(*revised_ids), document(*redline_ids, rev=Revisions()),
                       [untracked('Register opening paragraph.', 'The seller delivers the goods.', CLOSING),
                        {'type': 'comment-threads', 'version': 1, 'scope': 'redline', 'threads': [[reply_text, root_text]]},
                        {'type': 'para-ids-valid', 'version': 1, 'scope': 'redline'}])



# ---------------------------------------------------------------------------------------------
# Package shapes: external targets System.Uri rejects (#1388) and parts the SDK refuses (#1384)
# ---------------------------------------------------------------------------------------------

INTRO = 'Intro: the notice terms below apply to every order.'
ADDED = 'Added paragraph: the revised draft keeps this new line.'


def link(rid, content):
    return f'<w:hyperlink r:id="{rid}" w:history="1">{content}</w:hyperlink>'


def link_paragraph(rid, rev=None):
    if rev is None:
        return p(t('Send notices to ') + link(rid, t('the notice desk')) + t('.'))
    return p(rev.ins(t('Send notices to ')) + link(rid, rev.ins(t('the notice desk'))) + rev.ins(t('.')), mark=rev.mark('ins'))


def hyperlink_targets(*targets):
    return {'type': 'hyperlink-targets', 'version': 1, 'scope': 'redline', 'targets': list(targets)}


def external_links(corpus):
    """A mailto target naming several recipients, which System.Uri cannot parse, on one or both sides."""
    for recipients, target in (('recipients', 'mailto:first@example.com;second@example.com'),
                               ('single', 'mailto:solo@example.com')):
        control = recipients == 'single'
        relation = [('rLink', 'hyperlink', target, 'External')]
        for inserted in (False, True):
            case_id = 'redline-hyperlink-mailto-' + recipients + ('-inserted' if inserted else '') + ('-control' if control else '')
            rev = Revisions()
            if inserted:
                left = dict(body=p(t(INTRO)) + p(t(CLOSING)))
                right = dict(body=p(t(INTRO)) + link_paragraph('rLink') + p(t(CLOSING)), relations_extra=relation)
                redline = dict(body=p(t(INTRO)) + link_paragraph('rLink', rev) + p(t(CLOSING)), relations_extra=relation)
                texts = (INTRO, CLOSING)
                change = 'a paragraph holding the link is inserted'
            else:
                shared = p(t(INTRO)) + link_paragraph('rLink')
                left = dict(body=shared + p(t(CLOSING)), relations_extra=relation)
                right = dict(body=shared + p(t(ADDED)) + p(t(CLOSING)), relations_extra=relation)
                redline = dict(body=shared + p(rev.ins(t(ADDED)), mark=rev.mark('ins')) + p(t(CLOSING)), relations_extra=relation)
                texts = (INTRO, 'Send notices to ', CLOSING)
                change = 'an unrelated paragraph is added beside the link'
            description = (('An external hyperlink to ' + ('one mailto recipient' if control else 'a mailto target naming two recipients, which System.Uri rejects'))
                           + '; ' + change + '. The redline keeps the target exactly as written.')
            corpus.compare(case_id, 'packages', 'control' if control else 'reproducer', 'JSv4/Docxodus#1388', description,
                           left, right, redline, [untracked(*texts), hyperlink_targets(target)])


def package_shapes(corpus):
    """Packages the Open XML SDK refuses at open; one unrelated paragraph is added."""
    descriptions = {
        'typed-parts-control': 'An embedded-font part typed by a ttf Default, a glossary document with its own Override and a hyperlink under its own relationship id',
        'untyped-font': 'The font table embeds a part that no Default or Override gives a content type',
        'generic-glossary': 'The glossary document is typed only by the generic application/xml Default',
        'shared-relationship-id': "An external hyperlink relationship reuses the settings relationship's id",
    }
    repaired = package_shape('typed-parts-control')
    for shape in PACKAGE_SHAPES:
        extras = package_shape(shape)
        def document(body, form=extras):
            return dict(body=body, relations_extra=form['relations'], content_types_extra=form['content_types'], extra_parts=form['parts'])
        shared = p(t(INTRO)) + link_paragraph(extras['link'])
        rev = Revisions()
        # The authored redline writes the repaired (control) package form; the expected documents are the inputs.
        redline = document(p(t(INTRO)) + link_paragraph(repaired['link']) + p(rev.ins(t(ADDED)), mark=rev.mark('ins')) + p(t(CLOSING)), repaired)
        control = shape == 'typed-parts-control'
        corpus.compare('redline-package-' + shape, 'packages', 'control' if control else 'reproducer', 'JSv4/Docxodus#1384',
                       descriptions[shape] + '; an unrelated paragraph is added.',
                       document(shared + p(t(CLOSING))), document(shared + p(t(ADDED)) + p(t(CLOSING))), redline,
                       [untracked(INTRO, 'Send notices to ', CLOSING), hyperlink_targets(PACKAGE_LINK_TARGET)],
                       assets=('All text is generated here; no images. word/fonts/ExampleSans-regular.ttf holds the '
                               'placeholder bytes declared in bench/common.py, which are not a font program'))



def field_default_spacing(corpus):
    """An unchanged field must not suppress document-default paragraph spacing."""
    original = ('Cedar station registers the blue parcel.', 'Place the copper token beside the door.')
    added = ('Store the empty basket under the workbench.', 'Leave the orange ticket on the tray.')
    def styles(after, line, normal=STYLE_NORMAL):
        return (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
                f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="24"/>'
                '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
                f'<w:spacing w:after="{after}" w:line="{line}" w:lineRule="auto"/>'
                f'</w:pPr></w:pPrDefault></w:docDefaults>{normal}</w:styles>')
    for shape in ('simple', 'complex', 'literal-control'):
        result = (f'<w:fldSimple w:instr=" PAGE ">{t("1")}</w:fldSimple>' if shape == 'simple'
                  else field(' PAGE ', t('1')) if shape == 'complex' else t('1'))
        body = p(t(original[0]) + result) + p(t(original[1]))
        rev = Revisions()
        current = '<w:spacing w:after="280" w:line="380" w:lineRule="auto"/>'
        previous = '<w:spacing w:after="80" w:line="260" w:lineRule="auto"/>'
        normal = STYLE_NORMAL.replace('</w:style>', '<w:pPr>' + current
                    + f'<w:pPrChange {rev.attrs(AUTHOR)}><w:pPr>{previous}</w:pPr></w:pPrChange></w:pPr></w:style>')
        assertions = [untracked(*original)]
        for scope, count, after, line in [('accepted', 4, '280', '380'), ('rejected', 2, '80', '260')]:
            assertions.append({'type': 'paragraph-spacing', 'version': 1, 'scope': scope,
                               'values': [dict(before='0', after=after, line=line, lineRule='auto')] * count})
        corpus.compare('redline-field-default-spacing-' + shape, 'styles',
                       'control' if shape == 'literal-control' else 'reproducer', 'JSv4/Docxodus#1533',
                       'Unchanged ' + shape + ' PAGE result beside two added paragraphs and changed document-default spacing',
                       dict(body=body, styles=styles(80, 260)),
                       dict(body=body + ''.join(p(t(text)) for text in added), styles=styles(280, 380)),
                       dict(body=body + ''.join(p(rev.ins(t(text)), mark=rev.mark('ins')) for text in added),
                            styles=styles(80, 260, normal)), assertions)


def default_spacing_history(corpus):
    """A tracked style revision archives the style's run properties beside its spacing (Docxodus #1576).

    Word 2024's Reject All restores a style from its pPrChange and rPrChange together; with no rPrChange
    it resets the style's run properties to its built-ins, so the original returns at 10 pt.
    """
    original = ('Quince ferries leave the east dock at seven.', 'Quince tickets wait at the kiosk by the gate.',
                'Quince bicycles ride free on the lower deck.')
    wide = '<w:spacing w:after="200" w:line="276" w:lineRule="auto"/>'
    tight = '<w:spacing w:after="0" w:line="240" w:lineRule="auto"/>'
    run = f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:cs="{FONT}"/><w:sz w:val="24"/>'
    def styles(defaults='', normal=''):
        paragraph = f'<w:pPrDefault><w:pPr>{defaults}</w:pPr></w:pPrDefault>' if defaults else ''
        return (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>{run}</w:rPr></w:rPrDefault>{paragraph}'
                f'</w:docDefaults>{STYLE_NORMAL.replace("</w:style>", normal + "</w:style>")}</w:styles>')
    for shape in ('document-defaults', 'normal-style-control'):
        rev = Revisions()
        history = (f'<w:pPr>{tight}<w:pPrChange {rev.attrs(AUTHOR)}><w:pPr>{wide}</w:pPr></w:pPrChange></w:pPr>'
                   f'<w:rPr>{run}<w:rPrChange {rev.attrs(AUTHOR)}><w:rPr>{run}</w:rPr></w:rPrChange></w:rPr>')
        if shape == 'document-defaults':
            left, right, redline = styles(wide), styles(tight), styles(wide, history)
        else:
            left, right, redline = styles(normal=f'<w:pPr>{wide}</w:pPr>'), styles(normal=f'<w:pPr>{tight}</w:pPr>'), styles(normal=history)
        edited = (t('Quince tickets wait at the ') + rev.dele(t('kiosk')) + rev.ins(t('booth')) + t(' by the gate.'))
        assertions = [untracked(original[0], original[2]), {'type': 'style-run-history', 'version': 1, 'scope': 'redline'}]
        for scope, after, line in [('accepted', '0', '240'), ('rejected', '200', '276')]:
            assertions.append({'type': 'paragraph-spacing', 'version': 1, 'scope': scope,
                               'values': [dict(before='0', after=after, line=line, lineRule='auto')] * 3})
        corpus.compare('redline-default-spacing-' + shape, 'styles',
                       'control' if shape.endswith('control') else 'reproducer', 'JSv4/Docxodus#1576',
                       'Default paragraph spacing 200/276 becomes 0/240, declared in the '
                       + ('document defaults' if shape == 'document-defaults' else 'Normal style') + ', beside a one-word edit',
                       dict(body=''.join(p(t(text)) for text in original), styles=left),
                       dict(body=p(t(original[0])) + p(t(original[1].replace('kiosk', 'booth'))) + p(t(original[2])), styles=right),
                       dict(body=p(t(original[0])) + p(edited) + p(t(original[2])), styles=redline), assertions)


def missing_default_spacing(corpus):
    """A revised document without w:pPrDefault has Word's 8pt after and 1.16 lines (Docxodus #1652).

    Word 2024 lays out a styles part that lacks the element with w:after="160" w:line="278", so a
    redline from 200/276 must accept to those values. The control's revised document states them.
    """
    original = ('Teasel ferries leave the east dock at seven.', 'Teasel tickets wait at the kiosk by the gate.',
                'Teasel bicycles ride free on the lower deck.')
    wide = '<w:spacing w:after="200" w:line="276" w:lineRule="auto"/>'
    word = '<w:spacing w:after="160" w:line="278" w:lineRule="auto"/>'
    run = f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:cs="{FONT}"/><w:sz w:val="24"/>'
    def styles(defaults='', normal=''):
        paragraph = f'<w:pPrDefault><w:pPr>{defaults}</w:pPr></w:pPrDefault>' if defaults else ''
        return (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>{run}</w:rPr></w:rPrDefault>{paragraph}'
                f'</w:docDefaults>{STYLE_NORMAL.replace("</w:style>", normal + "</w:style>")}</w:styles>')
    for shape in ('missing-default', 'stated-default-control'):
        rev = Revisions()
        history = (f'<w:pPr>{word}<w:pPrChange {rev.attrs(AUTHOR)}><w:pPr>{wide}</w:pPr></w:pPrChange></w:pPr>'
                   f'<w:rPr>{run}<w:rPrChange {rev.attrs(AUTHOR)}><w:rPr>{run}</w:rPr></w:rPrChange></w:rPr>')
        edited = (t('Teasel tickets wait at the ') + rev.dele(t('kiosk')) + rev.ins(t('booth')) + t(' by the gate.'))
        assertions = [untracked(original[0], original[2]), {'type': 'style-run-history', 'version': 1, 'scope': 'redline'}]
        for scope, after, line in [('accepted', '160', '278'), ('rejected', '200', '276')]:
            assertions.append({'type': 'paragraph-spacing', 'version': 1, 'scope': scope,
                               'values': [dict(before='0', after=after, line=line, lineRule='auto')] * 3})
        corpus.compare('redline-default-spacing-' + shape, 'styles',
                       'control' if shape.endswith('control') else 'reproducer', 'JSv4/Docxodus#1652',
                       'Default paragraph spacing 200/276 becomes Word\'s 160/278, which the revised document '
                       + ('states' if shape.endswith('control') else 'leaves out with its w:pPrDefault') + ', beside a one-word edit',
                       dict(body=''.join(p(t(text)) for text in original), styles=styles(wide)),
                       dict(body=p(t(original[0])) + p(t(original[1].replace('kiosk', 'booth'))) + p(t(original[2])),
                            styles=styles(word if shape.endswith('control') else '')),
                       dict(body=p(t(original[0])) + p(edited) + p(t(original[2])), styles=styles(wide, history)), assertions)


def positional_rewrites(before, after):
    return {'type': 'positional-rewrites', 'version': 1, 'scope': 'redline',
            'before': list(before), 'after': list(after)}


def complete_rewrites(corpus):
    """Short rewrites pair whole sentences; long rewrites retain coherent side blocks."""
    old = ('A cedar ladder reaches the copper balcony.', 'The green satchel hangs beside a marble pillar.',
           'Two violet ribbons surround the lantern.', 'A curved handle supports the wicker hamper.')
    new = ('The ivory banner spans a quiet orchard.', 'A bronze chariot passes the distant fountain.',
           'The golden latch secures a square cupboard.', 'Three crimson buttons decorate the velvet jacket.')
    for shape in ('articles', 'numbered', 'linked', 'distinct-control'):
        def paragraphs(texts, rev=None, kind=None, start=0):
            result = ''
            for i, text in enumerate(texts, start):
                if shape == 'distinct-control':
                    text = ' '.join(word for word in text.split() if word.lower() not in {'a', 'the'})
                if shape == 'numbered':
                    text = f'{i + 1}. ' + text
                content = ''
                for j, word in enumerate(text.split()):
                    run = t((' ' if j else '') + word)
                    if rev:
                        run = (rev.dele if kind == 'del' else rev.ins)(run)
                    if shape == 'linked' and word.lower() in {'a', 'the'}:
                        run = '<w:hyperlink w:anchor="CedarReview">' + run + '</w:hyperlink>'
                    content += run
                result += p(content, mark=rev.mark(kind) if rev else '')
            return result
        for long in (False, True):
            before = [' '.join([text] * 4) if long else text for text in old]
            after = [' '.join([text] * 4) if long else text for text in new]
            left, right = paragraphs(before), paragraphs(after)
            rev = Revisions()
            if long:
                authored = paragraphs(before, rev, 'del') + paragraphs(after, rev, 'ins')
                assertions = [{'type': 'revision-blocks', 'version': 1, 'scope': 'redline'}]
            else:
                authored = ''.join(paragraphs([a], rev, 'del', i) + paragraphs([b], rev, 'ins', i)
                                   for i, (a, b) in enumerate(zip(before, after)))
                def texts(body):
                    root = ET.fromstring(f'<root xmlns:w="{W}">{body}</root>')
                    return [''.join(e.text or '' for e in paragraph.iter('{' + W + '}t')) for paragraph in root]
                assertions = [positional_rewrites(texts(left), texts(right))]
            corpus.compare('redline-complete-rewrite-' + ('long-' if long else '') + shape, 'revisions',
                           'control' if long or shape == 'distinct-control' else 'reproducer', 'JSv4/Docxodus#1535',
                           ('Long rewrites retain coherent side blocks: ' if long else
                            'Short whole-sentence replacements stay beside their positional partner under #1556: ') + shape,
                           dict(body=left), dict(body=right), dict(body=authored), assertions)

    before = ['Myrtle grove closes at dusk.', 'Copper bells signal supper.']
    after = ['Indigo workshop opens before sunrise.', 'Silver ribbons adorn baskets.']
    def body(texts):
        return ''.join(p(t(text)) for text in texts)
    for shape in ('pair', 'interior-control', 'unequal-control', 'consensus'):
        revised = after + (['Violet lanterns illuminate paths.'] if shape == 'unequal-control' else [])
        prefix = p(t('Unchanged opening.')) if shape == 'interior-control' else ''
        suffix = p(t('Unchanged closing.')) if shape == 'interior-control' else ''
        left, right = prefix + body(before) + suffix, prefix + body(revised) + suffix
        rev = Revisions()
        def marked(texts, kind):
            wrap = rev.dele if kind == 'del' else rev.ins
            author = 'First' if shape == 'consensus' else AUTHOR
            return ''.join(p(wrap(t(text), author), mark=rev.mark(kind, author)) for text in texts)
        paired = shape in {'pair', 'consensus'}
        markup = (''.join(marked([a], 'del') + marked([b], 'ins') for a, b in zip(before, revised))
                  if paired else marked(before, 'del') + marked(revised, 'ins'))
        assertions = [positional_rewrites(before, revised)] if paired else [
            {'type': 'revision-blocks', 'version': 1, 'scope': 'redline'}]
        case_id = 'redline-short-rewrite-' + shape
        description = 'Whole-document positional rewrites with ' + shape.replace('-', ' ')
        if shape != 'consensus':
            corpus.compare(case_id, 'revisions', 'reproducer' if paired else 'control', 'JSv4/Docxodus#1556',
                           description, dict(body=left), dict(body=right), dict(body=prefix + markup + suffix), assertions)
        else:
            base = corpus.file(case_id, 'base', body=left)
            reviewer = corpus.file(case_id, 'reviewer', body=right)
            authored = corpus.file(case_id, 'authored-redline', body=markup)
            corpus.add(case_id, 'consolidate', 'reproducer', 'JSv4/Docxodus#1556', description, 'consolidate',
                       [dict(base, role='base'), dict(reviewer, role='reviewer', author='First'),
                        dict(reviewer, role='reviewer', author='Second')],
                       {'accepted': reviewer, 'rejected': base}, authored, assertions)
            # The default consensus policy credits the shared edit to the first reviewer.
            corpus.cases[-1]['reviewerExpected'] = {'First': reviewer, 'Second': base}


def revised_stories_deleted_boundary(corpus):
    """Revised running stories belong to inserted content before an obsolete section break."""
    old = [
        'Juniper workshop stores brass handles in the north cabinet.',
        'The porter checks each parcel against the morning inventory.',
        'Copper hinges remain packed beneath the timber shelves.',
        'Evening deliveries arrive through the covered eastern gate.',
        'Spare canvas sheets protect the benches during winter.',
        'A painted notice marks the locked machinery enclosure.',
    ]
    new = [
        'Coastal survey bulletin records distant tides at sunrise.',
        'Researchers compare rainfall totals across three islands.',
        'Weather instruments require monthly checks by trained staff.',
        'Seasonal forecasts accompany the published harbor reports.',
    ]
    empty_section = SECTION.format(refs='')
    for shape in ('rewrite', 'first-page', 'latent-first-page', 'default-after-first', 'retained-control'):
        control, first = shape == 'retained-control', shape in {'first-page', 'latent-first-page'}
        latent = shape == 'latent-first-page'
        old_first = shape == 'default-after-first'
        before_section = empty_section.replace('</w:sectPr>', ('<w:titlePg/>' if old_first else '') + '</w:sectPr>')
        kind = 'first' if first else 'default'
        rev = Revisions()
        refs = ''.join(f'<w:{story}Reference w:type="{kind}" r:id="r{story}"/>' for story in ('header', 'footer'))
        revised_section = SECTION.format(refs=refs).replace('</w:sectPr>', ('<w:titlePg/>' if first else '') + '</w:sectPr>')
        def review_section():
            return revised_section if old_first == first else revised_section.replace('</w:sectPr>',
                f'<w:sectPrChange {rev.attrs(AUTHOR)}>{before_section}</w:sectPrChange></w:sectPr>')
        extras = dict(relations_extra=[('rheader', 'header', 'header1.xml'), ('rfooter', 'footer', 'footer1.xml')],
            content_types_extra=''.join(f'<Override PartName="/word/{story}1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.{story}+xml"/>' for story in ('header', 'footer')))
        labels = (('header', 'hdr', 'JUNIPER SURVEY'), ('footer', 'ftr', 'Coastal receipt'))
        def stories(tracked, blank=False):
            return {f'word/{story}1.xml': f'<w:{tag} {NAMESPACES}>' + p('' if blank else rev.ins(t(label)) if tracked else t(label)) + f'</w:{tag}>'
                    for story, tag, label in labels}
        left_section = SECTION.format(refs=refs).replace('</w:sectPr>', ('<w:titlePg/>' if old_first else '') + '</w:sectPr>')
        left_body = ''.join(p(t(text), props=left_section if i == 2 else '') for i, text in enumerate(old))
        right_texts = ([old[0]] if control else []) + new
        authored = (p(t(old[0])) if control else '') + ''.join(p(rev.ins(t(text)), mark=rev.mark('ins')) for text in new)
        for i, text in enumerate(old):
            if control and i == 0:
                continue
            # Paragraph-mark properties precede the section carrier in CT_PPr.
            authored += p(rev.dele(t(text)), props='<w:rPr>' + rev.mark('del') + '</w:rPr>' + (review_section() if i == 2 else ''))
        assertions = [{'type': 'section-stories', 'version': 1, 'scope': 'redline', 'story': story,
                       'kind': kind, 'values': [label, label]} for story, _, label in labels]
        assertions += [{'type': 'section-flags', 'version': 1, 'scope': scope, 'titlePg': flags}
                       for scope, flags in [('redline', [first, first]), ('accepted', [first]), ('rejected', [old_first, old_first])]]
        assertions += [{'type': 'section-boundaries', 'version': 1, 'scope': scope, 'afterParagraphs': indices}
                       for scope, indices in [('accepted', []), ('rejected', [2])]]
        corpus.compare('redline-revised-stories-' + shape, 'revisions', 'control' if control else 'reproducer',
            'JSv4/Docxodus#1555', 'A merged section with ' + ('one retained opening paragraph' if control else 'fully rewritten body text')
            + ' shows its inserted running stories before the deleted boundary and restores original first-page flags on rejection',
            dict(body=left_body, section=left_section, extra_parts=stories(False, blank=not latent), **extras),
            dict(body=''.join(p(t(text)) for text in right_texts), section=revised_section, extra_parts=stories(False), **extras),
            dict(body=authored, section=review_section(), extra_parts=stories(not latent), **extras), assertions)


def retained_section_boundaries(corpus):
    """The same body paragraphs gain or lose an inline section boundary."""
    first = 'Cedar archive keeps the copper inventory ledger.'
    last = 'The custodian closes the shutters before dusk.'
    def section(rid):
        return SECTION.format(refs=f'<w:footerReference w:type="default" r:id="{rid}"/>')
    extras = dict(section=section('rStory'),
                  relations_extra=[('rStory', 'footer', 'footer1.xml'), ('rBlank', 'footer', 'footer2.xml')],
                  content_types_extra=''.join(f'<Override PartName="/word/footer{n}.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>' for n in (1, 2)),
                  extra_parts={'word/footer1.xml': f'<w:ftr {NAMESPACES}>' + p(t('CEDAR REFERENCE')) + '</w:ftr>',
                               'word/footer2.xml': f'<w:ftr {NAMESPACES}>' + p() + '</w:ftr>'})
    for shape in ('add', 'remove', 'stable-control'):
        rev = Revisions()
        control = shape == 'stable-control'
        old_props = section('rBlank') if shape != 'add' else ''
        new_props = section('rBlank') if shape != 'remove' else ''
        right_text = first.replace('keeps', 'stores') if control else first
        if control:
            authored = p(t('Cedar archive ') + rev.dele(t('keeps')) + rev.ins(t('stores'))
                         + t(' the copper inventory ledger.'), props=new_props)
        else:
            # rPr precedes sectPr in CT_PPr; each paragraph mark owns its complete old/new boundary.
            authored = (p(rev.dele(t(first)), props='<w:rPr>' + rev.mark('del') + '</w:rPr>' + old_props)
                        + p(rev.ins(t(right_text)), props='<w:rPr>' + rev.mark('ins') + '</w:rPr>' + new_props))
        assertions = [untracked(last), untracked('CEDAR REFERENCE', story='headers')]
        for scope, props in (('accepted', new_props), ('rejected', old_props)):
            assertions.append({'type': 'section-boundaries', 'version': 1, 'scope': scope,
                               'afterParagraphs': [0] if props else []})
        if control:
            assertions.append(untracked('Cedar archive '))
        corpus.compare('redline-retained-section-' + shape, 'revisions',
                       'control' if control else 'reproducer', 'JSv4/Docxodus#1545',
                       'A retained paragraph ' + ('keeps its boundary during a word edit' if control else shape + 's a section boundary')
                       + '; accept and reject restore section counts and footer ownership',
                       dict(body=p(t(first), props=old_props) + p(t(last)), **extras),
                       dict(body=p(t(right_text), props=new_props) + p(t(last)), **extras),
                       dict(body=authored + p(t(last)), **extras), assertions)


def inserted_section_stories(corpus):
    """A wholly inserted opening section owns its empty running story."""
    retained = p(t('Cedar archive retains the inventory ledger.')) + p(t('The custodian stores the register beside the window.'))
    for story, control in (('footer', False), ('header', False), ('footer', True)):
        name = 'redline-inserted-section-' + story + ('-stable-control' if control else '')
        def section(rid):
            return SECTION.format(refs=f'<w:{story}Reference w:type="default" r:id="{rid}"/>')
        kind = 'hdr' if story == 'header' else 'ftr'
        extras = dict(section=section('rStory'),
                      relations_extra=[('rStory', story, story + '1.xml'), ('rBlank', story, story + '2.xml')],
                      content_types_extra=''.join(f'<Override PartName="/word/{story}{n}.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.{story}+xml"/>' for n in (1, 2)),
                      extra_parts={f'word/{story}1.xml': f'<w:{kind} {NAMESPACES}>' + p(t('CEDAR REFERENCE')) + f'</w:{kind}>',
                                   f'word/{story}2.xml': f'<w:{kind} {NAMESPACES}>' + p() + f'</w:{kind}>'})
        rev = Revisions()
        def opening(tracked=False, extra=False):
            def paragraph(text, boundary=False, inserted=False):
                props = (f'<w:rPr>{rev.mark("ins")}</w:rPr>' if inserted else '') + (section('rBlank') if boundary else '')
                return p(rev.ins(t(text)) if inserted else t(text), props=props)
            return (paragraph('Arrange the visitor cards near the entrance.', inserted=tracked)
                    + (paragraph('Place the spare labels in the drawer.', inserted=tracked or control) if extra else '')
                    + paragraph('Close the preparation checklist.', boundary=True, inserted=tracked))
        left = (opening() if control else '') + retained
        # The expected revised input is untracked, including the control's added paragraph.
        right = opening() + retained if not control else (p(t('Arrange the visitor cards near the entrance.'))
                + p(t('Place the spare labels in the drawer.'))
                + p(t('Close the preparation checklist.'), props=section('rBlank')) + retained)
        authored = opening(tracked=not control, extra=control) + retained
        corpus.compare(name, 'revisions', 'control' if control else 'reproducer', 'JSv4/Docxodus#1534',
                       ('Stable section topology with a body insertion' if control else 'An inserted opening section with an empty ' + story)
                       + '; the retained section keeps its unchanged running story',
                       dict(body=left, **extras), dict(body=right, **extras), dict(body=authored, **extras),
                       [untracked('CEDAR REFERENCE', story='headers'),
                        {'type': 'section-stories', 'version': 1, 'scope': 'redline', 'story': story,
                         'kind': 'default', 'values': ['', 'CEDAR REFERENCE']}])


def alternate_textbox_edits(corpus):
    """Visible query and synchronized edits of original DrawingML/VML textbox alternatives."""
    ns = ('xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
          'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
          'xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape" '
          'xmlns:v="urn:schemas-microsoft-com:vml"')
    def textbox(content):
        return '<w:txbxContent>' + p(content) + '</w:txbxContent>'
    def drawing(content):
        return ('<w:drawing><wp:inline><wp:extent cx="2540000" cy="635000"/>'
                '<wp:docPr id="1" name="Cedar approval"/><a:graphic>'
                '<a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape">'
                '<wps:wsp><wps:cNvSpPr txBox="1"/><wps:spPr/><wps:txbx>' + textbox(content) +
                '</wps:txbx><wps:bodyPr/></wps:wsp></a:graphicData></a:graphic></wp:inline></w:drawing>')
    def vml(content):
        return ('<w:pict><v:shape id="CedarApproval" style="width:200pt;height:50pt">'
                '<v:textbox>' + textbox(content) + '</v:textbox></v:shape></w:pict>')
    for match in (False, True):
        for control in (False, True):
            name = 'redline-alternate-textbox-' + ('match' if match else 'span') + ('-vml-control' if control else '')
            def document(recorded=False, changed=False):
                rev = Revisions()
                def content():
                    return (t('Cedar approval: ') + rev.dele(t('Alice')) + rev.ins(t('Bob')) + t(' approved.')
                            if recorded else t('Cedar approval: ' + ('Bob' if changed else 'Alice') + ' approved.'))
                shape = vml(content()) if control else ('<mc:AlternateContent><mc:Choice Requires="wps">' +
                    drawing(content()) + '</mc:Choice><mc:Fallback>' + vml(content()) + '</mc:Fallback></mc:AlternateContent>')
                return p(t('Cedar register.')) + p('<w:r ' + ns + '>' + shape + '</w:r>') + p(t('Cedar complete.'))
            before, after = document(), document(changed=True)
            source = corpus.file(name, 'source', body=before)
            accepted = corpus.file(name, 'accepted', body=after)
            authored = corpus.file(name, 'authored-redline', body=document(recorded=True))
            assertions = []
            for scope, body in (('accepted', after), ('rejected', before)):
                root = ET.fromstring('<root ' + NAMESPACES + '>' + body + '</root>')
                for carrier in ('drawing', 'pict'):
                    assertions.append(dict(type='inline-trees', version=1, scope=scope, name=carrier,
                        trees=[ET.tostring(e, encoding='unicode') for e in root.iter('{' + W + '}' + carrier)], images={}))
            corpus.add(name, 'revisions', 'control' if control else 'reproducer', 'JSv4/Docxodus#1560',
                ('Unique visible search and ReplaceMatch' if match else 'Exact span replacement') +
                (' in one VML textbox' if control else ' in DrawingML/VML textbox alternatives'),
                'replace-span', [dict(source, role='source')], {'accepted': accepted, 'rejected': source}, authored, assertions)
            corpus.cases[-1]['spanEdit'] = (dict(version=2, tracked=True, pattern='Alice', replacement='Bob') if match else
                dict(version=1, tracked=True, paragraphIndex=2, start=16, length=5, replacement='Bob'))

def header_textbox_redlines(corpus, boundary_controls=False):
    """Original two-label masthead: interior edit, retained control, and whole-group boundaries."""
    ns = ('xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
          'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
          'xmlns:wpg="http://schemas.microsoft.com/office/word/2010/wordprocessingGroup" '
          'xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"')
    def shape(index, content):
        return (f'<wps:wsp><wps:cNvSpPr txBox="1"/><wps:spPr><a:xfrm><a:off x="{index * 1900000}" y="0"/>'
                '<a:ext cx="1800000" cy="450000"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
                '</wps:spPr><wps:txbx><w:txbxContent>' + p(content) + '</w:txbxContent></wps:txbx><wps:bodyPr/></wps:wsp>')
    def drawing(first):
        return ('<w:r ' + ns + '><w:drawing><wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" '
                'relativeHeight="1" behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1">'
                '<wp:simplePos x="0" y="0"/><wp:positionH relativeFrom="column"><wp:posOffset>0</wp:posOffset></wp:positionH>'
                '<wp:positionV relativeFrom="paragraph"><wp:posOffset>0</wp:posOffset></wp:positionV>'
                '<wp:extent cx="3700000" cy="450000"/><wp:wrapNone/><wp:docPr id="1" name="Cedar register masthead"/>'
                '<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingGroup">'
                '<wpg:wgp><wpg:cNvGrpSpPr/><wpg:grpSpPr><a:xfrm><a:off x="0" y="0"/>'
                '<a:ext cx="3700000" cy="450000"/><a:chOff x="0" y="0"/><a:chExt cx="3700000" cy="450000"/>'
                '</a:xfrm></wpg:grpSpPr>' + shape(0, first) + shape(1, t('Archive desk')) +
                '</wpg:wgp></a:graphicData></a:graphic></wp:anchor></w:drawing></w:r>')
    for kind in (('label', 'body-control', 'add', 'remove') if boundary_controls else ('label', 'body-control')):
        rev = Revisions()
        before = dict(body=p(t('Morning register remains available.')), header=p(drawing(t('Cedar bulletin'))))
        after = dict(before)
        authored = dict(before)
        assertions = []
        if kind == 'label':
            after['header'] = p(drawing(t('Oak bulletin')))
            authored['header'] = p(drawing(rev.dele(t('Cedar')) + rev.ins(t('Oak')) + t(' bulletin')))
            assertions = [untracked('Archive desk', story='headers')]
        elif kind == 'body-control':
            after['body'] = p(t('Evening register remains available.'))
            authored['body'] = p(rev.dele(t('Morning')) + rev.ins(t('Evening')) + t(' register remains available.'))
            assertions = [untracked('Cedar bulletin', 'Archive desk', story='headers')]
        elif kind == 'add':
            before['header'] = p()
            authored['header'] = p(rev.ins(drawing(t('Cedar bulletin'))))
        else:
            after['header'] = p()
            authored['header'] = p(rev.dele(drawing(t('Cedar bulletin'))))
        for scope, document in (('accepted', after), ('rejected', before)):
            root = ET.fromstring('<root ' + NAMESPACES + '>' + document['header'] + '</root>')
            assertions.append(dict(type='inline-trees', version=2, scope=scope, story='headers', name='drawing',
                trees=[ET.tostring(e, encoding='unicode') for e in root.iter('{' + W + '}' + 'drawing')], images={}))
        corpus.compare('redline-header-textbox-' + kind, 'revisions',
            'reproducer' if kind == 'label' else 'control', 'JSv4/Docxodus#1557',
            {'label': 'One label changes inside an anchored header group; its sibling stays untracked',
             'body-control': 'A body edit retains an unchanged anchored header group',
             'add': 'A whole header group insertion preserves both native endpoints; markup preview fallback control',
             'remove': 'A whole header group deletion preserves both native endpoints; markup preview fallback control'}[kind],
            before, after, authored, assertions)


ORCHARD = [['Plum lot', 'Pear lot', 'Fig lot'], ['Apple lot', 'Cherry lot', 'Damson lot']]


def _orchard_case(corpus, name, kind, issue, description, marks, resolution, operation='revision-resolve',
                  wrapped=False, rows_below=1, before_count=1, struck=None):
    """One Orchard table whose first row carries cell marks, resolved in one direction.

    `marks` holds one entry per first-row cell: None, a mark name, or (mark, author). The expected
    document applies what desktop Word 2024 does when a cell leaves its row (an accepted w:cellDel,
    a rejected w:cellIns): the cell before it takes its grid column and width, or the cell after it
    at the start of a row; a content control that held only that cell goes with it; a row left
    without a cell is removed, and a table left without a row. `struck` tracks a marked cell's own
    content as deleted too: 'run' its run, 'mark' its run and its paragraph mark. A deleted cell
    whose paragraph mark is deleted takes its column with it, and Word leaves the row short.
    """
    marks = [(m, 'Orchard Reviewer') if isinstance(m, str) else m for m in marks]
    def document(opening, first_row):
        rows = ([first_row] if first_row else []) + [[{'text': text, 'span': 1, 'control': None, 'mark': None} for text in ORCHARD[1]]] * rows_below
        body = ('<w:tbl><w:tblPr><w:tblW w:w="7200" w:type="dxa"/><w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid>'
                + '<w:gridCol w:w="2400"/>' * 3 + '</w:tblGrid>')
        rev = Revisions(6)
        for cells in rows:
            body += '<w:tr>'
            for c in cells:
                properties = f'<w:tcW w:w="{2400 * c["span"]}" w:type="dxa"/>'
                if c['span'] > 1:
                    properties += f'<w:gridSpan w:val="{c["span"]}"/>'
                content = p(t(c['text']))
                if c['mark']:
                    properties += rev.mark(*c['mark'])
                    if struck:
                        content = p(rev.dele(t(c['text']), c['mark'][1]), mark=rev.mark('del', c['mark'][1]) if struck == 'mark' else '')
                tc = '<w:tc><w:tcPr>' + properties + '</w:tcPr>' + content + '</w:tc>'
                body += sdt(tc, 'Lot', c['control']) if c['control'] else tc
            body += '</w:tr>'
        return p(t(opening)) + (body + '</w:tbl>' if rows else '') + p(t('Orchard register complete.'))
    def state(first_row):
        row = lambda cells: {'before': 0, 'after': 0, 'height': None, 'cells': cells}
        cell = lambda span, control: {'span': span, 'width': 2400 * span, 'type': 'dxa', 'fill': None,
                                      'control': None if control is None else str(control)}
        return {'grid': [2400] * 3, 'rows': ([row([cell(c['span'], c['control']) for c in first_row])] if first_row else [])
                                            + [row([cell(1, None)] * 3)] * rows_below}
    cells = [{'text': text, 'span': 1, 'control': 5100 + i if wrapped else None, 'mark': marks[i]} for i, text in enumerate(ORCHARD[0])]
    leaves = [m is not None and (m[0] == 'cellDel') == (resolution == 'accept-all') for m in marks]
    resolved = [dict(c, mark=None) for c in cells]
    staying = [i for i in range(len(cells)) if not leaves[i]]
    for i in (i for i in range(len(cells)) if leaves[i] and staying and struck != 'mark'):
        resolved[max((s for s in staying if s < i), default=staying[0])]['span'] += 1
    resolved = [resolved[i] for i in staying]
    case_id = 'redline-cell-' + name
    opening = 'Orchard register, ' + name.replace('-', ' ') + '.'
    source = corpus.file(case_id, 'source', body=document(opening, cells))
    expected = corpus.file(case_id, 'expected', body=document(opening, resolved))
    authored = corpus.file(case_id, 'authored-output', body=document(opening, resolved))
    has_table = bool(resolved) or rows_below > 0
    corpus.add(case_id, 'tables', kind, issue, description, operation, [dict(source, role='source')], {'output': expected}, authored,
               ([{'type': 'table-state', 'version': 2, 'scope': 'output', 'state': state(resolved)}] if has_table else [])
               + [{'type': 'revision-count', 'version': 1, 'scope': 'output', 'max': 0}])
    if operation == 'revision-resolve':
        corpus.cases[-1]['revisionResolve'] = {'version': 1, 'resolution': resolution}
        corpus.cases[-1]['resolutionReview'] = {'version': 1, 'beforeCount': before_count, 'supported': True, 'resolutionSuccess': True}
        corpus.cases[-1]['revisionRegistry'] = {'version': 1, 'count': 0}


def cell_revision_shapes(corpus):
    """Cell marks the public session resolves in bulk (Docxodus #1404)."""
    # Each reproducer names the control beside it: a mark on a bare cell that Docxodus resolved, with
    # Word's geometry, before the fix. Accepting any cell deletion left the absorbing cell's old
    # width, so the accept controls mark an insertion, which keeps every cell.
    shapes = [('delete-first-accept', False, 'cellDel', 0, 'accept-all', ('cellIns', 0)),
              ('delete-first-reject', False, 'cellDel', 0, 'reject-all', ('cellDel', 1)),
              ('delete-middle-accept', False, 'cellDel', 1, 'accept-all', ('cellIns', 1)),
              ('delete-wrapped-accept', True, 'cellDel', 1, 'accept-all', ('cellIns', 1)),
              ('delete-wrapped-reject', True, 'cellDel', 1, 'reject-all', ('cellDel', 1)),
              ('insert-wrapped-accept', True, 'cellIns', 1, 'accept-all', ('cellIns', 1))]
    for name, wrapped, mark, index, resolution, (control_mark, control_index) in shapes:
        for kind, suffix in [('reproducer', ''), ('control', '-control')]:
            if kind == 'control':
                wrapped, mark, index = False, control_mark, control_index
            action = {'cellDel': 'deletion', 'cellIns': 'insertion'}[mark]
            where = ['first', 'middle'][index] + ' cell' + (' inside its own content control' if wrapped else '')
            _orchard_case(corpus, name + suffix, kind, 'JSv4/Docxodus#1404',
                          f'{resolution} of a tracked cell {action} on the {where} of a row',
                          [mark if i == index else None for i in range(3)], resolution, wrapped=wrapped)


def cell_revision_geometry(corpus):
    """Cells that leave a row, in the session and in RevisionProcessor (Docxodus #1688).

    Each reproducer is followed by a control that both resolvers already resolved with Word's
    geometry before the fix.
    """
    D, I, other = 'cellDel', 'cellIns', 'Grove Reviewer'
    session = 'the session'
    shapes = [
        # name, description, marks, resolution, options; then the control's marks, resolution, options
        ('insert-middle-reject', 'rejects an inserted middle cell: the cell before it takes the column', [None, I, None], 'reject-all', {},
         [None, D, None], 'reject-all', {}),
        ('insert-first-reject', 'rejects an inserted first cell: the cell after it takes the column', [I, None, None], 'reject-all', {},
         [I, None, None], 'accept-all', {}),
        ('insert-wrapped-reject', 'rejects an inserted cell inside its own content control', [None, I, None], 'reject-all', {'wrapped': True},
         [None, I, None], 'accept-all', {'wrapped': True}),
        ('delete-row-accept', 'accepts the deletion of every cell of a row: the row is removed', [D, D, D], 'accept-all', {},
         [D, D, None], 'accept-all', {}),
        ('insert-row-reject', 'rejects the insertion of every cell of a row: the row is removed', [I, I, I], 'reject-all', {},
         [I, I, None], 'accept-all', {}),
        ('delete-row-shared-accept', 'accepts two reviewers\' deletions that together cover a row: the row is removed',
         [D, (D, other), (D, other)], 'accept-all', {'before_count': 2}, [D, (D, other), None], 'accept-all', {'before_count': 2}),
        ('delete-only-row-accept', 'accepts the deletion of every cell of a table\'s only row: the table is removed',
         [D, D, D], 'accept-all', {'rows_below': 0}, [None, I, None], 'accept-all', {'rows_below': 0}),
        ('processor-accept-first', 'accepts a deleted first cell: the cell after it takes the column', [D, None, None], 'accept-all', {'operation': 'accept'},
         [None, D, None], 'accept-all', {'operation': 'accept'}),
        ('processor-accept-wrapped', 'accepts a deleted cell inside its own content control', [None, D, None], 'accept-all', {'operation': 'accept', 'wrapped': True},
         [None, D, None], 'accept-all', {'operation': 'accept'}),
        ('processor-reject-insert', 'rejects an inserted middle cell: the cell before it takes the column', [None, I, None], 'reject-all', {'operation': 'reject'},
         [None, D, None], 'reject-all', {'operation': 'reject'}),
    ]
    for name, description, marks, resolution, options, control_marks, control_resolution, control_options in shapes:
        resolver = 'RevisionProcessor' if 'operation' in options else session
        _orchard_case(corpus, name, 'reproducer', 'JSv4/Docxodus#1688', resolver[0].upper() + resolver[1:] + ' ' + description,
                      marks, resolution, **options)
        _orchard_case(corpus, name + '-control', 'control', 'JSv4/Docxodus#1688',
                      'Control beside ' + name + ': marks ' + resolver + ' resolved before the fix',
                      control_marks, control_resolution, **control_options)


def struck_cell_deletions(corpus):
    """A deleted cell whose own paragraph mark is deleted too (Docxodus #1694).

    This is the markup a comparison writes for a cell the revised document no longer has. Word's
    Accept All removes the cell and widens nothing, so the row is one cell short. Each control
    deletes the same cell with only its run tracked as deleted, where Word widens the neighbour.
    """
    for resolver, name, options in [('The session', 'delete-struck-{}-accept', {}),
                                    ('RevisionProcessor', 'processor-accept-struck-{}', {'operation': 'accept'})]:
        for index, where in enumerate(['first', 'middle']):
            marks = ['cellDel' if i == index else None for i in range(3)]
            _orchard_case(corpus, name.format(where), 'reproducer', 'JSv4/Docxodus#1694',
                          f'{resolver} accepts a deleted {where} cell whose run and paragraph mark are deleted: the row is left one cell short',
                          marks, 'accept-all', struck='mark', **options)
            _orchard_case(corpus, name.format(where) + '-control', 'control', 'JSv4/Docxodus#1694',
                          f'{resolver} accepts a deleted {where} cell whose run alone is deleted: a neighbour takes the column',
                          marks, 'accept-all', struck='run', **options)


# ---------------------------------------------------------------------------------------------
# Docxodus #1268: rejecting revisions in a Strict-conformance package
# ---------------------------------------------------------------------------------------------

def strict_rejects(corpus):
    """The same tracked replacement in a Strict package and, as the control, a Transitional one.

    The two inputs differ only in namespace and relationship-type URIs; both expect the Transitional
    original, and the scorer reads an output of either conformance class."""
    def body(tracked, rev=None):
        middle = rev.dele(t('Amber prism')) + rev.ins(t('Indigo prism')) if tracked else t('Amber prism')
        return p(t('Ledger ') + middle + t(' closes.')) + p(t(CLOSING))
    for strict in (True, False):
        name = 'redline-reject-strict' + ('' if strict else '-control')
        original = corpus.file(name, 'original', body=body(False))
        tracked = corpus.file(name, 'tracked', body=body(True, Revisions()), strict=strict)
        corpus.add(name, 'revisions', 'reproducer' if strict else 'control', 'JSv4/Docxodus#1268',
                   'Rejecting one deletion and one insertion in a ' + ('Strict' if strict else 'Transitional') + '-conformance package',
                   'reject', [dict(tracked, role='input')], {'output': original}, original,
                   [{'type': 'revision-count', 'version': 1, 'scope': 'output', 'max': 0}])


# ---------------------------------------------------------------------------------------------
# Docxodus #1702: an inserted chart whose part is written in the Strict namespaces
# ---------------------------------------------------------------------------------------------

def strict_chart_parts(corpus):
    """A Transitional package gains a chart whose own part uses the Strict namespaces.

    The chart names its annotation drawing through r:id. In the reproducer that attribute is in the
    Strict relationships namespace; the control's chart part is Transitional. Nothing else differs."""
    transitional = {'c': 'http://schemas.openxmlformats.org/drawingml/2006/chart',
                    'a': 'http://schemas.openxmlformats.org/drawingml/2006/main', 'r': R}
    strict_names = {'c': 'http://purl.oclc.org/ooxml/drawingml/chart', 'a': 'http://purl.oclc.org/ooxml/drawingml/main',
                    'r': 'http://purl.oclc.org/ooxml/officeDocument/relationships'}
    def points(values):
        return f'<c:ptCount val="{len(values)}"/>' + ''.join(f'<c:pt idx="{i}"><c:v>{v}</c:v></c:pt>' for i, v in enumerate(values))
    def chart(names):
        axis = ('<c:{0}><c:axId val="{1}"/><c:scaling><c:orientation val="minMax"/></c:scaling><c:delete val="0"/>'
                '<c:axPos val="{2}"/><c:crossAx val="{3}"/></c:{0}>')
        return ('<c:chartSpace ' + ' '.join(f'xmlns:{k}="{v}"' for k, v in names.items()) + '>'
                '<c:chart><c:autoTitleDeleted val="1"/><c:plotArea><c:layout/><c:barChart><c:barDir val="col"/>'
                '<c:grouping val="clustered"/><c:varyColors val="0"/><c:ser><c:idx val="0"/><c:order val="0"/>'
                '<c:cat><c:strLit>' + points(('Alder', 'Birch', 'Cedar')) + '</c:strLit></c:cat>'
                '<c:val><c:numLit><c:formatCode>General</c:formatCode>' + points((41, 36, 29)) + '</c:numLit></c:val>'
                '</c:ser><c:axId val="501"/><c:axId val="502"/></c:barChart>'
                + axis.format('catAx', 501, 'b', 502) + axis.format('valAx', 502, 'l', 501) +
                '</c:plotArea><c:plotVisOnly val="1"/></c:chart><c:userShapes r:id="rShapes"/></c:chartSpace>')
    shapes = ('<c:userShapes xmlns:c="' + transitional['c'] + '" xmlns:a="' + transitional['a'] + '" '
              'xmlns:cdr="http://schemas.openxmlformats.org/drawingml/2006/chartDrawing"><cdr:relSizeAnchor>'
              '<cdr:from><cdr:x>0.55</cdr:x><cdr:y>0.04</cdr:y></cdr:from><cdr:to><cdr:x>0.97</cdr:x><cdr:y>0.2</cdr:y></cdr:to>'
              '<cdr:sp macro="" textlink=""><cdr:nvSpPr><cdr:cNvPr id="2" name="Note"/><cdr:cNvSpPr txBox="1"/></cdr:nvSpPr>'
              '<cdr:spPr><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></cdr:spPr><cdr:txBody><a:bodyPr/>'
              '<a:p><a:r><a:rPr lang="en-US" sz="1000"/><a:t>Crates per week</a:t></a:r></a:p></cdr:txBody></cdr:sp>'
              '</cdr:relSizeAnchor></c:userShapes>')
    drawing = ('<w:r><w:drawing xmlns:a="' + transitional['a'] + '" xmlns:c="' + transitional['c'] + '" '
               'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing">'
               '<wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="4572000" cy="2743200"/>'
               '<wp:docPr id="1" name="Crate chart"/><wp:cNvGraphicFramePr/><a:graphic>'
               '<a:graphicData uri="' + transitional['c'] + '"><c:chart r:id="rChart"/></a:graphicData></a:graphic>'
               '</wp:inline></w:drawing></w:r>')
    for strict in (True, False):
        chart_parts = dict(
            relations_extra=[('rChart', 'chart', 'charts/chart1.xml')],
            content_types_extra=('<Override PartName="/word/charts/chart1.xml" ContentType="application/vnd.openxmlformats-officedocument.drawingml.chart+xml"/>'
                                 '<Override PartName="/word/drawings/drawing1.xml" ContentType="application/vnd.openxmlformats-officedocument.drawingml.chartshapes+xml"/>'),
            extra_parts={'word/charts/chart1.xml': chart(strict_names if strict else transitional),
                         'word/charts/_rels/chart1.xml.rels': ('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                                                               f'<Relationship Id="rShapes" Type="{R}/chartUserShapes" Target="../drawings/drawing1.xml"/></Relationships>'),
                         'word/drawings/drawing1.xml': shapes})
        rev = Revisions()
        corpus.compare('redline-insert-chart-strict-part' + ('' if strict else '-control'), 'packages',
                       'reproducer' if strict else 'control', 'JSv4/Docxodus#1702',
                       'A paragraph holding a chart is inserted; the chart part names its annotation drawing through r:id in the '
                       + ('Strict' if strict else 'Transitional') + ' relationships namespace. The redline keeps that drawing.',
                       dict(body=p(t(INTRO)) + p(t(CLOSING))),
                       dict(chart_parts, body=p(t(INTRO)) + p(drawing) + p(t(CLOSING))),
                       dict(chart_parts, body=p(t(INTRO)) + p(rev.ins(drawing), mark=rev.mark('ins')) + p(t(CLOSING))),
                       [untracked(INTRO, CLOSING), {'type': 'relationship-ids', 'version': 1, 'scope': 'redline'}],
                       assets='All text and chart XML are generated here; no images, workbooks or embedded font files')


def deleted_textbox_text(corpus):
    """A deleted run that anchors a text box (Docxodus #1699).

    A text box is a story of its own: the w:del around the anchoring run does not reach into
    w:txbxContent. Word 2024 writes the box's text as ordinary w:t when it tracks the deletion of a
    text box, and reports a package whose box holds w:delText with no deletion of its own as
    corrupt. The control deletes a paragraph beside a text box that stays.
    """
    ns = ('xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
          'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
          'xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape" '
          'xmlns:v="urn:schemas-microsoft-com:vml"')
    story = '<w:txbxContent>' + p(t('Hawthorn filters rotate weekly.')) + '</w:txbxContent>'
    box = ('<w:r ' + ns + '><mc:AlternateContent><mc:Choice Requires="wps"><w:drawing>'
           '<wp:anchor distT="0" distB="0" distL="114300" distR="114300" simplePos="0" relativeHeight="2" '
           'behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1"><wp:simplePos x="0" y="0"/>'
           '<wp:positionH relativeFrom="column"><wp:posOffset>0</wp:posOffset></wp:positionH>'
           '<wp:positionV relativeFrom="paragraph"><wp:posOffset>228600</wp:posOffset></wp:positionV>'
           '<wp:extent cx="2286000" cy="457200"/><wp:effectExtent l="0" t="0" r="0" b="0"/>'
           '<wp:wrapSquare wrapText="bothSides"/><wp:docPr id="1" name="Hawthorn callout"/><wp:cNvGraphicFramePr/>'
           '<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape">'
           '<wps:wsp><wps:cNvSpPr txBox="1"/><wps:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="2286000" cy="457200"/></a:xfrm>'
           '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></wps:spPr><wps:txbx>' + story + '</wps:txbx>'
           '<wps:bodyPr rot="0" vert="horz" wrap="square" lIns="91440" tIns="45720" rIns="91440" bIns="45720" anchor="t"/>'
           '</wps:wsp></a:graphicData></a:graphic></wp:anchor></w:drawing></mc:Choice><mc:Fallback><w:pict>'
           '<v:shape id="HawthornCallout" type="#_x0000_t202" style="position:absolute;margin-top:18pt;width:180pt;height:36pt;z-index:2">'
           '<v:textbox>' + story + '</v:textbox></v:shape></w:pict></mc:Fallback></mc:AlternateContent></w:r>')
    lead, note, closing = 'Hawthorn maintenance plan. ', 'Hawthorn review is yearly.', 'Hawthorn register complete.'
    assertions = [untracked(closing), {'type': 'deleted-text-owned', 'version': 1, 'scope': 'redline'}]
    rev = Revisions()
    # Not rev.dele: the box's text keeps its ordinary spelling inside the deleted run.
    corpus.compare('redline-deleted-textbox-text', 'revisions', 'reproducer', 'JSv4/Docxodus#1699',
                   'The run anchoring a text box is deleted; the text inside the box stays ordinary',
                   {'body': p(t(lead) + box) + p(t(closing))}, {'body': p(t(lead)) + p(t(closing))},
                   {'body': p(t(lead) + f'<w:del {rev.attrs(AUTHOR)}>{box}</w:del>') + p(t(closing))}, assertions)
    rev = Revisions()
    corpus.compare('redline-deleted-textbox-text-control', 'revisions', 'control', 'JSv4/Docxodus#1699',
                   'A paragraph beside a text box is deleted; the box stays',
                   {'body': p(t(lead) + box) + p(t(note)) + p(t(closing))}, {'body': p(t(lead) + box) + p(t(closing))},
                   {'body': p(t(lead) + box) + p(rev.dele(t(note)), mark=rev.mark('del')) + p(t(closing))}, assertions)


def picture_bullet_lists(corpus):
    """Lists whose bullet is a picture, added by the revision or replaced by an unrelated list.

    A level names its picture by w:lvlPicBulletId, the id of a w:numPicBullet in the numbering part,
    whose shape names an image relationship of that part. A redline built on the original must bring
    all three for a list it takes from the revision. In the shared-id case both documents call their
    own, different picture "bullet 0". The control adds the same list with an ordinary bullet."""
    teal, rust = png(8, 8, lambda x, y: (0, 128, 128)), png(8, 8, lambda x, y: (176, 64, 32))
    lead = 'Sorrel depot checklist applies to every shift.'
    added = ['Sorrel step: inspect the intake valves.', 'Sorrel step: log the coolant reading.']
    former = ['Fennel task: sweep the loading bay.', 'Fennel task: stack the empty crates.']

    def lists(pictures, levels):
        """A numbering part: one picture bullet per image, and list i+1 on definition i with (indent, bullet id)."""
        bullets = ''.join(f'<w:numPicBullet w:numPicBulletId="{i}"><w:pict><v:shape id="_x0000_i{1025 + i}" style="width:9pt;height:9pt" o:bullet="t">'
                          f'<v:imagedata r:id="rBullet{i}" o:title=""/></v:shape></w:pict></w:numPicBullet>' for i in range(len(pictures)))
        definitions = ''.join(f'<w:abstractNum w:abstractNumId="{i}"><w:multiLevelType w:val="hybridMultilevel"/><w:lvl w:ilvl="0"><w:start w:val="1"/>'
                              '<w:numFmt w:val="bullet"/><w:lvlText w:val="o"/>' + ('' if bullet is None else f'<w:lvlPicBulletId w:val="{bullet}"/>')
                              + f'<w:lvlJc w:val="left"/><w:pPr><w:ind w:left="{indent}" w:hanging="360"/></w:pPr></w:lvl></w:abstractNum>'
                              for i, (indent, bullet) in enumerate(levels))
        instances = ''.join(f'<w:num w:numId="{i + 1}"><w:abstractNumId w:val="{i}"/></w:num>' for i in range(len(levels)))
        parts = {'word/numbering.xml': f'<w:numbering xmlns:w="{W}" xmlns:r="{R}" xmlns:v="urn:schemas-microsoft-com:vml" '
                                       f'xmlns:o="urn:schemas-microsoft-com:office:office">{bullets}{definitions}{instances}</w:numbering>'}
        types = '<Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>'
        if pictures:
            parts['word/_rels/numbering.xml.rels'] = ('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                                                      + ''.join(f'<Relationship Id="rBullet{i}" Type="{R}/image" Target="media/bullet{i}.png"/>' for i in range(len(pictures)))
                                                      + '</Relationships>')
            parts.update({f'word/media/bullet{i}.png': payload for i, payload in enumerate(pictures)})
            types = '<Default Extension="png" ContentType="image/png"/>' + types
        return dict(relations_extra=[('rNumbering', 'numbering', 'numbering.xml')], content_types_extra=types, extra_parts=parts)

    def items(texts, number, wrap=None, mark=''):
        return ''.join(p(wrap(t(text)) if wrap else t(text), props=f'<w:numPr><w:ilvl w:val="0"/><w:numId w:val="{number}"/></w:numPr>', mark=mark() if mark else '')
                       for text in texts)

    def drawn(scope, texts, picture):
        return {'type': 'picture-bullets', 'version': 1, 'scope': scope,
                'items': [[text, picture and hashlib.sha256(picture).hexdigest()] for text in texts]}

    def document(middle, **numbering):
        return dict(body=p(t(lead)) + middle + p(t(CLOSING)), **numbering)

    assets = ('All text is generated here. word/media/bullet*.png are original single-colour 8x8 PNG squares written by '
              'fixtures.png in this function; no other images or embedded font files')
    for picture in (teal, None):
        numbering = lists([picture] if picture else [], [(720, 0 if picture else None)])
        rev = Revisions()
        corpus.compare('redline-picture-bullet-inserted' if picture else 'redline-picture-bullet-symbol-control', 'packages',
                       'reproducer' if picture else 'control', 'JSv4/Docxodus#1700',
                       'The revision adds a two-item list whose bullet is ' + ('a picture' if picture else 'an ordinary character')
                       + ' to a document with no numbering part.',
                       document(''), document(items(added, 1), **numbering),
                       document(items(added, 1, rev.ins, lambda: rev.mark('ins')), **numbering),
                       [untracked(lead, CLOSING), drawn('accepted', added, picture), drawn('rejected', [], None)], assets)
    rev = Revisions()
    corpus.compare('redline-picture-bullet-shared-id', 'packages', 'reproducer', 'JSv4/Docxodus#1700',
                   'A list with one picture bullet is replaced by an unrelated list with another; both documents number their picture bullet 0.',
                   document(items(former, 1), **lists([rust], [(720, 0)])), document(items(added, 1), **lists([teal], [(900, 0)])),
                   document(items(former, 1, rev.dele, lambda: rev.mark('del')) + items(added, 2, rev.ins, lambda: rev.mark('ins')),
                            **lists([rust, teal], [(720, 0), (900, 1)])),
                   [untracked(lead, CLOSING), drawn('accepted', added, teal), drawn('rejected', former, rust)], assets)


def mixed_section_stories(corpus):
    """Section breaks both deleted and inserted: each review section keeps the stories of what it holds.

    The original has three sections of quarry notes, each with its own default header. The reproducer's
    revision replaces the whole body with two sections of unrelated kiln notes, each with its own header,
    so the comparison deletes two section breaks and inserts one. The redline writes the inserted kiln
    paragraphs before the deleted quarry ones; every review section pairs the headers of the sections
    whose content it holds, and reject restores each original header in place. A section holding only
    quarry text disappears on accept, so it keeps its own quarry header unchanged, as the reference
    compare leaves it. The control's revision has one section, so only deleted breaks occur."""
    quarry = ['Masons split granite blocks at the northern quarry face before the carts arrive.',
              'The foreman records every cracked slab in a notebook kept beside the crane.',
              'Rainwater drains from the lowest bench through a channel cut last winter.']
    kiln = ['Potters stack glazed bowls on the upper shelves of the brick kiln at dawn.',
            'A thermometer above the firebox shows when the second glaze may begin.']

    def document(sections, headers):
        """`sections` lists (paragraph makers, header relationship id); a maker takes the paragraph's
        section properties, empty except on the last paragraph of a non-final section."""
        names = {rid: f'header{n}.xml' for n, rid in enumerate(headers, 1)}
        def sect(rid):
            return SECTION.format(refs=f'<w:headerReference w:type="default" r:id="{rid}"/>')
        body = ''
        for i, (makers, rid) in enumerate(sections):
            for j, make in enumerate(makers):
                body += make(sect(rid) if i < len(sections) - 1 and j == len(makers) - 1 else '')
        return dict(body=body, section=sect(sections[-1][1]),
                    relations_extra=[(rid, 'header', name) for rid, name in names.items()],
                    content_types_extra=''.join(f'<Override PartName="/word/{name}" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>' for name in names.values()),
                    extra_parts={f'word/{name}': f'<w:hdr {NAMESPACES}>{headers[rid]}</w:hdr>' for rid, name in names.items()})

    def plain(text):
        return lambda props: p(t(text), props=props)

    for control in (False, True):
        rev = Revisions()
        # Paragraph-mark properties precede the section carrier in CT_PPr.
        def inserted(text):
            return lambda props: p(rev.ins(t(text)), props='<w:rPr>' + rev.mark('ins') + '</w:rPr>' + props)
        def deleted(text):
            return lambda props: p(rev.dele(t(text)), props='<w:rPr>' + rev.mark('del') + '</w:rPr>' + props)
        def story(inserted_label=None, deleted_label=None):
            return p((rev.ins(t(inserted_label)) if inserted_label else '') + (rev.dele(t(deleted_label)) if deleted_label else ''))
        left = document([([plain(text)], f'rQuarry{n}') for n, text in enumerate(quarry, 1)],
                        {f'rQuarry{n}': p(t(f'Quarry ledger {n}')) for n in (1, 2, 3)})
        if control:
            right = document([([plain(text) for text in kiln], 'rKiln1')], {'rKiln1': p(t('Kiln register 1'))})
            # The kiln text shares the first deleted carrier's section; the rest hold quarry text only.
            authored = document([([inserted(text) for text in kiln] + [deleted(quarry[0])], 'rReview1'),
                                 ([deleted(quarry[1])], 'rReview2'), ([deleted(quarry[2])], 'rReview3')],
                                {'rReview1': story('Kiln register 1', 'Quarry ledger 1'),
                                 'rReview2': p(t('Quarry ledger 2')),
                                 'rReview3': story('Kiln register 1', 'Quarry ledger 3')})
            values = ['Kiln register 1Quarry ledger 1', 'Quarry ledger 2', 'Kiln register 1Quarry ledger 3']
            boundaries = [('accepted', []), ('rejected', [0, 1])]
        else:
            right = document([([plain(text)], f'rKiln{n}') for n, text in enumerate(kiln, 1)],
                             {f'rKiln{n}': p(t(f'Kiln register {n}')) for n in (1, 2)})
            # The inserted kiln boundary opens the review; the second kiln section's text shares the
            # first deleted carrier's section, and the last review section pairs both final sections.
            authored = document([([inserted(kiln[0])], 'rReview1'), ([inserted(kiln[1]), deleted(quarry[0])], 'rReview2'),
                                 ([deleted(quarry[1])], 'rReview3'), ([deleted(quarry[2])], 'rReview4')],
                                {'rReview1': story('Kiln register 1'),
                                 'rReview2': story('Kiln register 2', 'Quarry ledger 1'),
                                 'rReview3': p(t('Quarry ledger 2')),
                                 'rReview4': story('Kiln register 2', 'Quarry ledger 3')})
            values = ['Kiln register 1', 'Kiln register 2Quarry ledger 1', 'Quarry ledger 2', 'Kiln register 2Quarry ledger 3']
            boundaries = [('accepted', [0]), ('rejected', [0, 1])]
        assertions = [{'type': 'section-stories', 'version': 1, 'scope': 'redline', 'story': 'header',
                       'kind': 'default', 'values': values}]
        assertions += [{'type': 'section-boundaries', 'version': 1, 'scope': scope, 'afterParagraphs': indices}
                       for scope, indices in boundaries]
        corpus.compare('redline-mixed-section-stories' + ('-deleted-control' if control else ''), 'revisions',
                       'control' if control else 'reproducer', 'JSv4/Docxodus#1757',
                       'A three-section body replaced by unrelated text in ' + ('one section, so only section breaks are deleted'
                       if control else 'two sections, so section breaks are both deleted and inserted')
                       + '; each review section keeps the headers of the sections it holds and reject restores every original header',
                       left, right, authored, assertions)


# ---------------------------------------------------------------------------------------------
# Docxodus #1758: values Strict writes in a form Transitional does not have
# ---------------------------------------------------------------------------------------------

def strict_values(corpus):
    """A Strict package whose header row carries w:cnfStyle, which Strict writes with its twelve flags
    and no w:val, and whose shape darkens its fill with a:lumMod, which Strict writes as a percent
    string ("50%"). The revision changes one word of the closing paragraph.

    The control is the same pair written as Transitional (w:val="100000000000", val="50000"). The
    authored redline is Transitional in both cases and writes each value in its Transitional form."""
    flags = ('firstRow', 'lastRow', 'firstColumn', 'lastColumn', 'oddVBand', 'evenVBand', 'oddHBand', 'evenHBand',
             'firstRowFirstColumn', 'firstRowLastColumn', 'lastRowFirstColumn', 'lastRowLastColumn')
    strict_names = {'a': 'http://purl.oclc.org/ooxml/drawingml/main',
                    'wp': 'http://purl.oclc.org/ooxml/drawingml/wordprocessingDrawing'}
    transitional = {'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
                    'wp': 'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing',
                    'wps': 'http://schemas.microsoft.com/office/word/2010/wordprocessingShape'}

    def cnf(strict):
        return ('<w:cnfStyle ' + ('' if strict else 'w:val="100000000000" ')
                + ' '.join(f'w:{flag}="{int(flag == "firstRow")}"' for flag in flags) + '/>')

    def cell(text, header, strict):
        return (f'<w:tc><w:tcPr>{cnf(strict) if header else ""}<w:tcW w:w="2400" w:type="dxa"/></w:tcPr>'
                + p(t(text), props=cnf(strict) if header else '') + '</w:tc>')

    def body(closing, strict):
        # A Strict save folds the shape's wps elements into the wordprocessingDrawing namespace.
        shape = 'wp' if strict else 'wps'
        table = ('<w:tbl><w:tblPr><w:tblW w:w="4800" w:type="dxa"/></w:tblPr>'
                 '<w:tblGrid><w:gridCol w:w="2400"/><w:gridCol w:w="2400"/></w:tblGrid>'
                 f'<w:tr><w:trPr>{cnf(strict)}</w:trPr>{cell("Batch", True, strict)}{cell("Firing", True, strict)}</w:tr>'
                 f'<w:tr>{cell("Kiln glaze", False, strict)}{cell("Cone 6", False, strict)}</w:tr></w:tbl>')
        drawing = ('<w:r><w:drawing ' + ' '.join(f'xmlns:{k}="{v}"' for k, v in (strict_names if strict else transitional).items()) + '>'
                   '<wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="914400" cy="457200"/>'
                   '<wp:docPr id="1" name="Badge"/><a:graphic>'
                   f'<a:graphicData uri="{transitional["wps"]}"><{shape}:wsp><{shape}:cNvSpPr/><{shape}:spPr>'
                   '<a:xfrm><a:off x="0" y="0"/><a:ext cx="914400" cy="457200"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
                   f'<a:solidFill><a:srgbClr val="4472C4"><a:lumMod val="{"50%" if strict else "50000"}"/></a:srgbClr></a:solidFill>'
                   f'</{shape}:spPr><{shape}:bodyPr/></{shape}:wsp></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')
        return p(t('Kiln roster')) + table + p(drawing) + closing

    kept, rest = 'Vent every ', ' before the night shift.'
    for strict in (True, False):
        rev = Revisions()
        corpus.compare('redline-strict-values' + ('' if strict else '-control'), 'packages',
                       'reproducer' if strict else 'control', 'JSv4/Docxodus#1758',
                       'One word of the closing paragraph changes in a ' + ('Strict' if strict else 'Transitional')
                       + '-conformance package whose header row carries w:cnfStyle and whose shape darkens its fill '
                       'with a:lumMod. The redline writes both values in their Transitional form.',
                       dict(body=body(p(t(kept + 'flue' + rest)), strict), strict=strict),
                       dict(body=body(p(t(kept + 'damper' + rest)), strict), strict=strict),
                       dict(body=body(p(t(kept) + rev.dele(t('flue')) + rev.ins(t('damper')) + t(rest)), False)),
                       [untracked('Kiln roster', 'Batch', 'Firing', 'Kiln glaze', 'Cone 6', kept, rest)],
                       assets='All text, table and shape XML are generated here; no images or embedded font files')


def tab_break_edits(corpus):
    """A tab or line break in a paragraph changes nothing about how the text around it is compared.

    A comparison that groups tabs and breaks with note references and images falls back, for any paragraph that
    holds one, to a diff anchored on every token, spaces included. A replaced phrase then comes out as one-word
    deletions and insertions around kept spaces, or around a kept tab between its words; a lone shared comma
    stays unmarked between one-word spans; and a clause laid out as tab, label, tab, text stays one edited
    paragraph when it is rewritten. Each reproducer has a control without the tab or break, and two more controls
    keep a tab that is itself the edit, and an edited tabbed clause, as edits."""
    tab, line_break = '<w:r><w:tab/></w:r>', '<w:r><w:br/></w:r>'
    issue = 'JSv4/Docxodus#1759'
    blocks = {'type': 'revision-blocks', 'version': 1, 'scope': 'redline'}

    def kind(name):
        return 'control' if name.endswith('control') else 'reproducer'

    # The sentence is one run, or, with a joiner between the phrase's words, three runs and no punctuation, so
    # that no lone-punctuation rule decides whether a tab between the replaced words may anchor the diff.
    head, tail = 'Every harbor pilot ', ' before noon'
    for name, lead, join, where in (('phrase-control', '', None, 'a sentence'),
                                    ('phrase-lead-tab', tab, None, 'a paragraph that starts with a tab'),
                                    ('phrase-lead-break', line_break, None, 'a paragraph that starts with a line break'),
                                    ('phrase-inner-space-control', '', t(' '), 'a sentence of three runs'),
                                    ('phrase-inner-tab', '', tab, 'a sentence with a tab between its words')):
        def phrase(first, second, wrap=lambda content: content, join=join):
            return wrap(t(first + ' ' + second) if join is None else t(first) + join + t(second))
        def sentence(first, second, lead=lead, join=join):
            text = (t(head + first + ' ' + second + tail + '.') if join is None
                    else t(head + first) + join + t(second + tail))
            return p(lead + text) + p(t(CLOSING))
        rev = Revisions()
        corpus.compare('redline-tab-' + name, 'revisions', kind(name), issue,
                       f'A phrase replaced in {where} is one deletion and one insertion',
                       dict(body=sentence('logs tide', 'charts')), dict(body=sentence('checks wind gauges', 'and buoy lamps')),
                       dict(body=p(lead + t(head) + phrase('logs tide', 'charts', rev.dele)
                                   + phrase('checks wind gauges', 'and buoy lamps', rev.ins)
                                   + t(tail + ('.' if join is None else ''))) + p(t(CLOSING))),
                       [blocks, untracked(head, tail, CLOSING)])

    for name, lead in (('comma-control', ''), ('comma-lead-tab', tab)):
        rev = Revisions()
        corpus.compare('redline-tab-' + name, 'revisions', kind(name), issue,
                       'A lone shared comma between replaced words is replaced with them'
                       + (' in a paragraph that starts with a tab' if lead else ''),
                       dict(body=p(lead + t('Ropes, nets and hooks are stowed.')) + p(t(CLOSING))),
                       dict(body=p(lead + t('Sails, oars and cleats are stowed.')) + p(t(CLOSING))),
                       dict(body=p(lead + rev.dele(t('Ropes, nets')) + rev.ins(t('Sails, oars')) + t(' and ')
                                   + rev.dele(t('hooks')) + rev.ins(t('cleats')) + t(' are stowed.')) + p(t(CLOSING))),
                       [{'type': 'revision-text', 'version': 1, 'scope': 'redline', 'kind': 'del', 'text': 'Ropes, nets'},
                        untracked(' and ', ' are stowed.', CLOSING)])

    def frame(middle):
        return p(t('Schedule of works')) + middle + p(t('Signed and dated below.'))
    old = 'For courier by with for warehouse on supplier voucher for by ledger supplier manifest courier with.'
    new = 'Lease garden tenant of for utilities and utilities on fixtures notice repair fixtures by notice tenant.'
    for name, label in (('clause-control', lambda text: t('(3) ' + text)),
                        ('clause-tabbed', lambda text: tab + t('(3)') + tab + t(text))):
        rev = Revisions()
        corpus.compare('redline-tab-' + name, 'revisions', kind(name), issue,
                       'A clause rewritten in other words, sharing only its label and a few short words, is replaced whole'
                       + ('' if name.endswith('control') else '; it is laid out as tab, label, tab, text'),
                       dict(body=frame(p(label(old)))), dict(body=frame(p(label(new)))),
                       dict(body=frame(p(rev.ins(label(new)), mark=rev.mark('ins')) + p(rev.dele(label(old)), mark=rev.mark('del')))),
                       [blocks, untracked('Schedule of works', 'Signed and dated below.')])

    edited = ('The supplier ', ('shall', 'must'), ' deliver the goods to the warehouse before the end of each ',
              ('month', 'quarter'), '.')
    def clause(side, rev=None):
        content = tab + t('(4)') + tab
        for piece in edited:
            if isinstance(piece, str):
                content += t(piece)
            elif rev is None:
                content += t(piece[side])
            else:
                content += rev.dele(t(piece[0])) + rev.ins(t(piece[1]))
        return p(content)
    rev = Revisions()
    corpus.compare('redline-tab-clause-edited-control', 'revisions', 'control', issue,
                   'A clause laid out as tab, label, tab, text with two words changed stays one edited paragraph',
                   dict(body=frame(clause(0))), dict(body=frame(clause(1))), dict(body=frame(clause(None, rev))),
                   [untracked(edited[0], edited[2])])

    rev = Revisions()
    corpus.compare('redline-tab-for-space-control', 'revisions', 'control', issue,
                   'A space replaced by a tab is the edit itself: the space is deleted and the tab inserted',
                   dict(body=p(t(head + 'logs tide') + t(' ') + t('charts' + tail)) + p(t(CLOSING))),
                   dict(body=p(t(head + 'logs tide') + tab + t('charts' + tail)) + p(t(CLOSING))),
                   dict(body=p(t(head + 'logs tide') + rev.dele(t(' ')) + rev.ins(tab) + t('charts' + tail)) + p(t(CLOSING))),
                   [untracked(head + 'logs tide', 'charts' + tail, CLOSING)])


def shared_header_removal(corpus):
    """The revision removes every header while two original sections share one header part.

    The original has three sections of signal-tower notes. In the reproducer its first and third
    sections reference the same header part and the second has its own; in the control each section
    has its own part. Both revisions keep the body and section breaks and reference no header at all.
    Header references cannot be tracked, so the redline keeps one reference per section and marks each
    header's text deleted; like the reference compare, the authored redline gives every section a part
    of its own. Reject restores each original header in place. Accept leaves every section's header
    story empty, so the accepted expectation is the revision with those empty stories."""
    notes = ['Keepers raise the storm cone above the signal tower when the glass falls.',
             'The night watch logs every passing lantern in the tower book.',
             'Spare flags are folded into the cedar chest beneath the stair.']

    def document(stories, refs):
        """`stories` maps a header relationship id to its paragraphs; `refs` gives each section's id."""
        def sect(rid):
            return SECTION.format(refs=f'<w:headerReference w:type="default" r:id="{rid}"/>' if rid else '')
        body = ''.join(p(t(text), props=sect(rid) if i < len(notes) - 1 else '')
                       for i, (text, rid) in enumerate(zip(notes, refs)))
        names = {rid: f'header{n}.xml' for n, rid in enumerate(stories, 1)}
        return dict(body=body, section=sect(refs[-1]),
                    relations_extra=[(rid, 'header', name) for rid, name in names.items()],
                    content_types_extra=''.join(f'<Override PartName="/word/{name}" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>' for name in names.values()),
                    extra_parts={f'word/{name}': f'<w:hdr {NAMESPACES}>{stories[rid]}</w:hdr>' for rid, name in names.items()})

    review = ['rReview1', 'rReview2', 'rReview3']
    for control in (False, True):
        labels = ['Tower ledger', 'Stair ledger', 'Chest ledger' if control else 'Tower ledger']
        parts = {'rTower': 'Tower ledger', 'rStair': 'Stair ledger'} | ({'rChest': 'Chest ledger'} if control else {})
        refs = ['rTower', 'rStair', 'rChest' if control else 'rTower']
        case_id = 'redline-shared-header-removed' + ('-own-control' if control else '')
        rev = Revisions()
        left = corpus.file(case_id, 'left', **document({rid: p(t(text)) for rid, text in parts.items()}, refs))
        right = corpus.file(case_id, 'right', **document({}, [None, None, None]))
        accepted = corpus.file(case_id, 'accepted', **document({rid: p() for rid in review}, review))
        authored = corpus.file(case_id, 'authored-redline', **document(
            {rid: p(rev.dele(t(text))) for rid, text in zip(review, labels)}, review))
        corpus.add(case_id, 'revisions', 'control' if control else 'reproducer', 'JSv4/Docxodus#1763',
                   'The revision removes every header from a three-section body whose ' +
                   ('sections each have their own header part' if control else 'first and third sections share one header part')
                   + '; reject restores each original header in place and accept leaves every header story empty',
                   'compare', [dict(left, role='left'), dict(right, role='right')], {'accepted': accepted, 'rejected': left},
                   authored, [{'type': 'section-stories', 'version': 1, 'scope': 'redline', 'story': 'header',
                               'kind': 'default', 'values': labels}, untracked(*notes)])


LOCK_NOTES = ['The lock keeper opens the upper gates once the basin water settles.',
              'Barges wait below the weir until the lower paddles are drawn.']


def lock_document(stories, refs, kinds=('default',), first_props='', first_top=1440, second=None):
    """Two sections of lock notes. `stories` maps a header relationship id to its paragraphs. `refs` gives
    each section's ids, one per kind in `kinds` (None for no reference). `first_props` is literal OOXML
    that ends the first section's properties (a `w:titlePg`, a `w:sectPrChange`), and `first_top` is that
    section's top margin in twips. `second` replaces the second section's runs."""
    def sect(ids, props='', top=1440):
        refs_xml = ''.join(f'<w:headerReference w:type="{kind}" r:id="{rid}"/>' for kind, rid in zip(kinds, ids or ()))
        return (SECTION.format(refs=refs_xml).replace('w:top="1440"', f'w:top="{top}"')
                .replace('</w:sectPr>', props + '</w:sectPr>'))
    names = {rid: f'header{n}.xml' for n, rid in enumerate(stories, 1)}
    return dict(body=p(t(LOCK_NOTES[0]), props=sect(refs[0], first_props, first_top)) + p(second or t(LOCK_NOTES[1])),
                section=sect(refs[1]),
                relations_extra=[(rid, 'header', name) for rid, name in names.items()],
                content_types_extra=''.join(f'<Override PartName="/word/{name}" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>' for name in names.values()),
                extra_parts={f'word/{name}': f'<w:hdr {NAMESPACES}>{stories[rid]}</w:hdr>' for rid, name in names.items()})


def revision_part_two_stories(corpus):
    """A revision names its header parts by relationship ids of its own.

    The original's two sections of lock notes each have a header part: `Upper basin` under `rHeader1` and
    `Lower basin` under `rHeader2`. In `redline-revision-part-two-stories` the revision keeps `Upper basin`
    in the first section under a new id, `rHeader3`, and lets the second section inherit it, so one
    revision part pairs with two original stories: unchanged against the first section's, changed against
    the second's. In `redline-header-ids-swapped` both headers are unchanged but the revision gives
    `Upper basin` the id `rHeader2` and `Lower basin` the id `rHeader1`. In the control,
    `redline-header-ids-renamed-control`, both are unchanged under ids the original does not use. In these
    two the revision also changes one word of the second section's text, `paddles` to `sluices`.
    Header references cannot be tracked, so a correct redline keeps a reference in every section. Reject
    must show each original header in its own section. Accept must show the revision's; for the first
    reproducer the second section keeps its reference, so the accepted expectation is the revision with
    `Upper basin` referenced from both sections."""
    original = {'rHeader1': p(t('Upper basin')), 'rHeader2': p(t('Lower basin'))}
    left_refs = [('rHeader1',), ('rHeader2',)]
    head, tail = LOCK_NOTES[1].split('paddles')
    edited = t(head + 'sluices' + tail)
    cases = [
        ('redline-revision-part-two-stories', 'reproducer',
         "The revision keeps the first section's header under a new relationship id and lets the second section "
         "inherit it, so one revision part pairs with two original headers; reject restores each section's own header",
         lock_document({'rHeader3': p(t('Upper basin'))}, [('rHeader3',), None])),
        ('redline-header-ids-swapped', 'reproducer',
         "Both headers are unchanged but the revision swaps their relationship ids and edits a word of the body; "
         "accept and reject keep each section's own header",
         lock_document({'rHeader2': p(t('Upper basin')), 'rHeader1': p(t('Lower basin'))}, [('rHeader2',), ('rHeader1',)],
                       second=edited)),
        ('redline-header-ids-renamed-control', 'control',
         "Both headers are unchanged under relationship ids the original does not use and the revision edits a word "
         "of the body; accept and reject keep each section's own header",
         lock_document({'rHeader3': p(t('Upper basin')), 'rHeader4': p(t('Lower basin'))}, [('rHeader3',), ('rHeader4',)],
                       second=edited)),
    ]
    for case_id, kind, description, revised in cases:
        shared = case_id == 'redline-revision-part-two-stories'
        rev = Revisions()
        left = corpus.file(case_id, 'left', **lock_document(original, left_refs))
        right = corpus.file(case_id, 'right', **revised)
        accepted = corpus.file(case_id, 'accepted', **lock_document(
            {'rHeader1': p(t('Upper basin')), 'rHeader2': p(t('Upper basin'))}, left_refs)) if shared else right
        header = p(rev.dele(t('Lower')) + rev.ins(t('Upper')) + t(' basin')) if shared else p(t('Lower basin'))
        body = None if shared else t(head) + rev.dele(t('paddles')) + rev.ins(t('sluices')) + t(tail)
        authored = corpus.file(case_id, 'authored-redline', **lock_document(
            {'rHeader1': p(t('Upper basin')), 'rHeader2': header}, left_refs, second=body))
        kept = LOCK_NOTES if shared else (LOCK_NOTES[0], head.rstrip(), tail.strip())
        corpus.add(case_id, 'revisions', kind, 'JSv4/Docxodus#1771', description, 'compare',
                   [dict(left, role='left'), dict(right, role='right')], {'accepted': accepted, 'rejected': left},
                   authored, [untracked(*kept)])


def inline_title_page(corpus):
    """The revision turns off the title page of a section that ends inside the body.

    Both documents have two sections of lock notes. The first section's first page has the header
    `Gate register` and its other pages `Lock register`; the second section inherits both. The original's
    first section has a title page (`w:titlePg`), so its first page shows `Gate register`; the revision's
    does not. In `redline-inline-title-page-off` that is the only change, so the paragraph that ends the
    section is otherwise unchanged. The control, `redline-inline-title-page-off-margin-control`, also
    raises that section's top margin from 1440 to 1800 twips. The final section has no title page in either
    document. A correct redline gives the first section the revision's properties and records the
    original's in its `w:sectPrChange`, so reject restores the title page and accept keeps it off."""
    stories = {'rFirst': p(t('Gate register')), 'rRunning': p(t('Lock register'))}
    refs = [('rFirst', 'rRunning'), None]
    kinds = ('first', 'default')
    original_props = SECTION.format(refs='').replace('</w:sectPr>', '<w:titlePg/></w:sectPr>')
    for control in (False, True):
        case_id = 'redline-inline-title-page-off' + ('-margin-control' if control else '')
        top = 1800 if control else 1440
        rev = Revisions()
        left = corpus.file(case_id, 'left', **lock_document(stories, refs, kinds, '<w:titlePg/>'))
        right = corpus.file(case_id, 'right', **lock_document(stories, refs, kinds, first_top=top))
        authored = corpus.file(case_id, 'authored-redline', **lock_document(
            stories, refs, kinds, f'<w:sectPrChange {rev.attrs(AUTHOR)}>{original_props}</w:sectPrChange>', top))
        corpus.add(case_id, 'revisions', 'control' if control else 'reproducer', 'JSv4/Docxodus#1771',
                   'The revision turns off the title page of a section that ends inside the body'
                   + (' and raises its top margin' if control else ', its only change')
                   + '; reject restores the title page and accept keeps it off', 'compare',
                   [dict(left, role='left'), dict(right, role='right')], {'accepted': right, 'rejected': left}, authored,
                   [{'type': 'section-flags', 'version': 1, 'scope': scope, 'titlePg': flags}
                    for scope, flags in [('redline', [False, False]), ('accepted', [False, False]), ('rejected', [True, False])]]
                   + [untracked(*LOCK_NOTES)])


FERRY_NOTES = ['The harbour ferry leaves the north slip on the half hour.',
               'Foot passengers board first; cyclists wait by the ramp.']
MARGINS = '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/>'
PORTRAIT = '<w:pgSz w:w="12240" w:h="15840"/>'
LANDSCAPE = '<w:pgSz w:w="15840" w:h="12240" w:orient="landscape"/>'


def section_values(*sections, scope='redline'):
    return {'type': 'section-change-values', 'version': 1, 'scope': scope, 'sections': list(sections)}


def endpoint_widths(accepted, rejected, sections=1):
    """The changed section's page size in each resolved endpoint, which the markup view does not hold. Each
    size is (width, height) in twips."""
    rest = [{}] * (sections - 1)
    return [section_values({'pgSz@w': [size[0], None], 'pgSz@h': [size[1], None]}, *rest, scope=scope)
            for scope, size in (('accepted', accepted), ('rejected', rejected))]


def revision_bound(count):
    return {'type': 'revision-count', 'version': 1, 'scope': 'redline', 'max': count}


def section_change_values(corpus):
    """Each side of a section property change states the values the other side states.

    Docxodus #1775 reports, from a desktop word processor this bench did not capture, that the application
    reads a value one side of a `w:sectPrChange` leaves out as unchanged, not as its default. In `redline-section-orientation-default` the original's one section is portrait
    Letter and leaves `w:orient` at its default; the revision's is landscape. A redline whose archived
    `w:pgSz` copies the original's, with no `w:orient`, rejects to landscape there.
    `redline-inline-section-orientation-default` turns the first of two sections landscape, at the
    paragraph that ends it. In the control, `redline-section-orientation-stated-control`, the original
    writes `w:orient="portrait"` itself. In `redline-section-title-page-off` the original's final section has
    a title page and the revision's has none: the issue reports that a final section with no `w:titlePg`,
    beside an archive holding one, is not seen as a change there (an inline section break is read correctly). In its control the revision writes
    `<w:titlePg w:val="0"/>` itself. `section-change-values` reads the literal values on both sides of
    each section's change, and `revision-count` holds each redline to its one section revision.

    `redline-section-page-width-runs` changes only the page width of a section that ends inside the
    body; no run's formatting changes, so the only revision is the section's. In its control the same
    paragraph's run also turns bold, which is a second revision. `revision-count` bounds both."""
    def document(first, final, runs=(t(FERRY_NOTES[0]),), split=False):
        if not split:
            return dict(body=p(''.join(runs)) + p(t(FERRY_NOTES[1])), section=f'<w:sectPr>{final}</w:sectPr>')
        return dict(body=p(''.join(runs), props=f'<w:sectPr>{first}</w:sectPr>') + p(t(FERRY_NOTES[1])),
                    section=f'<w:sectPr>{final}</w:sectPr>')
    def archived(rev, props):
        return f'<w:sectPrChange {rev.attrs(AUTHOR)}><w:sectPr>{props}</w:sectPr></w:sectPrChange>'
    stated_portrait = '<w:pgSz w:w="12240" w:h="15840" w:orient="portrait"/>'
    cases = [
        ('redline-section-orientation-default', 'reproducer', False, PORTRAIT, LANDSCAPE, stated_portrait,
         "The revision turns the document's one section from portrait, which the original leaves to the default, to "
         "landscape; the archived properties state the portrait orientation reject restores",
         [section_values({'pgSz@orient': ['landscape', 'portrait']})] + endpoint_widths(('15840', '12240'), ('12240', '15840'))),
        ('redline-section-orientation-stated-control', 'control', False, stated_portrait, LANDSCAPE, stated_portrait,
         "The revision turns the document's one section from portrait, which the original states, to landscape",
         [section_values({'pgSz@orient': ['landscape', 'portrait']})] + endpoint_widths(('15840', '12240'), ('12240', '15840'))),
        ('redline-inline-section-orientation-default', 'reproducer', True, PORTRAIT, LANDSCAPE, stated_portrait,
         "The revision turns the first of two sections, which ends inside the body, from portrait left to the default "
         "to landscape; the archived properties state the portrait orientation reject restores",
         [section_values({'pgSz@orient': ['landscape', 'portrait']}, {})] + endpoint_widths(('15840', '12240'), ('12240', '15840'), 2)),
    ]
    for case_id, kind, split, original, revised, archive, description, assertions in cases:
        rev = Revisions()
        def changed(props):
            # The section that changes is the first of two in a split document, else the only one.
            return document(props, PORTRAIT + MARGINS, split=True) if split else document('', props)
        left = corpus.file(case_id, 'left', **changed(original + MARGINS))
        right = corpus.file(case_id, 'right', **changed(revised + MARGINS))
        authored = corpus.file(case_id, 'authored-redline', **changed(revised + MARGINS + archived(rev, archive + MARGINS)))
        corpus.add(case_id, 'revisions', kind, 'JSv4/Docxodus#1775', description, 'compare',
                   [dict(left, role='left'), dict(right, role='right')], {'accepted': right, 'rejected': left},
                   authored, assertions + [revision_bound(1), untracked(*FERRY_NOTES)])
    for control in (False, True):
        case_id = 'redline-section-title-page-off' + ('-stated-control' if control else '')
        rev = Revisions()
        off = '<w:titlePg w:val="0"/>'
        left = corpus.file(case_id, 'left', **document('', PORTRAIT + MARGINS + '<w:titlePg/>'))
        right = corpus.file(case_id, 'right', **document('', PORTRAIT + MARGINS + (off if control else '')))
        authored = corpus.file(case_id, 'authored-redline', **document(
            '', PORTRAIT + MARGINS + off + archived(rev, PORTRAIT + MARGINS + '<w:titlePg/>')))
        corpus.add(case_id, 'revisions', 'control' if control else 'reproducer', 'JSv4/Docxodus#1775',
                   'The revision turns off the title page of the final section'
                   + (', writing it off itself' if control else ' by leaving it out')
                   + '; the section states the title page off beside the archive that has it on', 'compare',
                   [dict(left, role='left'), dict(right, role='right')], {'accepted': right, 'rejected': left}, authored,
                   [section_values({'titlePg': ['off', 'on']})]
                   + [{'type': 'section-flags', 'version': 1, 'scope': scope, 'titlePg': flags}
                      for scope, flags in [('redline', [False]), ('accepted', [False]), ('rejected', [True])]]
                   + [revision_bound(1), untracked(*FERRY_NOTES)])
    narrow = '<w:pgSz w:w="12000" w:h="15840"/>'
    for control in (False, True):
        case_id = 'redline-section-page-width-runs' + ('-bold-control' if control else '')
        rev = Revisions()
        bold = t(FERRY_NOTES[0], '<w:b/>') if control else t(FERRY_NOTES[0])
        left = corpus.file(case_id, 'left', **document(PORTRAIT + MARGINS, PORTRAIT + MARGINS, split=True))
        right = corpus.file(case_id, 'right', **document(narrow + MARGINS, PORTRAIT + MARGINS, (bold,), split=True))
        run = (t(FERRY_NOTES[0], f'<w:b/><w:rPrChange {rev.attrs(AUTHOR)}><w:rPr/></w:rPrChange>') if control
               else t(FERRY_NOTES[0]))
        authored = corpus.file(case_id, 'authored-redline', **document(
            narrow + MARGINS + archived(rev, PORTRAIT + MARGINS), PORTRAIT + MARGINS, (run,), split=True))
        corpus.add(case_id, 'revisions', 'control' if control else 'reproducer', 'JSv4/Docxodus#1775',
                   'The revision narrows the page of a section that ends inside the body'
                   + (' and bolds the run of the paragraph that ends it; the redline records both' if control
                      else ', its only change; the redline records the section change alone'), 'compare',
                   [dict(left, role='left'), dict(right, role='right')], {'accepted': right, 'rejected': left}, authored,
                   [revision_bound(2 if control else 1), untracked(*FERRY_NOTES)]
                   + endpoint_widths(('12000', '15840'), ('12240', '15840'), 2))


def format_only_run_formatting(corpus):
    """The revision centres a paragraph and removes formatting from some of its runs; its text is unchanged.

    A correct redline gives each run that lost its formatting a `w:rPrChange` holding that run's own original
    properties, so reject restores them where they were. Docxodus #1784 found a comparison that located each
    run's original formatting by counting only `w:t` text: after a symbol (`w:sym`, one character) every later
    run read the run before it, a tab took the next text run's formatting, and a run inside a hyperlink was
    never marked. `redline-format-only-symbol`, `-tab` and `-hyperlink` are those three shapes;
    `redline-format-only-plain-control` has none of them. Every case opens with the same bookmark, and the tab
    case's tab is also underlined, a second reformatted run. Neither round trip reads character formatting, so
    `run-formatting` declares the bold and underline of the text spans of both endpoints."""
    sym = '<w:r><w:sym w:font="Symbol" w:char="F0B7"/></w:r>'
    bullet = '\uf0b7'
    def tab(props=''):
        return f'<w:r>{"<w:rPr>" + props + "</w:rPr>" if props else ""}<w:tab/></w:r>'
    def link(content):
        return f'<w:hyperlink w:anchor="Ferry">{content}</w:hyperlink>'
    mark = '<w:bookmarkStart w:id="7" w:name="Ferry"/><w:bookmarkEnd w:id="7"/>'
    # Each shape: the paragraph's runs given each formatting, the original's formatted spans, the plain text, the
    # number of reformatted runs, and the words that stay untracked.
    shapes = {
        'symbol': (lambda bold, under: mark + t('Lead ') + sym + t('bold', bold) + t(' plain tail'),
                   [['Lead ' + bullet, []], ['bold', ['b']], [' plain tail', []]], 'Lead ' + bullet + 'bold plain tail', 1,
                   ['Lead', 'bold', 'plain tail']),
        'tab': (lambda bold, under: mark + t('Lead') + tab(under) + t('bold', bold) + t(' plain tail'),
                [['Lead', []], ['\t', ['u=single']], ['bold', ['b']], [' plain tail', []]], 'Lead\tbold plain tail', 2,
                ['Lead', 'bold', 'plain tail']),
        'hyperlink': (lambda bold, under: mark + t('Lead ') + link(t('linked', bold)) + t(' plain tail'),
                      [['Lead ', []], ['linked', ['b']], [' plain tail', []]], 'Lead linked plain tail', 1,
                      ['Lead', 'linked', 'plain tail']),
        'plain-control': (lambda bold, under: mark + t('Lead ') + t('bold', bold) + t(' plain tail'),
                          [['Lead ', []], ['bold', ['b']], [' plain tail', []]], 'Lead bold plain tail', 1,
                          ['Lead', 'bold', 'plain tail']),
    }
    for shape, (runs, original_spans, text, changed, words) in shapes.items():
        case_id = 'redline-format-only-' + shape
        rev = Revisions()
        def archived(props):
            return f'<w:rPrChange {rev.attrs(AUTHOR)}><w:rPr>{props}</w:rPr></w:rPrChange>'
        left = corpus.file(case_id, 'left', body=p(runs('<w:b/>', '<w:u w:val="single"/>')))
        right = corpus.file(case_id, 'right', body=p(runs('', ''), props='<w:jc w:val="center"/>'))
        centred = f'<w:jc w:val="center"/><w:pPrChange {rev.attrs(AUTHOR)}><w:pPr/></w:pPrChange>'
        authored = corpus.file(case_id, 'authored-redline', body=p(
            runs(archived('<w:b/>'), archived('<w:u w:val="single"/>')), props=centred))
        control = shape == 'plain-control'
        formatting = lambda scope, spans: {'type': 'run-formatting', 'version': 1, 'scope': scope,
                                           'properties': ['b', 'u'], 'spans': spans}
        corpus.add(case_id, 'revisions', 'control' if control else 'reproducer', 'JSv4/Docxodus#1784',
                   'The revision centres a paragraph and removes the formatting of some of its runs'
                   + ('' if control else ', beside ' + {'symbol': 'a symbol before the bold run', 'tab': 'an underlined tab run',
                                                         'hyperlink': 'a bold run inside a hyperlink'}[shape])
                   + "; reject restores each run's own formatting", 'compare',
                   [dict(left, role='left'), dict(right, role='right')], {'accepted': right, 'rejected': left}, authored,
                   [formatting('rejected', original_spans), formatting('accepted', [[text, []]]),
                    revision_bound(1 + changed), untracked(*words)])


MARK_NOTES = ['The lighthouse keeper logs each passing hull at dusk.', 'Fog signals sound every thirty seconds.']


def paragraph_mark_formatting(corpus):
    """The revision changes a paragraph mark's own run properties (w:pPr/w:rPr) and nothing else about the paragraph.

    A paragraph mark's size sets an empty paragraph's height and the pilcrow's, so a correct redline records the
    change as a paragraph-mark `w:rPrChange` and reject restores the original mark. Docxodus #1794 found a
    comparison that paired paragraphs without their marks, so a mark-only change was left untracked. The
    reproducers grow a mark to 36pt (`w:sz w:val="72"`): on an empty paragraph between two lighthouse notes
    (`redline-mark-size-blank`), on three empty paragraphs at the top (`redline-mark-size-leading-blanks`) and on
    the second note itself (`redline-mark-size-text`). The control, `redline-mark-size-centred-control`, makes the
    same change on the empty paragraph and also centres it, so the paragraph's own properties change as well,
    which the comparison already records. Neither round trip reads paragraph marks, so `mark-formatting` declares
    every paragraph mark's size in both endpoints, and `revision-count` bounds each redline to its own records."""
    big = '<w:sz w:val="72"/>'
    def archived(rev):
        return f'<w:rPrChange {rev.attrs(AUTHOR)}><w:rPr/></w:rPrChange>'
    def paragraph(text, rpr='', ppr=''):
        props = ppr + (f'<w:rPr>{rpr}</w:rPr>' if rpr else '')
        return f'<w:p>{"<w:pPr>" + props + "</w:pPr>" if props else ""}{text}</w:p>'
    note0, note1 = t(MARK_NOTES[0]), t(MARK_NOTES[1])
    # Each case: the body for a given (blank-maker, text-maker), how many marks change, and their positions.
    cases = [
        ('redline-mark-size-blank', 'an empty paragraph between two notes',
         lambda blank, text: paragraph(note0) + blank() + paragraph(note1), [1]),
        ('redline-mark-size-leading-blanks', 'three empty paragraphs at the top of the document',
         lambda blank, text: blank() + blank() + blank() + paragraph(note0) + paragraph(note1), [0, 1, 2]),
        ('redline-mark-size-text', 'the second of two notes',
         lambda blank, text: paragraph(note0) + text(note1), [1]),
    ]
    formatting = lambda scope, marks: {'type': 'mark-formatting', 'version': 1, 'scope': scope, 'properties': ['sz'], 'marks': marks}
    for case_id, where, body, changed in cases:
        rev = Revisions()
        left = corpus.file(case_id, 'left', body=body(lambda: paragraph(''), lambda text: paragraph(text)))
        right = corpus.file(case_id, 'right', body=body(lambda: paragraph('', big), lambda text: paragraph(text, big)))
        # Each changed mark's record gets its own revision id.
        authored = corpus.file(case_id, 'authored-redline', body=body(lambda: paragraph('', big + archived(rev)),
                                                                      lambda text: paragraph(text, big + archived(rev))))
        total = len(changed) + (2 if case_id != 'redline-mark-size-text' else 1)
        corpus.add(case_id, 'revisions', 'reproducer', 'JSv4/Docxodus#1794',
                   f'The revision changes only the paragraph mark size of {where}; reject restores the original marks',
                   'compare', [dict(left, role='left'), dict(right, role='right')], {'accepted': right, 'rejected': left}, authored,
                   [formatting('rejected', [[] for _ in range(total)]),
                    formatting('accepted', [['sz=72'] if i in changed else [] for i in range(total)]),
                    revision_bound(len(changed)), untracked(*MARK_NOTES)])
    case_id = 'redline-mark-size-centred-control'
    rev = Revisions()
    centre = '<w:jc w:val="center"/>'
    left = corpus.file(case_id, 'left', body=paragraph(note0) + paragraph('') + paragraph(note1))
    right = corpus.file(case_id, 'right', body=paragraph(note0) + paragraph('', big, centre) + paragraph(note1))
    authored = corpus.file(case_id, 'authored-redline', body=paragraph(note0) + paragraph(
        '', big + archived(rev), centre) .replace('</w:pPr>', f'<w:pPrChange {rev.attrs(AUTHOR)}><w:pPr/></w:pPrChange></w:pPr>') + paragraph(note1))
    corpus.add(case_id, 'revisions', 'control', 'JSv4/Docxodus#1794',
               'The revision grows the mark of an empty paragraph between two notes to 36pt and also centres it; reject restores both',
               'compare', [dict(left, role='left'), dict(right, role='right')], {'accepted': right, 'rejected': left}, authored,
               [formatting('rejected', [[], [], []]), formatting('accepted', [[], ['sz=72'], []]),
                revision_bound(2), untracked(*MARK_NOTES)])


INDENT_NOTES = ['Tide tables are posted on the quay every Monday.', 'Pilot boats return to the inner mooring after dusk.']


def indented_copies(corpus):
    """The revision edits one word and is saved with indentation.

    Pretty-printing writers (`XDocument.Save`, lxml `pretty_print`) indent element-only content, and that
    whitespace has no meaning, so a correct redline records the one-word edit and nothing else. Docxodus #1793
    found the IR's hash keeping it. Docxodus 9704704e read three of this case's indented elements as changed: a
    field-result run whose properties hold only `w:noProof` (it deleted and reinserted the field's paragraph,
    rewritten as a complex field), the table properties and the section (a `w:tblPrChange` and a `w:sectPrChange`);
    an indented paragraph mark and cell properties are there for realism and changed nothing for it. In
    `redline-indented-copy` the revision changes "dusk" to "dawn" in a table cell and indents those property
    elements; the control,
    `redline-indented-copy-control`, makes the same edit without indentation. Both bound `revision-count` to the
    edit's deletion and insertion."""
    def document(n, cell_text):
        # n: the indentation between child elements ('' compact, '\n  ' indented)
        mark = f'<w:pPr><w:rPr>{n}<w:b/>{n}<w:sz w:val="24"/>{n}</w:rPr></w:pPr>'
        field = (f'<w:p><w:r><w:t xml:space="preserve">{INDENT_NOTES[0]} Page </w:t></w:r><w:fldSimple w:instr=" PAGE ">'
                 f'<w:r><w:rPr>{n}<w:noProof/>{n}</w:rPr><w:t>1</w:t></w:r></w:fldSimple></w:p>')
        cell = (f'<w:tbl><w:tblPr>{n}<w:tblW w:w="4680" w:type="dxa"/>{n}<w:tblBorders>{n}<w:top w:val="single" w:sz="4" w:space="0" w:color="444444"/>'
                f'{n}<w:bottom w:val="single" w:sz="4" w:space="0" w:color="444444"/>{n}</w:tblBorders>{n}</w:tblPr>'
                f'<w:tblGrid><w:gridCol w:w="4680"/></w:tblGrid><w:tr><w:tc><w:tcPr>{n}<w:tcW w:w="4680" w:type="dxa"/>{n}'
                f'<w:shd w:val="clear" w:color="auto" w:fill="EEEEEE"/>{n}</w:tcPr>' + p(cell_text) + '</w:tc></w:tr></w:tbl>')
        section = (f'<w:sectPr>{n}<w:pgSz w:w="12240" w:h="15840"/>{n}<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440"'
                   f' w:header="720" w:footer="720" w:gutter="0"/>{n}<w:cols w:num="2" w:equalWidth="0">{n}<w:col w:w="4000" w:space="720"/>'
                   f'{n}<w:col w:w="4000"/>{n}</w:cols>{n}</w:sectPr>')
        return dict(body=field + f'<w:p>{mark}' + t('Closing note.') + '</w:p>' + cell + p(), section=section)
    lead = 'Pilot boats return to the inner mooring after '
    for control in (False, True):
        case_id = 'redline-indented-copy' + ('-control' if control else '')
        rev = Revisions()
        left = corpus.file(case_id, 'left', **document('', t(lead + 'dusk.')))
        right = corpus.file(case_id, 'right', **document('' if control else '\n  ', t(lead + 'dawn.')))
        authored = corpus.file(case_id, 'authored-redline', **document('', t(lead) + rev.dele(t('dusk')) + rev.ins(t('dawn')) + t('.')))
        corpus.add(case_id, 'revisions', 'control' if control else 'reproducer', 'JSv4/Docxodus#1793',
                   'The revision changes one word in a table cell' + ('' if control else ' and indents its property elements')
                   + '; a correct redline records the edit and nothing else', 'compare',
                   [dict(left, role='left'), dict(right, role='right')], {'accepted': right, 'rejected': left}, authored,
                   [{'type': 'revision-count', 'version': 1, 'scope': 'redline', 'max': 2}, untracked(INDENT_NOTES[0], 'Closing note.')])


CELL_NOTES = ['Harbor pilots log the tide charts before noon.', 'Pilot boats return to the inner mooring after dusk.',
              'Ferry crews stow the gangway before casting off.', 'The harbor master posts the berth list at dawn.']


def cell_formatting(corpus):
    """The revision changes only the formatting of text inside a table cell; the cell's text is unchanged.

    A correct redline records the change inside its cell, as it would in a body paragraph, and reject restores the
    original formatting. Docxodus #1797 found a comparison whose table, row and cell checks compared only the
    cells' text, so a cell changed only in formatting was copied from the revision with no revision, and reject
    kept the new formatting. The two-by-two table of harbor notes sits between an opening and a closing paragraph.
    `redline-cell-bold` bolds the second cell's run; `redline-cell-mark-size` grows the mark of an empty paragraph
    at the end of that cell to 36pt (`w:sz w:val="72"`); `redline-cell-bold-beside-edit` also bolds the last
    cell's run and changes a word of the first cell, so the table is compared row by row and cell by cell. The
    controls make the same changes in a cell whose text also changes, which the comparison already compares:
    `redline-cell-bold-edit-control` bolds the second cell's run and changes a word of it, and
    `redline-cell-mark-size-edit-control` grows the empty paragraph's mark and changes a word of the same cell.
    Neither round trip reads character formatting or paragraph marks, so every case declares the spans of every
    supported run property with `run-formatting` and every paragraph mark's with `mark-formatting`, in both
    endpoints, and `revision-count` bounds each redline to its own records."""
    a, b, c, d = CELL_NOTES
    bold = '<w:b/>'
    big = '<w:sz w:val="72"/>'
    opening = CLOSING.replace('Closing', 'Opening')

    def document(cells, blank_mark=None):
        """`cells` holds the four cells' paragraph content; `blank_mark`, when given, ends the second cell with an
        empty paragraph carrying that mark (an empty string for an unformatted mark)."""
        second = p(cells[1]) + (p(mark=blank_mark) if blank_mark is not None else '')
        return dict(body=p(t(opening)) + table([[p(cells[0]), second], [p(cells[2]), p(cells[3])]]) + p(t(CLOSING)))

    every = sorted(RUN_TOGGLES | RUN_VALUED)
    runs = lambda scope, spans: {'type': 'run-formatting', 'version': 1, 'scope': scope, 'properties': every, 'spans': spans}
    marks = lambda scope, values: {'type': 'mark-formatting', 'version': 1, 'scope': scope, 'properties': every, 'marks': values}
    plain = [[opening + a + b + c + d + CLOSING, []]]
    unmarked = [marks('rejected', [[]] * 6), marks('accepted', [[]] * 6)]

    # redline-cell-bold: the second cell's run turns bold.
    case_id = 'redline-cell-bold'
    rev = Revisions()
    left = corpus.file(case_id, 'left', **document([t(a), t(b), t(c), t(d)]))
    right = corpus.file(case_id, 'right', **document([t(a), t(b, bold), t(c), t(d)]))
    authored = corpus.file(case_id, 'authored-redline', **document(
        [t(a), t(b, bold + f'<w:rPrChange {rev.attrs(AUTHOR)}><w:rPr/></w:rPrChange>'), t(c), t(d)]))
    corpus.add(case_id, 'revisions', 'reproducer', 'JSv4/Docxodus#1797',
               'The revision bolds the text of one table cell and changes nothing else; reject restores the plain text',
               'compare', [dict(left, role='left'), dict(right, role='right')], {'accepted': right, 'rejected': left}, authored,
               [runs('rejected', plain), runs('accepted', [[opening + a, []], [b, ['b']], [c + d + CLOSING, []]]), *unmarked,
                revision_bound(1), untracked(opening, a, b, c, d, CLOSING)])

    # redline-cell-mark-size and its control: the mark of an empty paragraph at the end of the second cell grows to
    # 36pt; in the control a word of that cell changes too.
    lead = b.removesuffix('dusk.')
    for control in (False, True):
        case_id = 'redline-cell-mark-size' + ('-edit-control' if control else '')
        rev = Revisions()
        cells = [t(a), t(b), t(c), t(d)]
        revised = [t(a), t(lead + 'dawn.'), t(c), t(d)] if control else cells
        authored_cells = [t(a), t(lead) + rev.dele(t('dusk')) + rev.ins(t('dawn')) + t('.'), t(c), t(d)] if control else cells
        left = corpus.file(case_id, 'left', **document(cells, blank_mark=''))
        right = corpus.file(case_id, 'right', **document(revised, blank_mark=big))
        authored = corpus.file(case_id, 'authored-redline', **document(
            authored_cells, blank_mark=big + f'<w:rPrChange {rev.attrs(AUTHOR)}><w:rPr/></w:rPrChange>'))
        corpus.add(case_id, 'revisions', 'control' if control else 'reproducer', 'JSv4/Docxodus#1797',
                   'The revision grows the mark of an empty paragraph in a table cell to 36pt'
                   + (' and changes a word of that cell, which a comparison already compares' if control else ' and changes nothing else')
                   + '; reject restores the original mark', 'compare', [dict(left, role='left'), dict(right, role='right')],
                   {'accepted': right, 'rejected': left}, authored,
                   [runs('rejected', plain), runs('accepted', [[opening + a + (lead + 'dawn.' if control else b) + c + d + CLOSING, []]]),
                    marks('rejected', [[]] * 7), marks('accepted', [[], [], [], ['sz=72'], [], [], []]),
                    revision_bound(3 if control else 1),
                    untracked(*((opening, a, lead, c, d, CLOSING) if control else (opening, a, b, c, d, CLOSING)))])

    # redline-cell-bold-beside-edit and its control: a word of the first cell (or, in the control, of the bolded
    # cell itself) changes as well.
    for control in (False, True):
        case_id = 'redline-cell-bold-edit-control' if control else 'redline-cell-bold-beside-edit'
        rev = Revisions()
        def archived():
            return bold + f'<w:rPrChange {rev.attrs(AUTHOR)}><w:rPr/></w:rPrChange>'
        if control:
            lead = b.removesuffix('dusk.')
            left_cells = [t(a), t(b), t(c), t(d)]
            right_cells = [t(a), t(lead + 'dawn.', bold), t(c), t(d)]
            authored_cells = [t(a), t(lead, archived()) + rev.dele(t('dusk')) + rev.ins(t('dawn', bold)) + t('.', archived()), t(c), t(d)]
            accepted = [[opening + a, []], [lead + 'dawn.', ['b']], [c + d + CLOSING, []]]
            texts, records = (opening, a, lead, c, d, CLOSING), 4
        else:
            lead = a.removesuffix('noon.')
            left_cells = [t(a), t(b), t(c), t(d)]
            right_cells = [t(lead + 'dawn.'), t(b, bold), t(c), t(d, bold)]
            authored_cells = [t(lead) + rev.dele(t('noon')) + rev.ins(t('dawn')) + t('.'), t(b, archived()), t(c), t(d, archived())]
            accepted = [[opening + lead + 'dawn.', []], [b, ['b']], [c, []], [d, ['b']], [CLOSING, []]]
            texts, records = (opening, lead, b, c, d, CLOSING), 4
        left = corpus.file(case_id, 'left', **document(left_cells))
        right = corpus.file(case_id, 'right', **document(right_cells))
        authored = corpus.file(case_id, 'authored-redline', **document(authored_cells))
        corpus.add(case_id, 'revisions', 'control' if control else 'reproducer', 'JSv4/Docxodus#1797',
                   ('The revision bolds a table cell\'s text and changes a word of that same cell, which a comparison '
                    'already compares; reject restores the plain text and the word' if control else
                    'The revision changes a word of a table\'s first cell and bolds the text of two other cells, one '
                    'in a row whose text is unchanged; reject restores the word and the plain text'),
                   'compare', [dict(left, role='left'), dict(right, role='right')], {'accepted': right, 'rejected': left}, authored,
                   [runs('rejected', plain), runs('accepted', accepted), *unmarked, revision_bound(records), untracked(*texts)])


STORY_NOTES = ['Keepers raise the storm cone above the signal tower when the glass falls.',
               'The night watch logs every passing lantern in the tower book.']


def untyped_story_references(corpus):
    """The revision changes a header or footer that the section references without `w:type`.

    The schema requires `w:type` (the SDK validator reports the original and the revision alike), and a reader
    that accepts such a reference reads it as the default story, as Docxodus does. Whatever the reader, a
    correct redline keeps one default reference in the section, bound to the part carrying the tracked story
    change, and adds no second one. Docxodus #1803 found a redline that kept the untyped reference and added a
    typed default one to the same part, so the section had two default references.
    `redline-untyped-header-changed` and `redline-untyped-footer-changed` add a word to the story; the controls,
    `redline-typed-header-changed-control` and `redline-typed-footer-changed-control`, make the same change through
    a typed reference. `section-stories`
    reads each section's single default reference (an absent type counts as default, and two of one kind fail)
    and the story text it reaches in the raw redline."""
    for story, typed in (('header', False), ('footer', False), ('header', True), ('footer', True)):
        case_id = f'redline-{"typed" if typed else "untyped"}-{story}-changed' + ('-control' if typed else '')
        element, root = ('headerReference', 'hdr') if story == 'header' else ('footerReference', 'ftr')
        type_attribute = ' w:type="default"' if typed else ''
        def document(content):
            reference = f'<w:{element}{type_attribute} r:id="rStory"/>'
            return dict(body=''.join(p(t(text)) for text in STORY_NOTES), section=SECTION.format(refs=reference),
                        relations_extra=[('rStory', story, f'{story}1.xml')],
                        content_types_extra=f'<Override PartName="/word/{story}1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.{story}+xml"/>',
                        extra_parts={f'word/{story}1.xml': f'<w:{root} {NAMESPACES}>{content}</w:{root}>'})
        rev = Revisions()
        label = 'Tower ledger'
        left = corpus.file(case_id, 'left', **document(p(t(label))))
        right = corpus.file(case_id, 'right', **document(p(t(label + ' revised'))))
        authored = corpus.file(case_id, 'authored-redline', **document(p(t(label) + rev.ins(t(' revised')))))
        corpus.add(case_id, 'revisions', 'control' if typed else 'reproducer', 'JSv4/Docxodus#1803',
                   f'The revision adds a word to the {story} the only section references '
                   + ('with w:type="default"' if typed else 'without w:type')
                   + f'; the redline keeps one default {story} reference, bound to the tracked change', 'compare',
                   [dict(left, role='left'), dict(right, role='right')], {'accepted': right, 'rejected': left}, authored,
                   [{'type': 'section-stories', 'version': 1, 'scope': 'redline', 'story': story, 'kind': 'default',
                     'values': [label + ' revised']}, revision_bound(1), untracked(*STORY_NOTES)])


# The authored redlines' revision-record counts: a redline with more records fails. redline-control-removed's count
# includes the four custom-XML range markers around the deleted control, which the bench's resolver does not need
# (it drops an emptied control either way), so a redline without them has four records to spare.
BOUNDS = {'redline-control-removed': 14, 'redline-plain-rows-removed-control': 10,
          'redline-removed-break-inherited-header': 5, 'redline-removed-break-inherited-footer': 4,
          'redline-removed-break-named-header-control': 5, 'redline-removed-break-deleted-paragraph-control': 3}
DEPOT_ROWS = [('Depot', 'Platform one'), ('Signal', 'Lamp two'), ('Siding', 'Buffer three')]
DEPOT_WIDTHS = (4680, 4680)


def depot_row(cells, row_props=''):
    """One table row; a cell is a (label, text) pair's paragraph content, or literal `w:sdt` XML holding a cell."""
    def cell(content):
        return content if content.startswith('<w:sdt>') else (
            f'<w:tc><w:tcPr><w:tcW w:w="{DEPOT_WIDTHS[0]}" w:type="dxa"/></w:tcPr>{p(content)}</w:tc>')
    return '<w:tr>' + (f'<w:trPr>{row_props}</w:trPr>' if row_props else '') + ''.join(cell(c) for c in cells) + '</w:tr>'


def depot_cell_control(content, identifier):
    return sdt(f'<w:tc><w:tcPr><w:tcW w:w="{DEPOT_WIDTHS[1]}" w:type="dxa"/></w:tcPr>{p(content)}</w:tc>', 'Lamp', identifier)


def depot_document(children):
    """A two-column table of depot notes whose children (rows, and content controls holding rows) are literal XML,
    and a closing paragraph after it."""
    grid = ''.join(f'<w:gridCol w:w="{x}"/>' for x in DEPOT_WIDTHS)
    borders = ''.join(f'<w:{s} w:val="single" w:sz="4" w:space="0" w:color="444444"/>' for s in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'))
    return dict(body=f'<w:tbl><w:tblPr><w:tblW w:w="{sum(DEPOT_WIDTHS)}" w:type="dxa"/><w:tblBorders>{borders}</w:tblBorders>'
                     f'<w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid>{grid}</w:tblGrid>{"".join(children)}</w:tbl>' + p(t(CLOSING)))


def depot_state(rows):
    """The table-state v3 declaration of the depot table: `rows` holds each row's control (or None) and its cells'
    controls (or None)."""
    return {'grid': list(DEPOT_WIDTHS), 'rows': [
        {'before': 0, 'after': 0, 'height': None, 'control': row_control,
         'cells': [{'span': 1, 'width': DEPOT_WIDTHS[0], 'type': 'dxa', 'fill': None, 'control': c} for c in cells]}
        for row_control, cells in rows]}


def content_control_rows(corpus):
    """A table row or cell that a content control delivers, as a repeating section writes it.

    A correct redline writes such a row (`w:tbl/w:sdt/w:tr`) or cell (`w:tr/w:sdt/w:tc`) once, inside its control,
    with its edits tracked; a control only one document has is marked as inserted or deleted with paired custom-XML
    ranges, as Docxodus marks a whole block-level control, so the view without it drops the control with its rows
    (the bench's own resolver drops an emptied control either way, so it does not measure the markers). Docxodus
    #1804 found a redline that copied the revision's table-level control, rows and all, ahead of the table's rows and then
    wrote those rows again without it; that dropped a removed control on reject; that redlined the whole table as a
    deletion and an insertion when a row held a cell in a control; and that left a formatting change in such a table
    untracked. The table holds depot notes: `Depot`/`Platform one`, then `Signal`/`Lamp two`, with `Siding`/`Buffer
    three` in two cases. Each reproducer has a control that is the same case with no content control:
    `redline-control-row-beside-edit` adds a word to the first row while the second sits in a control;
    `redline-control-removed` removes a control holding the second and third rows; `redline-control-cell-same-row`
    adds a word to the second row's first cell while its second cell sits in a control; `redline-control-row-bold`
    bolds the text of the second row's second cell, in a control, and changes nothing else; `redline-control-cell-bold`
    bolds the same text where only that cell sits in a row-level control, and shares the row-bold control.
    `table-state` v3 reads rows through table-level controls and names each row's and cell's control, since the markup view looks through
    them; `revision-count` bounds each redline to its own records."""
    every = sorted(RUN_TOGGLES | RUN_VALUED)
    runs = lambda scope, spans: {'type': 'run-formatting', 'version': 1, 'scope': scope, 'properties': every, 'spans': spans}
    def states(accepted, rejected):
        return [{'type': 'table-state', 'version': 3, 'scope': 'accepted', 'state': depot_state(accepted)},
                {'type': 'table-state', 'version': 3, 'scope': 'rejected', 'state': depot_state(rejected)}]
    (label1, text1), (label2, text2), (label3, text3) = DEPOT_ROWS
    for controlled in (True, False):
        row_id, cell_id = (4201, 4202) if controlled else (None, None)
        wrap = (lambda rows: sdt(''.join(rows), 'Signals', row_id)) if controlled else (lambda rows: ''.join(rows))
        rc = str(row_id) if controlled else None
        cc = str(cell_id) if controlled else None
        suffix = '' if controlled else '-control'
        kind = 'reproducer' if controlled else 'control'
        where = ' in a content control' if controlled else ' with no content control'

        # A word added to the first row beside a second row in a control.
        case_id = 'redline-control-row-beside-edit' if controlled else 'redline-plain-row-beside-edit-control'
        rev = Revisions()
        left = corpus.file(case_id, 'left', **depot_document([depot_row([t(label1), t(text1)]), wrap([depot_row([t(label2), t(text2)])])]))
        right = corpus.file(case_id, 'right', **depot_document([depot_row([t(label1), t(text1 + ' north')]), wrap([depot_row([t(label2), t(text2)])])]))
        authored = corpus.file(case_id, 'authored-redline', **depot_document(
            [depot_row([t(label1), t(text1) + rev.ins(t(' north'))]), wrap([depot_row([t(label2), t(text2)])])]))
        corpus.add(case_id, 'revisions', kind, 'JSv4/Docxodus#1804',
                   f'The revision adds a word to a table\'s first row; the second row sits{where}. The redline writes each row once',
                   'compare', [dict(left, role='left'), dict(right, role='right')], {'accepted': right, 'rejected': left}, authored,
                   states([(None, [None, None]), (rc, [None, None])], [(None, [None, None]), (rc, [None, None])])
                   + [revision_bound(1), untracked(label1, text1, label2, text2, CLOSING)])

        # A control holding the second and third rows removed with its rows.
        case_id = 'redline-control-removed' if controlled else 'redline-plain-rows-removed-control'
        rev = Revisions()
        kept = [depot_row([t(label1), t(text1)])]
        removed = [depot_row([t(label2), t(text2)]), depot_row([t(label3), t(text3)])]
        def deleted_row(label, text):
            cells = ''.join(f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/></w:tcPr>{p(rev.dele(t(x)), mark=rev.mark("del"))}</w:tc>'
                            for width, x in zip(DEPOT_WIDTHS, (label, text)))
            return f'<w:tr><w:trPr>{rev.mark("del")}</w:trPr>{cells}</w:tr>'
        deleted = deleted_row(label2, text2) + deleted_row(label3, text3)
        if controlled:
            start, end = rev.attrs(AUTHOR), rev.attrs(AUTHOR)
            start_id, end_id = start.split('"')[1], end.split('"')[1]
            envelope = (f'<w:customXmlDelRangeStart {start}/>' + sdt(f'<w:customXmlDelRangeEnd w:id="{start_id}"/>' + deleted
                        + f'<w:customXmlDelRangeStart {end}/>', 'Signals', row_id) + f'<w:customXmlDelRangeEnd w:id="{end_id}"/>')
        else:
            envelope = deleted
        left = corpus.file(case_id, 'left', **depot_document(kept + [wrap(removed)]))
        right = corpus.file(case_id, 'right', **depot_document(kept))
        authored = corpus.file(case_id, 'authored-redline', **depot_document(kept + [envelope]))
        corpus.add(case_id, 'revisions', kind, 'JSv4/Docxodus#1804',
                   f'The revision removes a table\'s second and third rows, which sit{where}. Reject restores them' + (' in their control' if controlled else ''),
                   'compare', [dict(left, role='left'), dict(right, role='right')], {'accepted': right, 'rejected': left}, authored,
                   states([(None, [None, None])], [(None, [None, None]), (rc, [None, None]), (rc, [None, None])])
                   + [revision_bound(BOUNDS[case_id]), untracked(label1, text1, CLOSING)])

        # A word added to the second row's first cell, whose second cell sits in a control.
        case_id = 'redline-control-cell-same-row' if controlled else 'redline-plain-cell-same-row-control'
        rev = Revisions()
        second = (lambda: depot_cell_control(t(text2), cell_id)) if controlled else (lambda: t(text2))
        left = corpus.file(case_id, 'left', **depot_document([depot_row([t(label1), t(text1)]), depot_row([t(label2), second()])]))
        right = corpus.file(case_id, 'right', **depot_document([depot_row([t(label1), t(text1)]), depot_row([t(label2 + ' box'), second()])]))
        authored = corpus.file(case_id, 'authored-redline', **depot_document(
            [depot_row([t(label1), t(text1)]), depot_row([t(label2) + rev.ins(t(' box')), second()])]))
        corpus.add(case_id, 'revisions', kind, 'JSv4/Docxodus#1804',
                   f'The revision adds a word to the first cell of a row whose second cell sits{where}. The redline tracks the word in its cell, '
                   'not the whole table', 'compare', [dict(left, role='left'), dict(right, role='right')],
                   {'accepted': right, 'rejected': left}, authored,
                   states([(None, [None, None]), (None, [None, cc])], [(None, [None, None]), (None, [None, cc])])
                   + [revision_bound(1), untracked(label1, text1, label2, text2, CLOSING)])

        if controlled:
            # A cell held by a row-level control turns bold; its control is redline-plain-row-bold-control, the same
            # table with no content control.
            case_id = 'redline-control-cell-bold'
            rev = Revisions()
            first = depot_row([t(label1), t(text1)])
            left = corpus.file(case_id, 'left', **depot_document([first, depot_row([t(label2), depot_cell_control(t(text2), cell_id)])]))
            right = corpus.file(case_id, 'right', **depot_document([first, depot_row([t(label2), depot_cell_control(t(text2, '<w:b/>'), cell_id)])]))
            authored = corpus.file(case_id, 'authored-redline', **depot_document([first, depot_row([t(label2), depot_cell_control(
                t(text2, f'<w:b/><w:rPrChange {rev.attrs(AUTHOR)}><w:rPr/></w:rPrChange>'), cell_id)])]))
            corpus.add(case_id, 'revisions', 'reproducer', 'JSv4/Docxodus#1804',
                       'The revision bolds the text of a table cell that sits in a row-level content control and changes nothing else; '
                       'reject restores the plain text', 'compare', [dict(left, role='left'), dict(right, role='right')],
                       {'accepted': right, 'rejected': left}, authored,
                       states([(None, [None, None]), (None, [None, cc])], [(None, [None, None]), (None, [None, cc])])
                       + [runs('rejected', [[label1 + text1 + label2 + text2 + CLOSING, []]]),
                          runs('accepted', [[label1 + text1 + label2, []], [text2, ['b']], [CLOSING, []]]),
                          revision_bound(1), untracked(label1, text1, label2, text2, CLOSING)])

        # The second row's second cell, in a control, turns bold; nothing else changes.
        case_id = 'redline-control-row-bold' if controlled else 'redline-plain-row-bold-control'
        rev = Revisions()
        first = depot_row([t(label1), t(text1)])
        left = corpus.file(case_id, 'left', **depot_document([first, wrap([depot_row([t(label2), t(text2)])])]))
        right = corpus.file(case_id, 'right', **depot_document([first, wrap([depot_row([t(label2), t(text2, '<w:b/>')])])]))
        authored = corpus.file(case_id, 'authored-redline', **depot_document(
            [first, wrap([depot_row([t(label2), t(text2, f'<w:b/><w:rPrChange {rev.attrs(AUTHOR)}><w:rPr/></w:rPrChange>')])])]))
        corpus.add(case_id, 'revisions', kind, 'JSv4/Docxodus#1804',
                   f'The revision bolds the text of a table cell in a row that sits{where} and changes nothing else; reject restores the plain text',
                   'compare', [dict(left, role='left'), dict(right, role='right')], {'accepted': right, 'rejected': left}, authored,
                   states([(None, [None, None]), (rc, [None, None])], [(None, [None, None]), (rc, [None, None])])
                   + [runs('rejected', [[label1 + text1 + label2 + text2 + CLOSING, []]]),
                      runs('accepted', [[label1 + text1 + label2, []], [text2, ['b']], [CLOSING, []]]),
                      revision_bound(1), untracked(label1, text1, label2, text2, CLOSING)])


DEPOT_NOTES = ['The night train leaves the depot after the signal check.',
               'Porters load the mail vans before the last whistle.']


def depot_sections(story, refs, kind, body):
    """A document whose body paragraphs are the literal `body` and whose one header or footer part, `rStory`, holds
    `story`. `refs[-1]` says whether the final section break references it; an inline break in `body` names it
    itself."""
    element, root = ('headerReference', 'hdr') if kind == 'header' else ('footerReference', 'ftr')
    ref = f'<w:{element} w:type="default" r:id="rStory"/>'
    return dict(relations_extra=[('rStory', kind, f'{kind}1.xml')],
                content_types_extra=f'<Override PartName="/word/{kind}1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.{kind}+xml"/>',
                extra_parts={f'word/{kind}1.xml': f'<w:{root} {NAMESPACES}>{story}</w:{root}>'},
                body=body, section=SECTION.format(refs=ref if refs[-1] else ''))


def removed_section_breaks(corpus):
    """The revision removes the section break of a paragraph both documents keep.

    A section with no reference of its own for a header or footer shows the story of the section before it, as Word
    writes a section linked to the previous one. In the original the first paragraph's break names the story and the
    last section inherits it; the revision has one section, naming the story. A correct redline draws the paragraph as
    the original's copy, with its break, deleted and the revision's copy inserted, and keeps a reference in every
    section, since references cannot be tracked: the original's last section names the story itself, so its rejected
    expectation is the original with that reference written out. Docxodus #1805 found a redline that kept the
    original's last section break, which names no story, so accepting, which removes the first paragraph's break,
    left the document with no header or footer at all. `redline-removed-break-inherited-header` also adds a word to
    the header; `redline-removed-break-inherited-footer` leaves the footer unchanged. The controls:
    `redline-removed-break-named-header-control`, whose original names the header in both sections, and
    `redline-removed-break-deleted-paragraph-control`, whose revision deletes the paragraph holding the break."""
    first, second = DEPOT_NOTES
    label = 'Depot timetable'
    for case_id, kind, story, changed, named, deleted_paragraph in (
            ('redline-removed-break-inherited-header', 'reproducer', 'header', True, False, False),
            ('redline-removed-break-inherited-footer', 'reproducer', 'footer', False, False, False),
            ('redline-removed-break-named-header-control', 'control', 'header', True, True, False),
            ('redline-removed-break-deleted-paragraph-control', 'control', 'header', True, False, True)):
        rev = Revisions()
        element = 'headerReference' if story == 'header' else 'footerReference'
        ref = f'<w:{element} w:type="default" r:id="rStory"/>'
        inline = SECTION.format(refs=ref)
        revised_story = p(t(label + (', winter' if changed else '')))
        original = [p(t(first), props=inline), p(t(second))]
        left = corpus.file(case_id, 'left', **depot_sections(p(t(label)), [True, named], story, ''.join(original)))
        revised = [p(t(second))] if deleted_paragraph else [p(t(first)), p(t(second))]
        right = corpus.file(case_id, 'right', **depot_sections(revised_story, [True], story, ''.join(revised)))
        rejected = left if named else corpus.file(case_id, 'rejected', **depot_sections(p(t(label)), [True, True], story, ''.join(original)))
        deleted_copy = f'<w:p><w:pPr><w:rPr>{rev.mark("del")}</w:rPr>{inline}</w:pPr>{rev.dele(t(first))}</w:p>'
        inserted_copy = '' if deleted_paragraph else p(rev.ins(t(first)), mark=rev.mark('ins'))
        redline_story = p(t(label) + rev.ins(t(', winter'))) if changed else p(t(label))
        authored = corpus.file(case_id, 'authored-redline', **depot_sections(
            redline_story, [True, True], story, deleted_copy + inserted_copy + p(t(second))))
        corpus.add(case_id, 'revisions', kind, 'JSv4/Docxodus#1805',
                   ('The revision deletes the paragraph whose section break names the ' if deleted_paragraph else
                    'The revision removes the section break of a kept paragraph, which names the ') + story
                   + (' the original\'s last section names too' if named else ' the last section inherits')
                   + (', and adds a word to it' if changed else '') + '; accept and reject each show their document\'s ' + story,
                   'compare', [dict(left, role='left'), dict(right, role='right')], {'accepted': right, 'rejected': rejected}, authored,
                   [{'type': 'section-stories', 'version': 1, 'scope': 'redline', 'story': story, 'kind': 'default',
                     'values': [label + (', winter' if changed else '')] * 2},
                    revision_bound(BOUNDS[case_id]), untracked(second)])

def numbered_entries(corpus):
    entries = ['Chalk outlines the roof.', 'Copper covers the sill.', 'Slate protects the wall.',
               'Glass encloses the porch.', 'Oak supports the floor.']
    extra = 'Felt cushions the bracket.'
    def document(items):
        return ''.join(p(t(f'R{i}')) + p(t(entry)) for i, entry in enumerate(items, 1))
    for mode in ('insert', 'remove', 'append-control'):
        rev = Revisions()
        remove = mode == 'remove'
        append = mode == 'append-control'
        longer = entries + [extra] if append else entries[:1] + [extra] + entries[1:]
        original, revised = (longer, entries) if remove else (entries, longer)
        edit = rev.dele if remove else rev.ins
        mark = 'del' if remove else 'ins'
        def whole(text):
            return p(edit(t(text)), mark=rev.mark(mark))
        pairs = []
        if append:
            markup = document(entries) + whole('R6') + whole(extra)
        else:
            markup = p(t('R1')) + p(t(entries[0])) + p(t('R2')) + whole(extra) + whole('R3') + p(t(entries[1]))
            for i, entry in enumerate(entries[2:], 3):
                old, new = (f'R{i+1}', f'R{i}') if remove else (f'R{i}', f'R{i+1}')
                pairs.append([old, new])
                markup += p(rev.dele(t(old)) + rev.ins(t(new))) + p(t(entry))
        corpus.compare('redline-numbered-entry-' + mode, 'revisions', 'control' if append else 'reproducer',
                       'JSv4/Docxodus#1817', 'A numbered roof inventory with one entry ' + mode,
                       dict(body=document(original)), dict(body=document(revised)), dict(body=markup),
                       [untracked(*entries), {'type': 'renumbered-labels', 'version': 1, 'scope': 'redline',
                                             'pairs': pairs}])
        if not append:
            corpus.cases[-1]['minimumAnchorWordCount'] = 2


def cached_reference_results(corpus):
    """A reference's cached result changes in the middle of a sentence (Docxodus #1844).

    The desktop word processor (build 16.0.20326) tracks only the old and new result, in every form below,
    and writes a simple field back in complex form: begin, instruction, separator, the tracked result, end.
    LibreOffice 25.8.7.3 also exports a simple field in complex form. The expected documents of a simple field
    therefore hold it in complex form, as either application resolves it; the complex and literal cases resolve
    to their own inputs.
    """
    lead, tail = 'Record the survey at point ', ' before leaving the ridge.'
    target = p(bookmark(True, 1, 'RidgeMarker') + t('Survey checkpoint') + bookmark(False, 1))
    instruction = ' REF RidgeMarker '
    def complex_ref(result_runs, lock):
        runs = field(instruction, result_runs)
        return runs.replace('w:fldCharType="begin"/>', 'w:fldCharType="begin" w:fldLock="1"/>', 1) if lock else runs
    def simple_ref(value, lock):
        return f'<w:fldSimple w:instr="{instruction}"' + (' w:fldLock="1"' if lock else '') + f'>{t(value)}</w:fldSimple>'
    def body(middle):
        return p(t(lead) + middle + t(tail)) + target + p(t(CLOSING))
    for shape, kind, description in (
            ('simple', 'reproducer', 'A simple REF field between two phrases changes its cached result from 16.4 to 21.8'),
            ('simple-locked', 'reproducer', 'A locked simple REF field between two phrases changes its cached result'),
            ('complex-control', 'control', 'The same REF field in complex form changes its cached result'),
            ('literal-control', 'control', 'The same characters as literal text change')):
        lock = shape == 'simple-locked'
        rev = Revisions()
        tracked = rev.dele(t('16.4')) + rev.ins(t('21.8'))
        if shape == 'literal-control':
            left, right, redline = t('16.4'), t('21.8'), tracked
        elif shape == 'complex-control':
            left, right, redline = complex_ref(t('16.4'), False), complex_ref(t('21.8'), False), complex_ref(tracked, False)
        else:
            left, right, redline = simple_ref('16.4', lock), simple_ref('21.8', lock), complex_ref(tracked, lock)
        case_id = 'redline-reference-result-' + shape
        assertions = [untracked(lead, tail, 'Survey checkpoint', CLOSING), revision_bound(2)]
        if shape.startswith('simple'):
            a = corpus.file(case_id, 'left', body=body(left))
            b = corpus.file(case_id, 'right', body=body(right))
            accepted = corpus.file(case_id, 'accepted', body=body(complex_ref(t('21.8'), lock)))
            rejected = corpus.file(case_id, 'rejected', body=body(complex_ref(t('16.4'), lock)))
            authored = corpus.file(case_id, 'authored-redline', body=body(redline))
            corpus.add(case_id, 'fields', kind, 'JSv4/Docxodus#1844', description, 'compare',
                       [dict(a, role='left'), dict(b, role='right')], {'accepted': accepted, 'rejected': rejected},
                       authored, assertions)
        else:
            corpus.compare(case_id, 'fields', kind, 'JSv4/Docxodus#1844', description,
                           {'body': body(left)}, {'body': body(right)}, {'body': body(redline)}, assertions)


def labelled_entries_with_edit(corpus):
    """An entry is edited after a labelled entry is added or removed (Docxodus #1892).

    Each entry is a short label paragraph followed by its sentence, and the labels number the entries by position.
    With the anchor minimum at two words, adding or removing an entry and also editing a later entry's sentence put
    the edited sentence out as a deleted and an inserted paragraph (or a moved one), and showed renumbered labels as
    moved. A correct redline renumbers each later label in place and tracks only the changed words; accept-all and
    reject-all hold either way, so `renumbered-labels` and `untracked-text` carry the requirement. The control makes
    the same edit with no entry added or removed."""
    entries = ['Prune the apple rows before the buds swell.', 'Stake the young pear trees against the wind.',
               'Net the cherry branches when the fruit colours.', 'Mulch the plum beds with clean straw each autumn.',
               'Graft the quince scions onto hardy stock.', 'Rake the fallen leaves from the cider press yard.']
    added = 'Lime the soil under the walnut trees in spring.'
    head, old_words, new_words, tail = 'Mulch the plum beds with ', 'clean straw', 'chipped bark', ' each autumn.'
    edited = head + new_words + tail

    def label(style, number):
        return f'K{number}' if style == 'k' else f'{number}.'

    def document(items, style):
        return ''.join(p(t(label(style, i))) + p(t(entry)) for i, entry in enumerate(items, 1))

    for name, kind, style, description in (
            ('removed-edit', 'reproducer', 'k', 'the second of six entries is removed and the fourth entry\'s sentence is edited'),
            ('added-edit', 'reproducer', 'k', 'an entry is added after the second of six and the fourth entry\'s sentence is edited'),
            ('pair-removed-edit', 'reproducer', 'dot', 'the second and third of six entries are removed and the fourth entry\'s sentence is edited'),
            ('edit-control', 'control', 'k', 'only the fourth entry\'s sentence is edited; no entry is added or removed')):
        rev = Revisions()
        revised = entries[:3] + [edited] + entries[4:]
        removed = {'removed-edit': [1], 'pair-removed-edit': [1, 2]}.get(name, [])
        inserted_at = 2 if name == 'added-edit' else None
        if removed:
            revised = [entry for i, entry in enumerate(revised) if i not in removed]
        elif inserted_at is not None:
            revised = revised[:inserted_at] + [added] + revised[inserted_at:]

        def whole(text, mode):
            return p((rev.dele if mode == 'del' else rev.ins)(t(text)), mark=rev.mark(mode))

        def renumbered(old, new):
            if style == 'dot':
                return p(rev.dele(t(str(old))) + rev.ins(t(str(new))) + t('.'))
            return p(rev.dele(t(label(style, old))) + rev.ins(t(label(style, new))))

        # The label of the first entry removed, or of the entry the new one follows, stays. A removed entry takes
        # its sentence and the next label with it; an added entry brings its sentence and the label after it.
        # Every later label changes its number in place.
        markup, pairs = '', []
        shift = 1 if inserted_at is not None else -len(removed)
        for i, entry in enumerate(entries):
            number = i + 1
            if i - 1 not in removed:
                if (inserted_at is not None and i > inserted_at) or (removed and i > max(removed)):
                    markup += renumbered(number, number + shift)
                    pairs.append([label(style, number), label(style, number + shift)])
                else:
                    markup += p(t(label(style, number)))
            if i == inserted_at:
                markup += whole(added, 'ins') + whole(label(style, number + 1), 'ins')
            if i in removed:
                markup += whole(entry, 'del') + whole(label(style, number + 1), 'del')
            elif i == 3:
                markup += p(t(head) + rev.dele(t(old_words)) + rev.ins(t(new_words)) + t(tail))
                pairs.append([entry, edited])
            else:
                markup += p(t(entry))
        unchanged = [entry for i, entry in enumerate(entries) if i != 3 and i not in removed]
        corpus.compare('redline-labelled-entry-' + name, 'revisions', kind, 'JSv4/Docxodus#1892',
                       'An orchard schedule of labelled entries: ' + description,
                       dict(body=document(entries, style)), dict(body=document(revised, style)), dict(body=markup),
                       [untracked(*unchanged, head, tail),
                        {'type': 'renumbered-labels', 'version': 1, 'scope': 'redline', 'pairs': pairs}])
        corpus.cases[-1]['minimumAnchorWordCount'] = 2


def field_edge_edits(corpus):
    """Public span edits at a complex field's edges and over its whole text (Docxodus #1886).

    Text inserted where a field begins went after the field when its begin character shared a run with the text
    before it, and text inserted where a field ends went to the end of the next run when its end character shared a
    run with the text after it; `spanEdit` v3 makes these zero-length insertions. Deleting all of a field's text left
    an empty field (its characters and instruction), which shows its result again at the next update; the whole field
    should go. Each reproducer has a control: the same insertion beside a field whose characters have runs of their
    own, or a deletion of part of the field's text, which keeps the field."""
    issue = 'JSv4/Docxodus#1886'
    target = p(bookmark(True, 1, 'Berth') + t('Pier Nine') + bookmark(False, 1))
    lead, tail, shown = 'Moor at ', ' before dusk.', 'Pier Nine'
    begin, end = '<w:r><w:fldChar w:fldCharType="begin"/></w:r>', '<w:r><w:fldChar w:fldCharType="end"/></w:r>'

    def ref(result):
        return field(' REF Berth ', result)

    def body(content):
        return target + p(content) + p(t(CLOSING))

    apart = t(lead) + ref(t(shown)) + t(tail)
    shared = {'before': f'<w:r><w:t xml:space="preserve">{lead}</w:t><w:fldChar w:fldCharType="begin"/></w:r>'
                        + ref(t(shown))[len(begin):] + t(tail),
              'after': t(lead) + ref(t(shown))[:-len(end)]
                       + f'<w:r><w:fldChar w:fldCharType="end"/><w:t xml:space="preserve">{tail}</w:t></w:r>'}
    for side, tracked, start, typed in (('before', False, len(lead), 'berth '), ('after', True, len(lead + shown), ',')):
        for kind, source_content in (('reproducer', shared[side]), ('control', apart)):
            rev = Revisions()
            case_id = f'redline-field-edge-insert-{side}' + ('-shared' if kind == 'reproducer' else '-control')
            if side == 'before':
                accepted_content = t(lead + typed) + ref(t(shown)) + t(tail)
                recorded = t(lead) + (rev.ins(t(typed)) if tracked else t(typed)) + ref(t(shown)) + t(tail)
            else:
                accepted_content = t(lead) + ref(t(shown)) + t(typed + tail)
                recorded = t(lead) + ref(t(shown)) + (rev.ins(t(typed)) if tracked else t(typed)) + t(tail)
            source = corpus.file(case_id, 'source', body=body(source_content))
            accepted = corpus.file(case_id, 'accepted', body=body(accepted_content))
            rejected = source if tracked else accepted
            authored = corpus.file(case_id, 'authored-redline', body=body(recorded))
            where = 'begins' if side == 'before' else 'ends'
            corpus.add(case_id, 'fields', kind, issue,
                       ('Tracked t' if tracked else 'T') + f'ext inserted where a REF field {where}, '
                       + (f'whose {"begin" if side == "before" else "end"} character shares a run with the text '
                          + ('before' if side == 'before' else 'after') + ' it' if kind == 'reproducer'
                          else 'whose field characters have runs of their own'),
                       'replace-span', [dict(source, role='source')], {'accepted': accepted, 'rejected': rejected}, authored,
                       [untracked(CLOSING)])
            corpus.cases[-1]['spanEdit'] = {'version': 3, 'tracked': tracked, 'paragraphIndex': 1,
                                            'start': start, 'length': 0, 'replacement': typed}
    for tracked in (False, True):
        for kind, length in (('reproducer', len(shown)), ('control', len('Nine'))):
            rev = Revisions()
            whole = kind == 'reproducer'
            case_id = 'redline-field-' + ('whole' if whole else 'part') + '-delete' + ('-tracked' if tracked else '') \
                + ('' if whole else '-control')
            start = len(lead) + (0 if whole else len(shown) - length)
            kept = shown[:len(shown) - length]
            accepted_content = t(lead) + t(tail) if whole else t(lead) + ref(t(kept)) + t(tail)
            if not tracked:
                recorded = accepted_content
            elif whole:
                recorded = t(lead) + rev.dele(ref(t(shown))) + t(tail)
            else:
                recorded = t(lead) + ref(t(kept) + rev.dele(t(shown[len(kept):]))) + t(tail)
            source = corpus.file(case_id, 'source', body=body(apart))
            accepted = corpus.file(case_id, 'accepted', body=body(accepted_content))
            rejected = source if tracked else accepted
            authored = corpus.file(case_id, 'authored-redline', body=body(recorded))
            corpus.add(case_id, 'fields', kind, issue,
                       ('A tracked' if tracked else 'An') + ' edit deletes '
                       + ('all of a REF field\'s text, which takes the whole field' if whole
                          else 'the last word of a REF field\'s text, which keeps the field'),
                       'replace-span', [dict(source, role='source')], {'accepted': accepted, 'rejected': rejected}, authored,
                       [untracked(CLOSING)])
            corpus.cases[-1]['spanEdit'] = {'version': 1, 'tracked': tracked, 'paragraphIndex': 1,
                                            'start': start, 'length': length, 'replacement': ''}


# ---------------------------------------------------------------------------------------------
# Docxodus #1701: notes whose citations the comparison does not keep
# ---------------------------------------------------------------------------------------------

def unkept_note_citations(corpus):
    """Two cited paragraphs, replaced whole in the reproducer and edited by one word in the control.

    Both documents number their footnotes 1 and 2. Where a paragraph is replaced, its citation is
    deleted with it and the revision's citation inserted, so each of the four notes belongs to one
    document and needs an id of its own: desktop Word 2024 refuses a document in which two references
    name one note. Where a paragraph keeps its citation, the note behind it is one note with tracked
    edits, however much of its text changed."""
    def cite(identifier):
        return f'<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteReference w:id="{identifier}"/></w:r>'
    mark = '<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteRef/></w:r>'
    def note(identifier, content):
        return f'<w:footnote w:id="{identifier}">{content}</w:footnote>'
    def document(entries):
        return dict(body=''.join(p(t(text) + cite(i)) for i, (text, _) in enumerate(entries, 1)) + p(t(CLOSING)),
                    footnotes=''.join(note(i, p(mark + t(' ' + source))) for i, (_, source) in enumerate(entries, 1)))
    original = [('Heron pond is dredged each autumn.', 'Pond ledger, volume two.'),
                ('Sluice boards are tarred each spring.', 'Sluice warden notebook.')]
    replaced = [('Kestrel boxes hang along the north barn.', 'Barn survey sheet.'),
                ('Owl pellets are logged every month.', 'Pellet register.')]
    edited = [('Heron pond is dredged each winter.', 'Barn survey sheet.'),
              ('Sluice boards are tarred each summer.', 'Pellet register.')]

    rev = Revisions()
    def whole(entries, first, wrap, kind):
        body = ''.join(p(wrap(t(text) + cite(i)), mark=rev.mark(kind)) for i, (text, _) in enumerate(entries, first))
        notes = ''.join(note(i, p(wrap(mark + t(' ' + source)), mark=rev.mark(kind))) for i, (_, source) in enumerate(entries, first))
        return body, notes
    inserted = whole(replaced, 1, rev.ins, 'ins')
    deleted = whole(original, 3, rev.dele, 'del')
    corpus.compare('redline-note-citations-replaced', 'revisions', 'reproducer', 'JSv4/Docxodus#1701',
                   'Two cited paragraphs replaced whole: the deleted and the inserted citations name four notes',
                   document(original), document(replaced),
                   dict(body=inserted[0] + deleted[0] + p(t(CLOSING)), footnotes=inserted[1] + deleted[1]),
                   [untracked(CLOSING), {'type': 'note-citations', 'version': 1, 'scope': 'redline'}])

    rev = Revisions()
    body, notes = '', ''
    for i, ((before, old), (after, new)) in enumerate(zip(original, edited), 1):
        stem, was, now = before.rsplit(' ', 1)[0] + ' ', before.rsplit(' ', 1)[1][:-1], after.rsplit(' ', 1)[1][:-1]
        body += p(t(stem) + rev.dele(t(was)) + rev.ins(t(now)) + t('.') + cite(i))
        notes += note(i, p(mark + t(' ') + rev.dele(t(old)) + rev.ins(t(new))))
    corpus.compare('redline-note-citations-kept-control', 'revisions', 'control', 'JSv4/Docxodus#1701',
                   'Two cited paragraphs edited by one word: each kept citation names one note with tracked edits',
                   document(original), document(edited), dict(body=body + p(t(CLOSING)), footnotes=notes),
                   [untracked(CLOSING, 'Heron pond is dredged each ', 'Sluice boards are tarred each '),
                    {'type': 'note-citations', 'version': 1, 'scope': 'redline'}])


def rewritten_clauses(corpus):
    """Clauses rewritten in other words keep only their labels and a few articles and prepositions.

    A comparison that diffs each old clause against its new one word by word strings short insertions and
    deletions around those shared words; the reproducers require each side's text to form one block. The
    controls keep a heavily but positionally edited clause, and an edited clause beside the rewrites, in place."""
    old = ['(a) For courier by with for warehouse on supplier voucher for by ledger supplier manifest courier with.',
           '(b) For courier by with for warehouse on supplier voucher for by ledger supplier manifest courier with.',
           '(c) For courier and voucher courier shipment by with a and by manifest a for and manifest.']
    new = ['(a) Lease garden tenant of for utilities and utilities on fixtures notice repair fixtures by notice tenant.',
           '(b) Lease garden tenant of for utilities and utilities on fixtures notice repair fixtures by notice tenant.',
           '(c) Inspection with keys landlord notice deposit rent notice keys utilities to by deposit on premises utilities.']
    edited = ('(d) The supplier ', ('shall', 'must'), ' deliver the goods to the warehouse before the end of each ',
              ('month', 'quarter'), '.')

    def body(texts, tail=''):
        return p(t('Clause 1')) + ''.join(p(t(text)) for text in texts) + tail + p(t('Clause 2'))

    def replaced(before, after, rev):
        return (''.join(p(rev.ins(t(text)), mark=rev.mark('ins')) for text in after)
                + ''.join(p(rev.dele(t(text)), mark=rev.mark('del')) for text in before))

    def edited_paragraph(side, rev=None):
        content = ''
        for piece in edited:
            if isinstance(piece, str):
                content += t(piece)
            elif rev is None:
                content += t(piece[side])
            else:
                content += rev.dele(t(piece[0])) + rev.ins(t(piece[1]))
        return p(content)

    for name, indexes in (('clause', [0]), ('clauses', [1, 2])):
        before, after = [old[i] for i in indexes], [new[i] for i in indexes]
        rev = Revisions()
        corpus.compare('redline-rewritten-' + name, 'revisions', 'reproducer', 'JSv4/Docxodus#1739',
                       'A rewritten clause sharing only its label and a few short words is replaced as one block'
                       + ('' if name == 'clause' else ', beside another'),
                       dict(body=body(before)), dict(body=body(after)),
                       dict(body=p(t('Clause 1')) + replaced(before, after, rev) + p(t('Clause 2'))),
                       [{'type': 'revision-blocks', 'version': 1, 'scope': 'redline'}])

    kept = {4: 'keword', 9: 'kjword', 13: 'knword'}
    def words(side):
        return [kept.get(i, side + 'abcdefghijklmnopqrst'[i] + 'word') for i in range(20)]
    rev = Revisions()
    content = ''
    for i, (a, b) in enumerate(zip(words('o'), words('n'))):
        lead = ' ' if i else ''
        content += t(lead + a) if a == b else t(lead) + rev.dele(t(a)) + rev.ins(t(b))
    corpus.compare('redline-rewritten-clause-heavy-edit-control', 'revisions', 'control', 'JSv4/Docxodus#1739',
                   'Twenty words of which three are kept in place stay one edited paragraph',
                   dict(body=body([' '.join(words('o')) + '.'])), dict(body=body([' '.join(words('n')) + '.'])),
                   dict(body=p(t('Clause 1')) + p(content + t('.')) + p(t('Clause 2'))),
                   [untracked(*kept.values())])

    rev = Revisions()
    corpus.compare('redline-rewritten-clauses-edited-control', 'revisions', 'control', 'JSv4/Docxodus#1739',
                   'An edited clause after rewritten ones stays one edited paragraph',
                   dict(body=body(old[1:], edited_paragraph(0))), dict(body=body(new[1:], edited_paragraph(1))),
                   dict(body=p(t('Clause 1')) + replaced(old[1:], new[1:], rev) + edited_paragraph(None, rev)
                        + p(t('Clause 2'))),
                   [untracked(edited[0], edited[2])])


QUARRY_NOTES = ['The quarry crew drills the upper face before the morning blast.',
                'Wagons carry the cut blocks down to the canal wharf.',
                'The foreman records each load in the weighbridge book.',
                'Pumps keep the lower pit dry through the winter months.']


def section_break_paragraph_shapes(corpus):
    """The revision merges, moves or splits the paragraph that holds a section break, so the original's two sections
    become one.

    In the original the first section ends at an inline break that names the header `Quarry register` and sets a
    1800-twip top margin; the last section inherits the header. The revision has one section, whose break names the
    header, which gains `, north face`. A correct redline keeps the break, with its properties, on a copy of the
    original's paragraph or mark that accepting removes, and keeps a header reference in every section, since
    references cannot be tracked: the redline's last section names the header itself, so the rejected expectation is
    the original with that reference written out. Docxodus #1809 found the comparison's section map walking the
    alignment of the two documents' paragraphs, which shows a merge, a move or a split as one entry: it missed the
    break on a merged paragraph's deleted mark and the break of a moved paragraph, so accepting left the one section
    with no header, and a split dropped the original's break, so rejecting gave one section, without the first one's
    margin. `redline-break-paragraph-merged` joins the break's paragraph to the next; `redline-break-paragraph-moved`
    moves it to the end; `redline-break-paragraph-split` splits a two-sentence paragraph that holds the break. Each
    control has the same section change and the same merge, move or split, of a paragraph without the break:
    `redline-break-paragraph-kept-merge-control` joins the second and third paragraphs,
    `redline-break-paragraph-kept-move-control` moves the second paragraph to the end and
    `redline-break-paragraph-kept-split-control` splits the paragraph after the break. `section-boundaries` and
    `section-change-values` read where each endpoint's breaks are and the sections' top margins."""
    a, b, c, d = QUARRY_NOTES
    label, added = 'Quarry register', ', north face'
    ref = '<w:headerReference w:type="default" r:id="rStory"/>'
    inline = SECTION.format(refs=ref).replace('w:top="1440"', 'w:top="1800"')
    def para(text, section='', mark=''):
        rpr = f'<w:rPr>{mark}</w:rPr>' if mark else ''
        return f'<w:p>{"<w:pPr>" + rpr + section + "</w:pPr>" if rpr or section else ""}{text}</w:p>'
    def document(story, final_named, paragraphs):
        return depot_sections(story, [True, final_named], 'header', ''.join(paragraphs))
    for case_id, kind, original, revised, redline, kept in (
            ('redline-break-paragraph-merged', 'reproducer', [(a, True), b, c, d], [a + ' ' + b, c, d],
             lambda rev: [para(t(a) + rev.ins(t(' ')), inline, rev.mark('del')), para(t(b)), para(t(c)), para(t(d))], (c, d)),
            ('redline-break-paragraph-kept-merge-control', 'control', [(a, True), b, c, d], [a, b + ' ' + c, d],
             lambda rev: [para(rev.dele(t(a)), inline, rev.mark('del')), para(rev.ins(t(a)), mark=rev.mark('ins')),
                          para(t(b) + rev.ins(t(' ')), mark=rev.mark('del')), para(t(c)), para(t(d))], (d,)),
            ('redline-break-paragraph-moved', 'reproducer', [(a, True), b, c, d], [b, c, d, a],
             lambda rev: [para(rev.dele(t(a)), inline, rev.mark('del')), para(t(b)), para(t(c)), para(t(d)),
                          para(rev.ins(t(a)), mark=rev.mark('ins'))], (b, c, d)),
            ('redline-break-paragraph-kept-move-control', 'control', [(a, True), b, c, d], [a, c, d, b],
             lambda rev: [para(rev.dele(t(a)), inline, rev.mark('del')), para(rev.ins(t(a)), mark=rev.mark('ins')),
                          para(rev.dele(t(b)), mark=rev.mark('del')), para(t(c)), para(t(d)),
                          para(rev.ins(t(b)), mark=rev.mark('ins'))], (c, d)),
            ('redline-break-paragraph-split', 'reproducer', [(a + ' ' + b, True), c, d], [a, b, c, d],
             lambda rev: [para(rev.dele(t(a + ' ' + b)), inline, rev.mark('del')), para(rev.ins(t(a)), mark=rev.mark('ins')),
                          para(rev.ins(t(b)), mark=rev.mark('ins')), para(t(c)), para(t(d))], (c, d)),
            ('redline-break-paragraph-kept-split-control', 'control', [(a, True), b + ' ' + c, d], [a, b, c, d],
             lambda rev: [para(rev.dele(t(a)), inline, rev.mark('del')), para(rev.ins(t(a)), mark=rev.mark('ins')),
                          para(t(b) + rev.dele(t(' ')), mark=rev.mark('ins')), para(t(c)), para(t(d))], (d,))):
        rev = Revisions()
        body = [para(t(x[0]), inline) if isinstance(x, tuple) else para(t(x)) for x in original]
        left = corpus.file(case_id, 'left', **document(p(t(label)), False, body))
        right = corpus.file(case_id, 'right', **document(p(t(label + added)), True, [para(t(x)) for x in revised]))
        rejected = corpus.file(case_id, 'rejected', **document(p(t(label)), True, body))
        authored = corpus.file(case_id, 'authored-redline', **document(p(t(label) + rev.ins(t(added))), True, redline(rev)))
        shape = {'merged': 'joins the paragraph that holds the first section\'s break to the next',
                 'moved': 'moves the paragraph that holds the first section\'s break to the end',
                 'split': 'splits the paragraph that holds the first section\'s break in two',
                 'kept-merge-control': 'joins the second and third paragraphs and removes the first paragraph\'s break',
                 'kept-move-control': 'moves the second paragraph to the end and removes the first paragraph\'s break',
                 'kept-split-control': 'splits the paragraph after the first section\'s break and removes the break'}
        corpus.add(case_id, 'revisions', kind, 'JSv4/Docxodus#1809',
                   'Two sections become one: the revision ' + shape[case_id.split('redline-break-paragraph-', 1)[1]]
                   + ', and adds words to the header the last section inherits; accept shows the one section with the revised '
                   'header and reject restores both sections, their margins and the original header',
                   'compare', [dict(left, role='left'), dict(right, role='right')], {'accepted': right, 'rejected': rejected},
                   authored,
                   [{'type': 'section-stories', 'version': 1, 'scope': 'redline', 'story': 'header', 'kind': 'default',
                     'values': [label + added] * 2},
                    {'type': 'section-boundaries', 'version': 1, 'scope': 'accepted', 'afterParagraphs': []},
                    {'type': 'section-boundaries', 'version': 1, 'scope': 'rejected', 'afterParagraphs': [0]},
                    section_values({'pgMar@top': ['1440', None]}, scope='accepted'),
                    section_values({'pgMar@top': ['1800', None]}, {'pgMar@top': ['1440', None]}, scope='rejected'),
                    untracked(*kept)])


GRANARY_ROWS = [('Granary', 'Bay one'), ('Mill', 'Stone two'), ('Kiln', 'Floor three'), ('Barn', 'Loft four')]
# The authored redlines' revision-record counts; a custom-XML range marker around a control only one document has
# counts as a record, as in BOUNDS.
CONTROL_BOUNDS = {'redline-control-wraps-row': 14, 'redline-control-renamed-beside-edit': 19,
                  'redline-control-row-moves-on': 10, 'redline-control-wraps-cell': 10}


def granary_control(content, alias, identifier, tag='GranaryRows'):
    return (f'<w:sdt><w:sdtPr><w:alias w:val="{alias}"/><w:tag w:val="{tag}"/><w:id w:val="{identifier}"/></w:sdtPr>'
            f'<w:sdtContent>{content}</w:sdtContent></w:sdt>')


def granary_cell(content, width=DEPOT_WIDTHS[1]):
    return f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/></w:tcPr>{content}</w:tc>'


def granary_row(label, text, cell_control=None, mark='', rev=None, kind=None, author=AUTHOR):
    """One two-cell row. With `kind` (`ins` or `del`) the row, its text and its paragraph marks are tracked; with
    `cell_control` (alias, id) the second cell sits in a row-level content control."""
    def content(value):
        if kind is None:
            return p(t(value))
        marked = (rev.ins if kind == 'ins' else rev.dele)(t(value), author)
        return p(marked, mark=rev.mark(kind, author))
    second = granary_cell(content(text))
    if cell_control:
        second = granary_control(second, *cell_control, tag='GranaryCell')
    row_mark = rev.mark(kind, author) if kind else ''
    return ('<w:tr>' + (f'<w:trPr>{row_mark}</w:trPr>' if row_mark else '') + granary_cell(content(label)) + second + '</w:tr>')


def control_envelope(inner, kind, rev, alias, identifier):
    """A table-level control only one document has, with the paired custom-XML ranges Word writes across its tags."""
    tag = 'Ins' if kind == 'ins' else 'Del'
    start, end = rev.attrs(AUTHOR), rev.attrs(AUTHOR)
    start_id, end_id = start.split('"')[1], end.split('"')[1]
    return (f'<w:customXml{tag}RangeStart {start}/>'
            + granary_control(f'<w:customXml{tag}RangeEnd w:id="{start_id}"/>' + inner + f'<w:customXml{tag}RangeStart {end}/>', alias, identifier)
            + f'<w:customXml{tag}RangeEnd w:id="{end_id}"/>')


def content_control_changes(corpus):
    """A change to a table's content controls alone, around rows and cells both documents have.

    Docxodus #1810 found that wrapping an unchanged row in a new table-level control, moving a row from one control
    to the next and giving a cell a row-level control were neither reported nor tracked (the redline copied the
    revised table untracked, so rejecting kept the revised controls), and that renaming a control beside an edit in
    another row replaced the whole table. A correct redline deletes such a row in its original controls and inserts
    it in its revised ones; a control only one document has is marked with the paired custom-XML ranges, as for
    #1804. The table holds granary notes (`Granary`/`Bay one`, `Mill`/`Stone two`, `Kiln`/`Floor three`,
    `Barn`/`Loft four`) and keeps a plain first row, since a table with no direct row is pruned by the bench's
    resolver. Reproducers: `redline-control-wraps-row`, `redline-control-renamed-beside-edit`,
    `redline-control-row-moves-on` and `redline-control-wraps-cell`. Each control keeps the same controls on both
    sides and makes one edit: `redline-control-kept-beside-edit-control` (for the first two),
    `redline-control-rows-kept-control` and `redline-control-cell-kept-control`. `table-state` v3 reads each row's
    and cell's controls by id; it does not read an alias, so the rename is pinned by the row-precise redline
    (`revision-count`, `untracked-text`)."""
    (l1, x1), (l2, x2), (l3, x3), (l4, x4) = GRANARY_ROWS
    def states(accepted, rejected):
        return [{'type': 'table-state', 'version': 3, 'scope': 'accepted', 'state': depot_state(accepted)},
                {'type': 'table-state', 'version': 3, 'scope': 'rejected', 'state': depot_state(rejected)}]
    plain = [None, None]
    def case(case_id, kind, description, left, right, redline, accepted, rejected, bound, kept):
        rev = Revisions()
        files = [corpus.file(case_id, name, **depot_document(rows)) for name, rows in (('left', left), ('right', right))]
        authored = corpus.file(case_id, 'authored-redline', **depot_document(redline(rev)))
        corpus.add(case_id, 'revisions', kind, 'JSv4/Docxodus#1810', description, 'compare',
                   [dict(files[0], role='left'), dict(files[1], role='right')], {'accepted': files[1], 'rejected': files[0]},
                   authored, states(accepted, rejected) + [revision_bound(bound), untracked(*kept, CLOSING)])
    first, edited = granary_row(l1, x1), granary_row(l1, x1 + ' east')

    case('redline-control-wraps-row', 'reproducer',
         'The revision wraps the second row, unchanged, in a new table-level content control and changes nothing else; '
         'reject removes the control', [first, granary_row(l2, x2)], [first, granary_control(granary_row(l2, x2), 'Mill rows', 4301)],
         lambda rev: [first, granary_row(l2, x2, rev=rev, kind='del'),
                      control_envelope(granary_row(l2, x2, rev=rev, kind='ins'), 'ins', rev, 'Mill rows', 4301)],
         [(None, plain), ('4301', plain)], [(None, plain), (None, plain)], CONTROL_BOUNDS['redline-control-wraps-row'], (l1, x1))
    case('redline-control-renamed-beside-edit', 'reproducer',
         'The revision renames the table-level content control around the second row and adds a word to the first row; '
         'the edit is tracked in its row and the controlled row is deleted in the old control and inserted in the renamed one',
         [first, granary_control(granary_row(l2, x2), 'Mill rows', 4302)],
         [edited, granary_control(granary_row(l2, x2), 'Mill rows, spare', 4302)],
         lambda rev: [granary_row(l1, x1).replace(t(x1), t(x1) + rev.ins(t(' east'))),
                      control_envelope(granary_row(l2, x2, rev=rev, kind='del'), 'del', rev, 'Mill rows', 4302),
                      control_envelope(granary_row(l2, x2, rev=rev, kind='ins'), 'ins', rev, 'Mill rows, spare', 4302)],
         [(None, plain), ('4302', plain)], [(None, plain), ('4302', plain)], CONTROL_BOUNDS['redline-control-renamed-beside-edit'], (l1, x1))
    case('redline-control-kept-beside-edit-control', 'control',
         'The revision adds a word to the first row; the second row sits in a table-level content control both documents '
         'have unchanged', [first, granary_control(granary_row(l2, x2), 'Mill rows', 4302)],
         [edited, granary_control(granary_row(l2, x2), 'Mill rows', 4302)],
         lambda rev: [granary_row(l1, x1).replace(t(x1), t(x1) + rev.ins(t(' east'))), granary_control(granary_row(l2, x2), 'Mill rows', 4302)],
         [(None, plain), ('4302', plain)], [(None, plain), ('4302', plain)], 1, (l1, x1, l2, x2))
    case('redline-control-row-moves-on', 'reproducer',
         'The revision moves the third row from the first table-level content control into the next one and changes '
         'nothing else; reject puts it back in the first control',
         [first, granary_control(granary_row(l2, x2) + granary_row(l3, x3), 'Upper rows', 4303),
          granary_control(granary_row(l4, x4), 'Lower rows', 4304)],
         [first, granary_control(granary_row(l2, x2), 'Upper rows', 4303),
          granary_control(granary_row(l3, x3) + granary_row(l4, x4), 'Lower rows', 4304)],
         lambda rev: [first, granary_control(granary_row(l2, x2) + granary_row(l3, x3, rev=rev, kind='del'), 'Upper rows', 4303),
                      granary_control(granary_row(l3, x3, rev=rev, kind='ins') + granary_row(l4, x4), 'Lower rows', 4304)],
         [(None, plain), ('4303', plain), ('4304', plain), ('4304', plain)],
         [(None, plain), ('4303', plain), ('4303', plain), ('4304', plain)], CONTROL_BOUNDS['redline-control-row-moves-on'],
         (l1, x1, l2, x2, l4, x4))
    case('redline-control-rows-kept-control', 'control',
         'The revision adds a word to the third row, which stays in the first of two table-level content controls',
         [first, granary_control(granary_row(l2, x2) + granary_row(l3, x3), 'Upper rows', 4303),
          granary_control(granary_row(l4, x4), 'Lower rows', 4304)],
         [first, granary_control(granary_row(l2, x2) + granary_row(l3, x3 + ' east'), 'Upper rows', 4303),
          granary_control(granary_row(l4, x4), 'Lower rows', 4304)],
         lambda rev: [first, granary_control(granary_row(l2, x2) + granary_row(l3, x3).replace(t(x3), t(x3) + rev.ins(t(' east'))), 'Upper rows', 4303),
                      granary_control(granary_row(l4, x4), 'Lower rows', 4304)],
         [(None, plain), ('4303', plain), ('4303', plain), ('4304', plain)],
         [(None, plain), ('4303', plain), ('4303', plain), ('4304', plain)], 1, (l1, x1, l2, x2, l3, x3, l4, x4))
    case('redline-control-wraps-cell', 'reproducer',
         'The revision puts the second row\'s second cell, unchanged, in a new row-level content control and changes '
         'nothing else; reject removes the control', [first, granary_row(l2, x2)],
         [first, granary_row(l2, x2, cell_control=('Stone cell', 4305))],
         lambda rev: [first, granary_row(l2, x2, rev=rev, kind='del'),
                      granary_row(l2, x2, cell_control=('Stone cell', 4305), rev=rev, kind='ins')],
         [(None, plain), (None, [None, '4305'])], [(None, plain), (None, plain)], CONTROL_BOUNDS['redline-control-wraps-cell'], (l1, x1))
    case('redline-control-cell-kept-control', 'control',
         'The revision adds a word to the first row; the second row\'s second cell sits in a row-level content control '
         'both documents have unchanged', [first, granary_row(l2, x2, cell_control=('Stone cell', 4305))],
         [edited, granary_row(l2, x2, cell_control=('Stone cell', 4305))],
         lambda rev: [granary_row(l1, x1).replace(t(x1), t(x1) + rev.ins(t(' east'))), granary_row(l2, x2, cell_control=('Stone cell', 4305))],
         [(None, plain), (None, [None, '4305'])], [(None, plain), (None, [None, '4305'])], 1, (l1, x1, l2, x2))


def consolidate_case(corpus, case_id, category, kind, issue, description, base, reviewers, accepted, redline, assertions):
    """A consolidation: `base` and each reviewer's (author, document) are package keyword dicts; `redline` builds the
    authored redline from a Revisions."""
    inputs = [dict(corpus.file(case_id, 'base', **base), role='base')]
    for index, (author, document) in enumerate(reviewers, 1):
        inputs.append(dict(corpus.file(case_id, f'reviewer{index}', **document), role='reviewer', author=author))
    merged = corpus.file(case_id, 'accepted', **accepted)
    authored = corpus.file(case_id, 'authored-redline', **redline(Revisions()))
    corpus.add(case_id, category, kind, issue, description, 'consolidate', inputs,
               {'accepted': merged, 'rejected': {k: inputs[0][k] for k in ('path', 'sha256')}}, authored, assertions)


def content_control_consolidation(corpus):
    """Two reviewers edit a table whose second row sits in a table-level content control (Docxodus #1810).

    Docxodus #1804's fix recorded a conflict for any such table two reviewers changed and kept the base's, and dropped
    a reviewer's bookmark there when another reviewer edited the table. `redline-consolidate-control-rows`: reviewer A
    adds a word to the first row and reviewer B to the controlled row, so accept has both edits, the row in its control
    once; `redline-consolidate-control-row-bookmark`: A edits the controlled row and B only adds a bookmark around the
    first row's text, which accept keeps. Each control is the same case in a plain table."""
    (l1, x1), (l2, x2) = GRANARY_ROWS[:2]
    def states(rows):
        return [{'type': 'table-state', 'version': 3, 'scope': scope, 'state': depot_state(rows)} for scope in ('accepted', 'rejected')]
    for controlled in (True, False):
        wrap = (lambda row: granary_control(row, 'Mill rows', 4401)) if controlled else (lambda row: row)
        rows = [(None, [None, None]), ('4401' if controlled else None, [None, None])]
        def table(first_row, second_row):
            return depot_document([first_row, wrap(second_row)])
        kind = 'reproducer' if controlled else 'control'
        where = 'sits in a table-level content control' if controlled else 'is a plain row'
        consolidate_case(
            corpus, 'redline-consolidate-control-rows' if controlled else 'redline-consolidate-plain-rows-control', 'consolidate',
            kind, 'JSv4/Docxodus#1810',
            f'Reviewer A adds a word to a table\'s first row and reviewer B to its second, which {where}; accept has both edits',
            table(granary_row(l1, x1), granary_row(l2, x2)),
            [('Reviewer A', table(granary_row(l1, x1 + ' east'), granary_row(l2, x2))),
             ('Reviewer B', table(granary_row(l1, x1), granary_row(l2, x2 + ' spare')))],
            table(granary_row(l1, x1 + ' east'), granary_row(l2, x2 + ' spare')),
            lambda rev: table(granary_row(l1, x1).replace(t(x1), t(x1) + rev.ins(t(' east'), 'Reviewer A')),
                              granary_row(l2, x2).replace(t(x2), t(x2) + rev.ins(t(' spare'), 'Reviewer B'))),
            states(rows) + [revision_bound(2), untracked(l1, x1, l2, x2, CLOSING)])
        marked = lambda rev=None: granary_row(l1, x1).replace(
            t(x1), ((lambda m: rev.ins(m, 'Reviewer B')) if rev else (lambda m: m))(bookmark(True, 31, 'GranaryBay'))
            + t(x1) + ((lambda m: rev.ins(m, 'Reviewer B')) if rev else (lambda m: m))(bookmark(False, 31)))
        consolidate_case(
            corpus, 'redline-consolidate-control-row-bookmark' if controlled else 'redline-consolidate-plain-row-bookmark-control',
            'consolidate', kind, 'JSv4/Docxodus#1810',
            f'Reviewer A adds a word to a table\'s second row, which {where}; reviewer B only adds a bookmark around the '
            'first row\'s text, which accept keeps',
            table(granary_row(l1, x1), granary_row(l2, x2)),
            [('Reviewer A', table(granary_row(l1, x1), granary_row(l2, x2 + ' spare'))),
             ('Reviewer B', table(marked(), granary_row(l2, x2)))],
            table(marked(), granary_row(l2, x2 + ' spare')),
            lambda rev: table(marked(rev), granary_row(l2, x2).replace(t(x2), t(x2) + rev.ins(t(' spare'), 'Reviewer A'))),
            states(rows) + [revision_bound(3), untracked(l1, x1, l2, x2, CLOSING)])


OBSERVATORY_NOTES = ['The observatory logs each clear night in the bound ledger.',
                     'Visitors sign the register at the north gate.']
OBSERVATORY_ROWS = [('Telescope', 'Dome east'), ('Sextant', 'Case two')]
OBSERVATORY_OPENING = 'Instrument list for the winter season.'
NOTE_AUTHOR = 'Reviewer B'


def reviewer_note(identifier, text):
    return (f'<w:comment w:id="{identifier}" w:author="{NOTE_AUTHOR}" w:date="{DATE}" w:initials="RB">'
            + p('<w:r><w:annotationRef/></w:r>' + t(text)) + '</w:comment>')


def commented(text, rev=None, identifier=0):
    """`text` inside a comment's range, with its reference after the range end; with `rev` the markers are reviewer
    B's insertions."""
    mark = (lambda m: rev.ins(m, NOTE_AUTHOR)) if rev else (lambda m: m)
    return (mark(comment_marks('rangeStart', identifier)) + t(text) + mark(comment_marks('rangeEnd', identifier))
            + mark(comment_marks('reference', identifier)))


def observatory_table(cells, tblpr='', between='', widths=DEPOT_WIDTHS):
    """The two-row instrument table: `cells` holds each cell's paragraph content; `between` is literal XML between the
    rows and `tblpr` literal XML after the table width."""
    rows = ['<w:tr>' + ''.join(granary_cell(p(c), width) for c, width in zip(row, widths)) + '</w:tr>' for row in cells]
    borders = ''.join(f'<w:{s} w:val="single" w:sz="4" w:space="0" w:color="444444"/>' for s in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'))
    grid = ''.join(f'<w:gridCol w:w="{x}"/>' for x in widths)
    properties = f'<w:tblW w:w="{sum(widths)}" w:type="dxa"/>{{jc}}<w:tblBorders>{borders}</w:tblBorders><w:tblLayout w:type="fixed"/>'
    jc, change = tblpr if isinstance(tblpr, tuple) else (tblpr, '')
    return (f'<w:tbl><w:tblPr>{properties.format(jc=jc)}{change.format(old=properties.format(jc=""))}</w:tblPr>'
            f'<w:tblGrid>{grid}</w:tblGrid>{rows[0]}{between}{rows[1]}</w:tbl>')


def reviewer_markers(corpus):
    """A reviewer's comment or bookmark beside another reviewer's change in the same paragraph or table
    (Docxodus #1812).

    Docxodus #1812 found that consolidation carried a reviewer's comment only into a paragraph copied from the
    original, so a comment in a paragraph or table another reviewer edited was lost without a conflict; that a bookmark
    in a table was dropped when the first reviewer to touch the table only reformatted it; and that a composed table
    moved a content control holding no row to its head. Reproducers and controls:
    `redline-consolidate-comment-beside-edit` (B comments on words of a paragraph A edits elsewhere) and
    `redline-consolidate-comment-other-paragraph-control` (A edits the next paragraph);
    `redline-consolidate-comment-in-table` (B comments in a cell of a table whose other row A edits) and
    `redline-consolidate-comment-in-table-control` (A edits the paragraph before the table);
    `redline-consolidate-table-format-bookmark` and `redline-consolidate-bookmark-table-format` (reviewer S only
    centres the table and B only adds a bookmark in a cell, S first or B first; Docxodus main drops the bookmark in
    either order) and `redline-consolidate-table-format-outside-bookmark-control` (B's bookmark is around the paragraph
    after the table);
    `redline-consolidate-bookmark-control-between-rows` (a table-level control holding only a bookmark between the
    rows while A edits the first row and B the second) and `redline-consolidate-bare-bookmark-between-rows-control`
    (a bare bookmark there). The markup view carries comment markers, comment text and authors and the order of a
    table's bookmarks among its rows; no assertion reads a table's alignment, so the centring itself is not pinned."""
    first, second = OBSERVATORY_NOTES
    note = reviewer_note(0, 'Add the cloudy nights as well.')
    words = 'each clear night'
    before, after = first.split(words)
    tail = after.replace('bound ledger.', '')
    for edits_other in (False, True):
        def body(comment_rev=None, commented_in=False, edited=False, rev=None):
            lead = t(before) + (commented(words, comment_rev) if commented_in else t(words)) + t(tail)
            ledger = (rev.ins(t('new '), 'Reviewer A') if rev else t('new ')) if edited and not edits_other else ''
            gate = second.replace('north gate.', '')
            gate_edit = (rev.ins(t('old '), 'Reviewer A') if rev else t('old ')) if edited and edits_other else ''
            return p(lead + ledger + t('bound ledger.')) + p(t(gate) + gate_edit + t('north gate.')) + p(t(CLOSING))
        def document(content, comments=False):
            return dict(body=content, comments=note if comments else None)
        consolidate_case(
            corpus, 'redline-consolidate-comment-other-paragraph-control' if edits_other else 'redline-consolidate-comment-beside-edit',
            'consolidate', 'control' if edits_other else 'reproducer', 'JSv4/Docxodus#1812',
            'Reviewer B comments on words of a paragraph; reviewer A adds a word to '
            + ('the next paragraph' if edits_other else 'the same paragraph after the comment') + '. Accept keeps the comment and the edit',
            document(body()), [('Reviewer A', document(body(edited=True))), (NOTE_AUTHOR, document(body(commented_in=True), True))],
            document(body(commented_in=True, edited=True), True),
            lambda rev: document(body(rev, True, True, rev), True),
            [revision_bound(4), untracked(before, words, 'bound ledger.', 'north gate.', CLOSING)])

    (l1, x1), (l2, x2) = OBSERVATORY_ROWS
    for edits_opening in (False, True):
        def body(comment_rev=None, commented_in=False, edited=False, rev=None):
            insertion = (lambda text: rev.ins(t(text), 'Reviewer A')) if rev else t
            opening = t(OBSERVATORY_OPENING.replace('season.', '')) + (insertion('and spring ') if edited and edits_opening else '') + t('season.')
            cell = commented(x1, comment_rev) if commented_in else t(x1)
            case_cell = t(x2) + (insertion(', brass') if edited and not edits_opening else '')
            return p(opening) + observatory_table([[t(l1), cell], [t(l2), case_cell]]) + p(t(CLOSING))
        def document(content, comments=False):
            return dict(body=content, comments=note if comments else None)
        consolidate_case(
            corpus, 'redline-consolidate-comment-in-table-control' if edits_opening else 'redline-consolidate-comment-in-table',
            'consolidate', 'control' if edits_opening else 'reproducer', 'JSv4/Docxodus#1812',
            'Reviewer B comments on a cell\'s text in the first row of a table; reviewer A adds words to '
            + ('the paragraph before the table' if edits_opening else 'the table\'s second row') + '. Accept keeps the comment and the edit',
            document(body()), [('Reviewer A', document(body(edited=True))), (NOTE_AUTHOR, document(body(commented_in=True), True))],
            document(body(commented_in=True, edited=True), True),
            lambda rev: document(body(rev, True, True, rev), True),
            [revision_bound(4), untracked(l1, x1, l2, x2, 'season.', CLOSING)])

    centred = '<w:jc w:val="center"/>'
    for case_id, kind, b_first, outside in (('redline-consolidate-table-format-bookmark', 'reproducer', False, False),
                                             ('redline-consolidate-bookmark-table-format', 'reproducer', True, False),
                                             ('redline-consolidate-table-format-outside-bookmark-control', 'control', False, True)):
        def body(centre=False, marked=False, rev=None):
            mark = (lambda m: rev.ins(m, NOTE_AUTHOR)) if rev else (lambda m: m)
            def around(text, name):
                return mark(bookmark(True, 41, name)) + t(text) + mark(bookmark(False, 41)) if marked else t(text)
            cell = t(x1) if outside else around(x1, 'DomeEast')
            closing = around(CLOSING, 'ClosingLine') if outside else t(CLOSING)
            tblpr = (centred, f'<w:tblPrChange {rev.attrs("Reviewer S")}><w:tblPr>{{old}}</w:tblPr></w:tblPrChange>') if rev else (centred if centre else '')
            # Narrower than the text column, so the centring shows.
            return dict(body=observatory_table([[t(l1), cell], [t(l2), t(x2)]], tblpr, widths=(3000, 3000)) + p(closing))
        reviewers = [('Reviewer S', body(centre=True)), (NOTE_AUTHOR, body(marked=True))]
        consolidate_case(
            corpus, case_id, 'consolidate', kind, 'JSv4/Docxodus#1812',
            'Reviewer S only centres a table and reviewer B only adds a bookmark around '
            + ('the paragraph after the table' if outside else 'a cell\'s text') + '; '
            + ('B is the first reviewer' if b_first else 'S is the first reviewer') + '. Accept keeps the bookmark',
            body(), reviewers[::-1] if b_first else reviewers, body(centre=True, marked=True),
            lambda rev: body(True, True, rev), [revision_bound(3), untracked(l1, x1, l2, x2, CLOSING)])

    for bare in (False, True):
        marker = bookmark(True, 43, 'ShelfMark') + bookmark(False, 43)
        between = marker if bare else granary_control(marker, 'Shelf mark', 4501, tag='ShelfMark')
        def body(first_edit=False, second_edit=False, rev=None):
            insertion = (lambda text, author: rev.ins(t(text), author)) if rev else (lambda text, author: t(text))
            first_cell = t(x1) + (insertion(', upper', 'Reviewer A') if first_edit else '')
            second_cell = t(x2) + (insertion(', brass', 'Reviewer B') if second_edit else '')
            return dict(body=observatory_table([[t(l1), first_cell], [t(l2), second_cell]], between=between) + p(t(CLOSING)))
        assertions = [revision_bound(2), untracked(l1, x1, l2, x2, CLOSING)]
        if not bare:
            assertions += [{'type': 'content-controls', 'version': 1, 'scope': scope, 'controls': [between.replace('<w:sdt>', f'<w:sdt xmlns:w="{W}">', 1)]}
                           for scope in ('accepted', 'rejected')]
        consolidate_case(
            corpus, 'redline-consolidate-bare-bookmark-between-rows-control' if bare else 'redline-consolidate-bookmark-control-between-rows',
            'consolidate', 'control' if bare else 'reproducer', 'JSv4/Docxodus#1812',
            'Reviewer A adds words to a table\'s first row and reviewer B to its second; between the rows sits '
            + ('a bookmark' if bare else 'a table-level content control holding only a bookmark') + ', which stays there',
            body(), [('Reviewer A', body(first_edit=True)), ('Reviewer B', body(second_edit=True))],
            body(True, True), lambda rev: body(True, True, rev), assertions)


def identical_pending_inputs(corpus):
    """Byte-identical inputs that carry pending tracked changes (Docxodus #1894).

    A comparison resolves its inputs' own pending changes as accepted before it diffs them, so accept-all and
    reject-all of the redline are the revised and the original document, each as accepted. Two byte-identical inputs
    took a shortcut that returned the input with its pending changes intact, so reject-all removed Counsel's insertion
    and restored the deletion, in the body and in the header, and the redline reported Counsel's changes as the
    comparison's own. The control's right input changes one unrelated word, which the comparison already handled so."""
    issue = 'JSv4/Docxodus#1894'
    counsel = 'Counsel'

    def documents(rev, edited):
        quay = 'west' if edited else 'east'
        pending = (p(t(f'Harbour notice for the {quay} quay.'))
                   + p(t('The pilot boards at ') + rev.ins(t('first '), counsel) + t('light.'))
                   + p(t('Moorings stay ') + rev.dele(t('closed '), counsel) + t('open.')) + p(t(CLOSING)))
        header = p(t('Notice ') + rev.ins(t('seven'), counsel))
        accepted = (p(t(f'Harbour notice for the {quay} quay.')) + p(t('The pilot boards at first light.'))
                    + p(t('Moorings stay open.')) + p(t(CLOSING)))
        return {'body': pending, 'header': header}, {'body': accepted, 'header': p(t('Notice seven'))}

    for control in (False, True):
        case_id = 'redline-identity-pending' + ('-control' if control else '')
        left_doc, left_accepted = documents(Revisions(), False)
        right_doc, right_accepted = documents(Revisions(), control)
        left = corpus.file(case_id, 'left', **left_doc)
        right = corpus.file(case_id, 'right', **right_doc) if control else left
        accepted = corpus.file(case_id, 'accepted', **right_accepted)
        rejected = corpus.file(case_id, 'rejected', **left_accepted) if control else accepted
        if control:
            rev = Revisions()
            body = right_accepted['body'].replace(t('Harbour notice for the west quay.'),
                                                  t('Harbour notice for the ') + rev.dele(t('east')) + rev.ins(t('west')) + t(' quay.'))
            authored = corpus.file(case_id, 'authored-redline', body=body, header=right_accepted['header'])
        else:
            authored = accepted
        texts = ['The pilot boards at first light.', 'Moorings stay open.', CLOSING]
        assertions = [untracked(*texts), untracked('Notice seven', story='headers')]
        if not control:
            assertions.insert(0, {'type': 'revision-count', 'version': 1, 'scope': 'redline', 'max': 0})
        corpus.add(case_id, 'identity', 'control' if control else 'reproducer', issue,
                   ('One unrelated word edited between inputs' if control else 'Byte-identical inputs')
                   + ' carrying pending changes by another author in the body and the header', 'compare',
                   [dict(left, role='left'), dict(right, role='right')], {'accepted': accepted, 'rejected': rejected},
                   authored, assertions)


def laid_out(xml, step='  '):
    """Element-only XML laid out one element to a line, indented by depth, as a pretty-printing writer saves it.

    The parts this is used on hold no text, only elements and attributes, so the whitespace added between elements is
    insignificant (ECMA-376 Part 1, 17.1.1 and XML 1.0, 2.10): a correct comparison reads both layouts as the same
    definitions. An element with no children stays on one line."""
    tags = re.findall(r'<[^>]+>', xml)
    if ''.join(tags) != xml:
        raise ValueError('Only element-only XML can be laid out')
    lines, depth, opened = [], 0, False
    for tag in tags:
        if tag.startswith('</'):
            depth -= 1
            if opened:
                lines[-1] += tag
            else:
                lines.append(step * depth + tag)
            opened = False
            continue
        lines.append(step * depth + tag)
        opened = not tag.endswith('/>')
        depth += opened
    return '\n'.join(lines)


DEFINITION_ITEMS = ['Check the mooring lines at the north quay.', 'Log the tide gauge reading.',
                    'Coil the spare hawser in the store.']


def reindented_definitions(corpus):
    """The revision edits one word, and its numbering and styles parts are laid out with indentation (Docxodus #1939).

    One document's numbering and styles parts are laid out one element to a line, indented, as a pretty-printing
    writer saves them, and the other's are compact, as a writer that re-serializes a part it has touched may save them
    (the issue's reproducer: a laid-out original re-saved compact by python-docx; these cases run the other way, and
    the fix reads both sides alike). That whitespace has no meaning, so a correct redline records the edit and nothing
    else. Docxodus `be7ca737` compared the two documents' list definitions with the
    whitespace, found no match, copied the definition again under a new `w:num`, moved every list paragraph to it and
    tracked that as a `w:pPrChange`; it compared style definitions the same way and tracked a change in each style with
    properties that changed nothing. `revision-count` v2 counts the revision records of the styles and numbering
    parts as well as the stories, bounded here by the edit's deletion and insertion. The control's revision makes the
    same edit and keeps both parts compact."""
    numbering = (f'<w:numbering xmlns:w="{W}"><w:abstractNum w:abstractNumId="0"><w:multiLevelType w:val="hybridMultilevel"/>'
                 '<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/><w:lvlJc w:val="left"/>'
                 '<w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr></w:lvl>'
                 '<w:lvl w:ilvl="1"><w:start w:val="1"/><w:numFmt w:val="lowerLetter"/><w:lvlText w:val="%2)"/><w:lvlJc w:val="left"/>'
                 '<w:pPr><w:ind w:left="1440" w:hanging="360"/></w:pPr></w:lvl></w:abstractNum>'
                 '<w:abstractNum w:abstractNumId="1"><w:multiLevelType w:val="hybridMultilevel"/><w:lvl w:ilvl="0"><w:start w:val="1"/>'
                 '<w:numFmt w:val="bullet"/><w:lvlText w:val="-"/><w:lvlJc w:val="left"/><w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr>'
                 '<w:rPr><w:rFonts w:ascii="Liberation Sans" w:hAnsi="Liberation Sans"/></w:rPr></w:lvl></w:abstractNum>'
                 '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num><w:num w:numId="2"><w:abstractNumId w:val="1"/></w:num></w:numbering>')
    styles = lambda after='120', normal='<w:rPr><w:color w:val="1F2933"/></w:rPr>': (
              f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" '
              f'w:eastAsia="{FONT}" w:cs="{FONT}"/><w:sz w:val="22"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
              f'<w:spacing w:after="{after}"/></w:pPr></w:pPrDefault></w:docDefaults>'
              '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/>'
              f'{normal}</w:style>'
              '<w:style w:type="paragraph" w:styleId="ListParagraph"><w:name w:val="List Paragraph"/><w:basedOn w:val="Normal"/>'
              '<w:qFormat/><w:pPr><w:ind w:left="720"/><w:contextualSpacing/></w:pPr></w:style>'
              '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/>'
              '<w:next w:val="Normal"/><w:qFormat/><w:pPr><w:keepNext/><w:spacing w:before="240" w:after="60"/><w:outlineLvl w:val="0"/></w:pPr>'
              '<w:rPr><w:b/><w:sz w:val="28"/></w:rPr></w:style>'
              '<w:style w:type="character" w:default="1" w:styleId="DefaultParagraphFont"><w:name w:val="Default Paragraph Font"/>'
              '<w:uiPriority w:val="1"/><w:semiHidden/></w:style>'
              '<w:style w:type="character" w:styleId="Strong"><w:name w:val="Strong"/><w:basedOn w:val="DefaultParagraphFont"/>'
              '<w:qFormat/><w:rPr><w:b/></w:rPr></w:style></w:styles>')
    parts = {'relations_extra': [('rNumbering', 'numbering', 'numbering.xml')],
             'content_types_extra': '<Override PartName="/word/numbering.xml" '
                                    'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>'}

    def document(edited, layout=lambda xml: xml, **style):
        item = lambda text, number, level=0: p(t(text), props=f'<w:pStyle w:val="ListParagraph"/><w:numPr><w:ilvl w:val="{level}"/>'
                                                              f'<w:numId w:val="{number}"/></w:numPr>')
        body = (p(t('Harbour watch routine'), props='<w:pStyle w:val="Heading1"/>')
                + p(t('Before the evening watch the deck crew works through these steps.'))
                + item(DEFINITION_ITEMS[0], 1) + item(DEFINITION_ITEMS[1], 1, 1) + item(DEFINITION_ITEMS[2], 2)
                + p(t('The watch officer signs the log ') + edited + t(' the last step.')))
        return dict(body=body, styles=layout(styles(**style)), extra_parts={'word/numbering.xml': layout(numbering)}, **parts)

    for control in (False, True):
        case_id = 'redline-reindented-definitions' + ('-control' if control else '')
        rev = Revisions()
        left = corpus.file(case_id, 'left', **document(t('after')))
        right = corpus.file(case_id, 'right', **document(t('before'), layout=(lambda xml: xml) if control else laid_out))
        authored = corpus.file(case_id, 'authored-redline', **document(rev.dele(t('after')) + rev.ins(t('before'))))
        corpus.add(case_id, 'styles', 'control' if control else 'reproducer', 'JSv4/Docxodus#1939',
                   'The revision changes one word in the last paragraph'
                   + ('' if control else ' and lays its numbering and styles parts out one element to a line, indented')
                   + '; a correct redline records the edit and nothing else', 'compare',
                   [dict(left, role='left'), dict(right, role='right')], {'accepted': right, 'rejected': left}, authored,
                   [{'type': 'revision-count', 'version': 2, 'scope': 'redline', 'max': 2},
                    untracked('Harbour watch routine', *DEFINITION_ITEMS, 'The watch officer signs the log ', ' the last step.')])
    # The same layout with a real change to the document defaults (space after a paragraph, 6pt to 12pt), which a
    # comparison that reads the laid-out parts as unchanged must still track. Word's own redline archives such a change
    # on the Normal style, beside its run properties (see default_spacing_history); `paragraph-spacing` reads the
    # spacing each text paragraph gets in either endpoint, whatever part the redline records it in.
    case_id = 'redline-reindented-definitions-defaults-control'
    rev = Revisions()
    left = corpus.file(case_id, 'left', **document(t('after')))
    right = corpus.file(case_id, 'right', **document(t('before'), layout=laid_out, after='240'))
    history = (f'<w:pPr><w:spacing w:after="240"/><w:pPrChange {rev.attrs(AUTHOR)}><w:pPr/></w:pPrChange></w:pPr>'
               f'<w:rPr><w:color w:val="1F2933"/><w:rPrChange {rev.attrs(AUTHOR)}><w:rPr><w:color w:val="1F2933"/></w:rPr></w:rPrChange></w:rPr>')
    authored = corpus.file(case_id, 'authored-redline', **document(rev.dele(t('after')) + rev.ins(t('before')), normal=history))
    heading = dict(before='240', after='60', line='240', lineRule='auto')
    corpus.add(case_id, 'styles', 'control', 'JSv4/Docxodus#1939',
               'The revision changes one word and the document default space after a paragraph from 6pt to 12pt, and lays '
               'its numbering and styles parts out one element to a line, indented; the defaults change must still be tracked',
               'compare', [dict(left, role='left'), dict(right, role='right')], {'accepted': right, 'rejected': left}, authored,
               [untracked('Harbour watch routine', *DEFINITION_ITEMS, 'The watch officer signs the log ', ' the last step.')]
               + [{'type': 'paragraph-spacing', 'version': 1, 'scope': scope,
                   'values': [heading] + [dict(before='0', after=after, line='240', lineRule='auto')] * 5}
                  for scope, after in (('accepted', '240'), ('rejected', '120'))])


# ---------------------------------------------------------------------------------------------
# Docxodus #1941, #1949, #1951, #1952, #1953
# ---------------------------------------------------------------------------------------------

def rewritten_markup(xml):
    """Element-only XML written as another serializer may save it: each element's attributes in reverse order,
    and the w namespace declared again on every child of the root.

    Neither changes what the XML means (XML 1.0, 3.1: attribute order is not significant; Namespaces in XML 1.0,
    6.1: a declaration repeated in scope binds the prefix to the same name), so a correct comparison reads both
    writings as the same definitions."""
    tags = re.findall(r'<[^>]+>', xml)
    if ''.join(tags) != xml:
        raise ValueError('Only element-only XML can be rewritten')
    out, depth = [], 0
    for tag in tags:
        if tag.startswith('</'):
            depth -= 1
            out.append(tag)
            continue
        closed = tag.endswith('/>')
        name, _, rest = tag[1:-2 if closed else -1].partition(' ')
        attributes = re.findall(r'[^\s=]+="[^"]*"', rest)
        if ' '.join(attributes) != rest:
            raise ValueError('Unexpected attribute syntax: ' + tag)
        declarations = [a for a in attributes if a.startswith('xmlns')]
        values = [a for a in attributes if not a.startswith('xmlns')][::-1]
        if depth == 1:
            declarations = [f'xmlns:w="{W}"']
        out.append('<' + ' '.join([name] + declarations + values) + ('/>' if closed else '>'))
        depth += not closed
    return ''.join(out)


DEFINITION_STEPS = ['Hail the pilot boat on channel twelve.', 'Rig the ladder on the lee side.', 'Light the ladder after dusk.']


def rewritten_definitions(corpus):
    """The revision edits one word, and its numbering and styles parts are written in another attribute order with the
    w namespace declared again on each definition (Docxodus #1941).

    A namespace-aware writer that saves each element's attributes in its own order and declares the namespace on every
    element it writes saves the same definitions as one that does neither. Docxodus `99ed626e` compared list and style
    definitions as written, found no match, copied the list definition under a new `w:num`, moved the list's paragraphs
    to it with a `w:pPrChange`, and tracked a style change that changes nothing. `revision-count` v2 counts the revision
    records of the styles and numbering parts as well as the stories, bounded here by the edit's deletion and
    insertion. The control writes both documents' parts the other way and makes the same edit."""
    numbering = (f'<w:numbering xmlns:w="{W}"><w:abstractNum w:abstractNumId="0"><w:multiLevelType w:val="hybridMultilevel"/>'
                 '<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/><w:lvlJc w:val="left"/>'
                 '<w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr></w:lvl>'
                 '<w:lvl w:ilvl="1"><w:start w:val="1"/><w:numFmt w:val="lowerLetter"/><w:lvlText w:val="%2)"/><w:lvlJc w:val="left"/>'
                 '<w:pPr><w:ind w:left="1440" w:hanging="360"/></w:pPr></w:lvl></w:abstractNum>'
                 '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>')
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" '
              f'w:eastAsia="{FONT}" w:cs="{FONT}"/><w:sz w:val="22"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
              '<w:spacing w:after="120" w:line="259" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
              '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>'
              '<w:style w:type="paragraph" w:styleId="ListParagraph"><w:name w:val="List Paragraph"/><w:basedOn w:val="Normal"/>'
              '<w:qFormat/><w:pPr><w:ind w:left="720"/><w:contextualSpacing/></w:pPr></w:style>'
              '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/>'
              '<w:next w:val="Normal"/><w:qFormat/><w:pPr><w:keepNext/><w:spacing w:before="240" w:after="60"/><w:outlineLvl w:val="0"/></w:pPr>'
              '<w:rPr><w:b/><w:color w:val="1F3864"/><w:sz w:val="28"/></w:rPr></w:style>'
              '<w:style w:type="character" w:default="1" w:styleId="DefaultParagraphFont"><w:name w:val="Default Paragraph Font"/>'
              '<w:uiPriority w:val="1"/><w:semiHidden/></w:style></w:styles>')
    parts = {'relations_extra': [('rNumbering', 'numbering', 'numbering.xml')],
             'content_types_extra': '<Override PartName="/word/numbering.xml" '
                                    'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>'}

    def document(edited, write=lambda xml: xml):
        item = lambda text, level=0: p(t(text), props=f'<w:pStyle w:val="ListParagraph"/><w:numPr><w:ilvl w:val="{level}"/>'
                                                       '<w:numId w:val="1"/></w:numPr>')
        body = (p(t('Pilot boarding'), props='<w:pStyle w:val="Heading1"/>')
                + p(t('Before the pilot comes aboard the deck crew works through these steps.'))
                + item(DEFINITION_STEPS[0]) + item(DEFINITION_STEPS[1]) + item(DEFINITION_STEPS[2], 1)
                + p(t('The officer of the watch meets the pilot ') + edited + t(' the ladder.')))
        return dict(body=body, styles=write(styles), extra_parts={'word/numbering.xml': write(numbering)}, **parts)

    for control in (False, True):
        case_id = 'redline-rewritten-definitions' + ('-control' if control else '')
        rev = Revisions()
        left = corpus.file(case_id, 'left', **document(t('at'), rewritten_markup if control else (lambda xml: xml)))
        right = corpus.file(case_id, 'right', **document(t('beside'), rewritten_markup))
        authored = corpus.file(case_id, 'authored-redline', **document(rev.dele(t('at')) + rev.ins(t('beside')),
                                                                         rewritten_markup if control else (lambda xml: xml)))
        corpus.add(case_id, 'styles', 'control' if control else 'reproducer', 'JSv4/Docxodus#1941',
                   'The revision changes one word in the last paragraph'
                   + (', and both documents write their numbering and styles parts with each element\'s attributes in reverse order '
                      'and the namespace declared again on each definition' if control else
                      ' and writes its numbering and styles parts with each element\'s attributes in reverse order and the namespace '
                      'declared again on each definition') + '; a correct redline records the edit and nothing else', 'compare',
                   [dict(left, role='left'), dict(right, role='right')], {'accepted': right, 'rejected': left}, authored,
                   [{'type': 'revision-count', 'version': 2, 'scope': 'redline', 'max': 2},
                    untracked('Pilot boarding', *DEFINITION_STEPS, 'The officer of the watch meets the pilot ', ' the ladder.')])


LIST_NUMBERING_PARTS = {'relations_extra': [('rNumbering', 'numbering', 'numbering.xml')],
                        'content_types_extra': '<Override PartName="/word/numbering.xml" '
                                               'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>'}


def list_numbering(definitions, nums):
    """A numbering part: `definitions` decimal one-level definitions alike but for their id, then the given w:num
    elements, each (numId, abstractNumId, startOverride or None)."""
    abstract = ''.join(f'<w:abstractNum w:abstractNumId="{i}"><w:multiLevelType w:val="singleLevel"/><w:lvl w:ilvl="0">'
                       '<w:start w:val="1"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/><w:lvlJc w:val="left"/>'
                       '<w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr></w:lvl></w:abstractNum>' for i in range(definitions))
    instances = ''.join(f'<w:num w:numId="{n}"><w:abstractNumId w:val="{a}"/>'
                        + (f'<w:lvlOverride w:ilvl="0"><w:startOverride w:val="{s}"/></w:lvlOverride>' if s else '') + '</w:num>'
                        for n, a, s in nums)
    return f'<w:numbering xmlns:w="{W}">{abstract}{instances}</w:numbering>'


def consolidated_list_restarts(corpus):
    """A reviewer restarts a list at 5 and Consolidate must keep the restart (Docxodus #1949).

    A restart is a `w:lvlOverride` with a `w:startOverride` on the list's `w:num`; the list's definition does not
    change. The correct redline adds a `w:num` on the list's own definition holding the restart and moves the list's
    paragraphs to it, each with a `w:pPrChange` naming the reviewer: Accept All numbers the list from 5, Reject All from 1.
    Docxodus `99ed626e` copied the reviewer's numbering but moved no paragraph, so the restart was lost with no change
    recorded. Neither round trip reads the numbering part; `list-starts` reads, for each list paragraph of either
    endpoint, its list and definition by first appearance, its format and its start. The second reproducer has two
    lists on definitions alike but for their id (one definition per list), and restarts the second: the restart
    belongs on the second list's own definition, not the first one alike, from whose list its numbers would go on.
    The first control edits an item's text and restarts nothing; the second does the same to the two lists alike,
    which a comparison must not take for one list's copy."""
    alpha = ['Check the bilge alarm.', 'Test the steering gear.', 'Sound the whistle.']
    beta = ['Muster the passengers.', 'Count the life jackets.']
    second_reviewer = ('The drill log is kept in the wheelhouse.', 'The drill log is kept on the bridge.')

    def document(lists, numbers, edits=(), rev=None, moved=(), change_author='Reviewer1'):
        """`lists`: one or two item lists, numbered 1 and 2; `moved` lists move to numId 3 under `rev`."""
        def item(text, list_id):
            props = f'<w:numPr><w:ilvl w:val="0"/><w:numId w:val="{3 if list_id in moved else list_id}"/></w:numPr>'
            if list_id in moved:
                props += (f'<w:pPrChange {rev.attrs(change_author)}><w:pPr><w:numPr><w:ilvl w:val="0"/>'
                          f'<w:numId w:val="{list_id}"/></w:numPr></w:pPr></w:pPrChange>')
            return p(text, props=props)
        body = p(t('Weekly safety drill'))
        for list_id, items in enumerate(lists, 1):
            if list_id == 2:
                body += p(t('Then the passenger checks.'))
            body += ''.join(item(dict(edits).get(text, t(text)), list_id) for text in items)
        return dict(body=body + p(dict(edits).get(second_reviewer[0], t(second_reviewer[0]))),
                    extra_parts={'word/numbering.xml': numbers}, **LIST_NUMBERING_PARTS)

    def starts(lists, restarted=None):
        return [[text, list_id, list_id, 'decimal', '5' if list_id == restarted else '1']
                for list_id, items in enumerate(lists, 1) for text in items]

    log = lambda rev: t('The drill log is kept ') + rev.dele(t('in the wheelhouse'), 'Reviewer2') + rev.ins(t('on the bridge'), 'Reviewer2') + t('.')
    plain_log = t(second_reviewer[1])
    for case_id, kind, lists, restarted in [
            ('redline-consolidate-list-restart', 'reproducer', [alpha], 1),
            ('redline-consolidate-list-restart-second-alike', 'reproducer', [alpha, beta], 2),
            ('redline-consolidate-list-item-edit-control', 'control', [alpha], None),
            ('redline-consolidate-lists-alike-edit-control', 'control', [alpha, beta], None)]:
        definitions = len(lists)
        base_nums = [(n, n - 1, None) for n in range(1, definitions + 1)]
        restart_nums = [(n, n - 1, '5' if n == restarted else None) for n in range(1, definitions + 1)]
        edited = lists[-1][0]
        replaced = edited.replace('Muster', 'Assemble').replace('Check', 'Inspect')
        item_edit = [] if restarted else [(edited, t(replaced))]
        reviewer1 = dict(numbers=list_numbering(definitions, restart_nums if restarted else base_nums), edits=item_edit)
        files = {'base': corpus.file(case_id, 'base', **document(lists, list_numbering(definitions, base_nums))),
                 'reviewer1': corpus.file(case_id, 'reviewer1', **document(lists, reviewer1['numbers'], reviewer1['edits'])),
                 'reviewer2': corpus.file(case_id, 'reviewer2', **document(lists, list_numbering(definitions, base_nums),
                                                                          [(second_reviewer[0], plain_log)])),
                 'merged': corpus.file(case_id, 'merged', **document(lists, reviewer1['numbers'],
                                                                     reviewer1['edits'] + [(second_reviewer[0], plain_log)]))}
        rev = Revisions()
        word = edited.split(' ')[0]
        authored_edits = [(second_reviewer[0], log(rev))]
        if not restarted:
            authored_edits.append((edited, rev.dele(t(word), 'Reviewer1') + rev.ins(t(replaced.split(' ')[0]), 'Reviewer1')
                                   + t(edited[len(word):])))
        nums = base_nums + ([(3, restarted - 1, '5')] if restarted else [])
        authored = corpus.file(case_id, 'authored-redline', **document(lists, list_numbering(definitions, nums), authored_edits,
                                                                        rev, moved=(restarted,) if restarted else ()))
        accepted_lists = [[replaced if text == edited and not restarted else text for text in items] for items in lists]
        description = {
            'redline-consolidate-list-restart': 'The first reviewer restarts the list at 5 and the second rewords the last paragraph; '
                                                'Accept All numbers the list from 5 and Reject All from 1',
            'redline-consolidate-list-restart-second-alike': 'Two lists on definitions alike but for their id: the first reviewer restarts '
                                                             'the second list at 5 and the second reviewer rewords the last paragraph; '
                                                             'the restart stays on the second list\'s own definition',
            'redline-consolidate-list-item-edit-control': 'The first reviewer rewords a list item and restarts nothing; the second rewords '
                                                          'the last paragraph',
            'redline-consolidate-lists-alike-edit-control': 'Two lists on definitions alike but for their id: the first reviewer rewords an '
                                                            'item of the second and restarts nothing; the second rewords the last paragraph'}[case_id]
        corpus.add(case_id, 'consolidate', kind, 'JSv4/Docxodus#1949', description, 'consolidate',
                   [dict(files['base'], role='base'), dict(files['reviewer1'], role='reviewer', author='Reviewer1'),
                    dict(files['reviewer2'], role='reviewer', author='Reviewer2')],
                   {'accepted': files['merged'], 'rejected': files['base']}, authored,
                   [untracked('Weekly safety drill', *[x for x in alpha if x != edited or restarted]),
                    {'type': 'list-starts', 'version': 1, 'scope': 'accepted', 'items': starts(accepted_lists, restarted)},
                    {'type': 'list-starts', 'version': 1, 'scope': 'rejected', 'items': starts(lists)}])


CONTENTS_ENTRY = '<w:pStyle w:val="TOC1"/><w:tabs><w:tab w:val="right" w:leader="dot" w:pos="9350"/></w:tabs>'
CONTENTS_INSTRUCTION = ' TOC \\o "1-3" \\h \\z \\u '


def contents_openers(corpus):
    """The paragraph that opens or ends a table of contents is replaced, and the stored redline must still hold whole
    fields (Docxodus #1952, and #1956 for the paragraph that ends the field).

    Word opens its table of contents in the first entry: the field's begin, instruction and separate characters lead
    that paragraph, each entry links to its heading's bookmark and ends in a PAGEREF field, and the contents' end sits
    in a paragraph of its own after the last entry or ends the last entry (the headings are left out, as nothing here
    depends on them). Some tools give the opener a paragraph of its own. When the first entry is reworded whole, or the
    opener's own paragraph has its instruction changed, Docxodus `99ed626e` drew that paragraph as a deleted and an
    inserted copy, each with a begin and a separate, sharing the one end: the redline as stored holds a field that never
    ends, which a reader showing all markup lays out from. Accept All and Reject All each drop one copy, so neither round
    trip sees it; `field-nesting` walks the stored field characters. The #1952 controls: the first entry edited in place,
    so nothing is copied; and Word's shape ending in its last entry with the paragraphs that open and end the field both
    replaced, whose authored redline replaces both paragraphs whole, so each version's copy of the field is whole and the
    stored field characters nest. The closing side is the same defect the other way (#1956): in Word's shape ending in
    its last entry, that entry alone reworded whole, as a deleted and an inserted copy, gives two ends to the one begin;
    its control edits the last entry in place."""
    entries = ['Scope of the services', 'Term of the agreement', 'Fees and expenses']
    tab = '<w:r><w:tab/></w:r>'
    styles = styles_part(STYLE_TOC)

    def document(titles, shape, levels='1-3', rev=None, edits=(), revised_levels=None):
        """`shape`: 'first-entry' (Word's), 'own-paragraph' or 'last-entry' (Word's, ending in its last entry). With `rev`,
        `edits` are the entries whose label it tracks, (index, old, new), and `revised_levels` the heading levels the
        instruction is changed to, tracked in place."""
        changed = {i: (old, new) for i, old, new in edits}
        instruction = lambda value: CONTENTS_INSTRUCTION.replace('1-3', value)
        if rev is not None and revised_levels and revised_levels != levels:
            opener = ('<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
                      + rev.dele(f'<w:r><w:instrText xml:space="preserve">{escape(instruction(levels))}</w:instrText></w:r>')
                      + rev.ins(f'<w:r><w:instrText xml:space="preserve">{escape(instruction(revised_levels))}</w:instrText></w:r>')
                      + '<w:r><w:fldChar w:fldCharType="separate"/></w:r>')
        else:
            opener = field(instruction(levels), '', end=False)
        body = p(t('Contents'))
        if shape == 'own-paragraph':
            body += p(opener)
        for index, title in enumerate(titles):
            label = t(title)
            if rev is not None and index in changed:
                old, new = changed[index]
                head = next(i for i in range(min(len(old), len(new)) + 1) if i == min(len(old), len(new)) or old[i] != new[i])
                head = old.rfind(' ', 0, head) + 1
                label = (t(old[:head]) if head else '') + rev.dele(t(old[head:])) + rev.ins(t(new[head:]))
            anchor = f'_Toc{301 + index}'
            content = ((opener if index == 0 and shape != 'own-paragraph' else '')
                       + f'<w:hyperlink w:anchor="{anchor}" w:history="1">' + label + tab
                       + field(f' PAGEREF {anchor} \\h ', t(str(index + 1))) + '</w:hyperlink>')
            if index == len(titles) - 1 and shape == 'last-entry':
                content += field('', '', begin=False)
            body += p(content, CONTENTS_ENTRY)
        if shape != 'last-entry':
            body += p(field('', '', begin=False))
        return dict(body=body + p(t('The services begin on the first working day.')), styles=styles)

    def copies(left, right, shape, levels):
        """The redline that replaces each changed entry paragraph whole: the revised paragraph inserted, then the
        original deleted, every run of each tracked and the paragraph's mark with it, so each version's paragraphs
        hold the field whole. The other entries are kept as they are."""
        rev = Revisions()
        old_paragraphs = re.findall(r'<w:p>.*?</w:p>', document(left, shape)['body'])
        new_paragraphs = re.findall(r'<w:p>.*?</w:p>', document(right, shape, levels)['body'])
        def tracked(paragraph, kind):
            wrap = rev.ins if kind == 'ins' else rev.dele
            paragraph = paragraph.replace('</w:tabs></w:pPr>', f'</w:tabs><w:rPr>{rev.mark(kind)}</w:rPr></w:pPr>', 1)
            return re.sub(r'<w:r>.*?</w:r>', lambda m: wrap(m.group(0)), paragraph)
        body = ''.join(a if a == b else tracked(b, 'ins') + tracked(a, 'del') for a, b in zip(old_paragraphs, new_paragraphs))
        return dict(body=body, styles=styles)

    reworded, last = 'Definitions and interpretation', 'Payment of the purchase price'
    for issue, case_id, kind, shape, left, right, levels, description in [(1952,) + c if len(c) == 7 else c for c in [
            ('redline-contents-opener-first-entry', 'reproducer', 'first-entry', entries, [reworded] + entries[1:], '1-3',
             'Word\'s table of contents, opened in its first entry and ended in a paragraph of its own; the first entry is reworded whole'),
            ('redline-contents-opener-own-paragraph', 'reproducer', 'own-paragraph', entries, entries, '1-2',
             'A table of contents opened in a paragraph of its own before its first entry; its heading levels change from 1-3 to 1-2'),
            (1956, 'redline-contents-closer-last-entry', 'reproducer', 'last-entry', entries, entries[:2] + [last], '1-3',
             'Word\'s table of contents, ended in its last entry; the last entry is reworded whole'),
            (1956, 'redline-contents-closer-in-place-control', 'control', 'last-entry', entries, entries[:2] + ['Fees and costs'], '1-3',
             'Word\'s table of contents, ended in its last entry; the last entry is edited in place'),
            ('redline-contents-opener-in-place-control', 'control', 'own-paragraph', entries, ['Scope of the works'] + entries[1:], '1-3',
             'A table of contents opened in a paragraph of its own; the first entry is edited in place'),
            ('redline-contents-both-ends-replaced-control', 'control', 'last-entry', entries, entries[:2] + [last], '1-2',
             'Word\'s table of contents, ended in its last entry; its heading levels change from 1-3 to 1-2 and the last entry is '
             'reworded whole, so the paragraphs that open and end the field are both replaced')]]:
        edits = [(i, a, b) for i, (a, b) in enumerate(zip(left, right)) if a != b]
        authored = (copies(left, right, shape, levels) if case_id == 'redline-contents-both-ends-replaced-control'
                    else document(left, shape, '1-3', Revisions(), edits, levels))
        corpus.compare(case_id, 'fields', kind, f'JSv4/Docxodus#{issue}', description,
                       document(left, shape), document(right, shape, levels), authored,
                       [{'type': 'field-nesting', 'version': 1, 'scope': 'redline'},
                        untracked('Contents', 'The services begin on the first working day.')])


def reworded_bookmarked_headings(corpus):
    """A bookmarked heading is reworded whole, and the stored redline must name its bookmark once (Docxodus #1951).

    The heading's bookmark covers its whole text, and a paragraph later links to it (an internal hyperlink, whose text
    does not change with the heading's; LibreOffice recomputes a REF field's result on saving). Docxodus `99ed626e`
    drew the heading as a deleted and an inserted copy, each keeping the bookmark, so the redline as stored named it twice; of bookmarks sharing a name, the
    first in document order shall be maintained and the later ones should be ignored (ECMA-376 Part 1, 17.13.6.2). Accept All and Reject All each drop one copy, so neither round trip sees it;
    `bookmark-names` reads the stored bookmarks. A correct redline keeps one bookmark around the deleted and the inserted
    words, so each endpoint's bookmark covers exactly its heading. The control edits one word of the heading in place."""
    def document(heading):
        return dict(body=p(t('Supply agreement')) + p(bookmark(True, 7, '_RefClause') + heading + bookmark(False, 7),
                                                         '<w:pStyle w:val="Heading1"/>')
                    + p(t('The supplier delivers the order to the buyer\'s yard.'))
                    + p(t('As set out in ') + '<w:hyperlink w:anchor="_RefClause" w:history="1">' + t('the delivery clause') + '</w:hyperlink>'
                        + t(', the buyer inspects each delivery.')),
                    styles=styles_part('<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/>'
                                       '<w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:pPr><w:keepNext/><w:outlineLvl w:val="0"/></w:pPr>'
                                       '<w:rPr><w:b/><w:sz w:val="28"/></w:rPr></w:style>'))
    for case_id, kind, old, new, description in [
            ('redline-bookmarked-heading-reworded', 'reproducer', 'Delivery of the widgets', 'Acceptance testing',
             'A heading whose bookmark covers its whole text is reworded whole; a later paragraph links to it'),
            ('redline-bookmarked-heading-edited-control', 'control', 'Delivery of the widgets', 'Delivery of the gadgets',
             'One word of a heading whose bookmark covers its whole text is replaced; a later paragraph links to it')]:
        rev = Revisions()
        head = 'Delivery of the ' if new.startswith('Delivery of the ') else ''
        tracked = (t(head) if head else '') + rev.dele(t(old[len(head):])) + rev.ins(t(new[len(head):]))
        corpus.compare(case_id, 'bookmarks', kind, 'JSv4/Docxodus#1951', description,
                       document(t(old)), document(t(new)), document(tracked),
                       [{'type': 'bookmark-names', 'version': 1, 'scope': 'redline'},
                        untracked('Supply agreement', 'The supplier delivers the order to the buyer\'s yard.', 'the delivery clause')])


def rebuilt_contents_bookmarks(corpus):
    """Word rebuilds a table of contents and gives each heading a new `_Toc` bookmark, the headings unchanged (Docxodus #1953).

    As the issue reports, Word names a heading's contents bookmark afresh when it rebuilds the table (not captured
    here): the revised document's entries refer
    to `_Toc200` and `_Toc201` (PAGEREF) and its headings carry those bookmarks where the original's carried `_Toc100`
    and `_Toc101`. A bookmark takes no room in the text, so a comparison may find the headings equal; Docxodus
    `99ed626e` then kept only the revised headings' bookmarks, and Reject All of its redline, and the redline's own
    deleted entries, named bookmarks it no longer had. A correct redline records each instruction's change and each
    heading's bookmark change: the original's bookmark deleted, the revised one inserted. The round trips read bookmark
    names and positions; `bookmark-names` also requires the stored redline to have every bookmark its entries name.
    The control rebuilds the table with the same names after the second heading is edited in place."""
    headings = ['Scope of the services', 'Term of the agreement']
    tab = '<w:r><w:tab/></w:r>'
    styles = styles_part(STYLE_TOC)

    def document(names, titles, rev=None, renamed=None, edit=None):
        """`renamed`: the original names, whose change `rev` tracks; `edit`: the second heading's (old, new) words."""
        def label(title, index):
            if rev is not None and edit and index == 1:
                return t('Term of ') + rev.dele(t(edit[0])) + rev.ins(t(edit[1])) + t(' agreement')
            return t(title)
        body = p(t('Contents'))
        for index, (name, title) in enumerate(zip(names, titles)):
            instruction = f' PAGEREF {name} \\h '
            if rev is not None and renamed:
                old = f' PAGEREF {renamed[index]} \\h '
                pageref = ('<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
                           + rev.dele(f'<w:r><w:instrText xml:space="preserve">{escape(old)}</w:instrText></w:r>')
                           + rev.ins(f'<w:r><w:instrText xml:space="preserve">{escape(instruction)}</w:instrText></w:r>')
                           + '<w:r><w:fldChar w:fldCharType="separate"/></w:r>' + t('1') + '<w:r><w:fldChar w:fldCharType="end"/></w:r>')
            else:
                pageref = field(instruction, t('1'))
            body += p((field(CONTENTS_INSTRUCTION, '', end=False) if index == 0 else '') + label(title, index) + tab + pageref,
                      CONTENTS_ENTRY)
        body += p(field('', '', begin=False))
        for index, (name, title) in enumerate(zip(names, titles)):
            start, end = bookmark(True, 10 + index, name), bookmark(False, 10 + index)
            if rev is not None and renamed:
                start = rev.dele(bookmark(True, 20 + index, renamed[index])) + rev.ins(start)
                end = rev.dele(bookmark(False, 20 + index)) + rev.ins(end)
            body += p(start + label(title, index) + end) + p(t(f'Section {index + 1} sets out the {title.split(" ")[0].lower()}.'))
        return dict(body=body + p(t(CLOSING)), styles=styles)

    original, rebuilt = ['_Toc100', '_Toc101'], ['_Toc200', '_Toc201']
    edited = [headings[0], 'Term of this agreement']
    for case_id, kind, right_names, right_titles, description in [
            ('redline-contents-rebuilt-bookmark-names', 'reproducer', rebuilt, headings,
             'The table of contents is rebuilt and each unchanged heading carries a new _Toc bookmark its entry refers to'),
            ('redline-contents-rebuilt-same-names-control', 'control', original, edited,
             'The second heading is edited in place and the table of contents rebuilt with the same _Toc bookmarks')]:
        renamed = original if right_names != original else None
        redline = document(right_names, right_titles, Revisions(), renamed, ('the', 'this') if right_titles != headings else None)
        corpus.compare(case_id, 'bookmarks', kind, 'JSv4/Docxodus#1953', description,
                       document(original, headings), document(right_names, right_titles), redline,
                       [{'type': 'bookmark-names', 'version': 1, 'scope': 'redline'},
                        untracked('Contents', 'Section 1 sets out the scope.', CLOSING)])


HIRE_TERMS = ['Boat hire terms', 'The deposit is paid on the day of booking.', 'The skiff is returned by dusk on the last day.',
              'The oars are counted on return.']


def moved_bookmarks(corpus):
    """The revision has a bookmark on other text than the original, and each endpoint must have it where its document
    does (Docxodus #1957).

    A bookmark takes no room in the text, so a comparison that aligns text says nothing about it. In these shapes
    Docxodus `2600ce65` kept one document's range for both views: the revised one in the two comparisons, the original's
    in the consolidation. A correct redline inserts the revised range and deletes the original's. The round trips compare
    bookmark names and positions. Each control makes the same text edit and leaves the bookmark where it was, once: only
    there does the name stay unique in the stored redline, so only the controls declare `bookmark-names`."""
    once = [{'type': 'bookmark-names', 'version': 1, 'scope': 'redline'}]

    def document(marked, edits, moved=None, rev=None, marker='Bench'):
        """`marked`: the first and last paragraph the bookmark covers; `edits`: {paragraph: (old, new, author)}, tracked
        by `rev`; `moved`: in the redline, the range `marker` gives the bookmark instead."""
        def mark(start, index):
            old, new = (bookmark(start, i, '_RefDeposit') if span and span[0 if start else 1] == index else ''
                        for i, span in ((1, marked), (2, moved)))
            if not moved:
                return old
            return (rev.dele(old, marker) if old else '') + (rev.ins(new, marker) if new else '')

        def words(index, text):
            if index not in edits:
                return t(text)
            old, new, author = edits[index]
            head, tail = text.split(old)
            return t(head) + (rev.dele(t(old), author) + rev.ins(t(new), author) if rev else t(new)) + t(tail)
        return dict(body=''.join(p(mark(True, i) + words(i, text) + mark(False, i)) for i, text in enumerate(HIRE_TERMS)) + p(t(CLOSING)))

    dusk, oars = {2: ('dusk', 'noon', 'Bench')}, {3: ('counted', 'checked', 'Bench')}
    for case_id, edits, moved, label, unchanged in [
            ('redline-bookmark-moved-to-edited-clause', dusk, (2, 2), 'moves to the next clause, one word of which is replaced', 3),
            ('redline-bookmark-grown-into-next-clause', oars, (1, 2), 'grows into the next clause, and one word of a later clause is replaced', 2)]:
        for control in (False, True):
            after = (1, 1) if control else moved
            corpus.compare(case_id + ('-control' if control else ''), 'bookmarks', 'control' if control else 'reproducer', 'JSv4/Docxodus#1957',
                           "A clause's bookmark " + (label if not control else 'stays, and one word of a later clause is replaced'),
                           document((1, 1), {}), document(after, edits),
                           document((1, 1), edits, None if control else moved, Revisions()),
                           [untracked(HIRE_TERMS[0], HIRE_TERMS[1], HIRE_TERMS[unchanged], CLOSING)] + (once if control else []))

    oars = {3: ('counted', 'checked', 'Reviewer1')}
    for control in (False, True):
        case_id = 'redline-consolidate-bookmark-moved' + ('-control' if control else '')
        after = (1, 1) if control else (2, 2)
        second = {0: ('hire', 'loan', 'Reviewer2')}
        base, one, two, merged = (corpus.file(case_id, role, **document(marked, edits)) for role, marked, edits in [
            ('base', (1, 1), {}), ('reviewer1', (1, 1), oars), ('reviewer2', after, second), ('merged', after, oars | second)])
        authored = corpus.file(case_id, 'authored-redline', **document((1, 1), oars | second, None if control else after, Revisions(), 'Reviewer2'))
        corpus.add(case_id, 'consolidate', 'control' if control else 'reproducer', 'JSv4/Docxodus#1957',
                   'Two reviewers: the first rewords the last clause, the second rewords the title and '
                   + ('leaves a clause\'s bookmark where it is' if control else 'moves a clause\'s bookmark to the next clause'), 'consolidate',
                   [dict(base, role='base'), dict(one, role='reviewer', author='Reviewer1'), dict(two, role='reviewer', author='Reviewer2')],
                   {'accepted': merged, 'rejected': base}, authored, [untracked(HIRE_TERMS[1], HIRE_TERMS[2], CLOSING)] + (once if control else []))


NOTICE = ['Notice runs from the day of posting.', 'It ends at noon on the last day.']


def restyled_deleted_endings(corpus):
    """A paragraph mark deleted with tracking on, beside a pending change of a paragraph's style (JSv4/Docxodus#2022).

    Two paragraphs, both styled Clause; the first one's mark is deleted. In the first two reproducers the second paragraph
    was restyled from Term and its text is deleted too. Its `w:pPrChange` is stored between the mark and the text, and
    Docxodus `88c348cf` listed three changes where a reviewer made two. In the third reproducer the first paragraph was
    restyled. Accepting the deletion alone joins it to the second, and `88c348cf` dropped the restyling with it, so
    rejecting what was left did not give Term back. The controls are the same documents without the restyling, and with
    it on the second paragraph, whose properties the joined paragraph always had."""
    styles = styles_part(''.join(f'<w:style w:type="paragraph" w:customStyle="1" w:styleId="{name}"><w:name w:val="{name}"/>'
                                 f'<w:basedOn w:val="Normal"/><w:pPr>{props}</w:pPr></w:style>'
                                 for name, props in (('Clause', '<w:ind w:left="720"/>'), ('Term', '<w:jc w:val="right"/>'))))

    def styled(name):
        return f'<w:pStyle w:val="{name}"/>'

    def source(restyled, struck):
        """`restyled`: the paragraph with a pending change from Term; `struck`: whether the second one's text is deleted."""
        rev = Revisions()
        body = ''
        for index, text in enumerate(NOTICE):
            mark = f'<w:rPr>{rev.mark("del")}</w:rPr>' if index == 0 else ''
            change = f'<w:pPrChange {rev.attrs(AUTHOR)}><w:pPr>{styled("Term")}</w:pPr></w:pPrChange>' if index == restyled else ''
            body += f'<w:p><w:pPr>{styled("Clause")}{mark}{change}</w:pPr>{rev.dele(t(text)) if index and struck else t(text)}</w:p>'
        return body

    everything = {way: {'version': 1, 'resolution': way + '-all'} for way in ('accept', 'reject')}
    deletion_first = {'version': 2, 'accept': 'delete', 'then': 'reject-all'}
    joined = lambda style: p(t(NOTICE[0]), styled(style))
    cases = [
        ('redline-deleted-ending-restyled-accept', 1, True, everything['accept'], joined('Clause'), 2, 'accept-all'),
        ('redline-deleted-ending-restyled-reject', 1, True, everything['reject'], p(t(NOTICE[0]), styled('Clause')) + p(t(NOTICE[1]), styled('Term')), 2,
         'reject-all'),
        ('redline-deleted-mark-restyled-paragraph', 0, True, deletion_first, joined('Term'), 2, 'accept the deletion, then reject-all'),
    ]
    controls = [
        (None, True, joined('Clause'), 1), (None, True, ''.join(p(t(text), styled('Clause')) for text in NOTICE), 1),
        (1, False, p(''.join(map(t, NOTICE)), styled('Term')), 2),
    ]
    what = {(1, True): 'a deletion from a paragraph mark through the next paragraph, which was also restyled',
            (None, True): 'the same deletion, nothing restyled',
            (0, True): 'the same deletion, the paragraph before the mark restyled',
            (1, False): 'a deleted paragraph mark, the paragraph after it restyled'}
    for (case_id, restyled, struck, resolve, expected, count, way), control in zip(cases, controls):
        for suffix, kind, (restyled, struck, expected, count) in (('', 'reproducer', (restyled, struck, expected, count)),
                                                                  ('-control', 'control', control)):
            name = case_id + suffix
            tracked = corpus.file(name, 'source', body=source(restyled, struck), styles=styles)
            result = corpus.file(name, 'expected', body=expected, styles=styles)
            authored = corpus.file(name, 'authored-output', body=expected, styles=styles)
            corpus.add(name, 'revisions', kind, 'JSv4/Docxodus#2022',
                       f'{way[0].upper() + way[1:]}: {what[restyled, struck]}; {count} listed change{"s" if count > 1 else ""}',
                       'revision-resolve', [dict(tracked, role='source')], {'output': result}, authored,
                       [{'type': 'revision-count', 'version': 1, 'scope': 'output', 'max': 0}])
            corpus.cases[-1]['revisionResolve'] = resolve
            corpus.cases[-1]['resolutionReview'] = {'version': 1, 'beforeCount': count, 'supported': True, 'resolutionSuccess': True}
            corpus.cases[-1]['revisionRegistry'] = {'version': 1, 'count': 0}


MOORING = ['Show the harbour pass at the gate.', 'Moor on the east quay.', 'Leave before the evening tide.']


def reformatted_insertions(corpus):
    """An inserted or moved paragraph, or an inserted table row, whose mark also has a pending formatting change
    (JSv4/Docxodus#2024).

    The insertion or move is stored beside the `w:rPrChange` or `w:trPrChange`, not in the properties that change stores.
    `RevisionProcessor.RejectRevisions` in Docxodus `88c348cf` put the stored properties in place of all of them, lost
    the insertion with the rest, and left an empty paragraph or row. Each document is authored from the original it was
    made from, so rejecting everything must give that original. The controls have the same formatting, not tracked."""
    def change(rev, name, stored=''):
        return f'<w:{name}Change {rev.attrs(AUTHOR)}><w:{name}>{stored}</w:{name}></w:{name}Change>'

    def moved(rev, side, text, mark=''):
        """One half of a named move of a whole paragraph: `side` is From or To."""
        attributes = rev.attrs(AUTHOR)
        identifier = attributes.split('"')[1]
        return (p(f'<w:move{side}RangeStart {attributes} w:name="move1"/><w:move{side} {rev.attrs(AUTHOR)}>{t(text)}</w:move{side}>',
                  mark=rev.mark('move' + side) + mark) + f'<w:move{side}RangeEnd w:id="{identifier}"/>')

    def berths(rows):
        borders = ''.join(f'<w:{edge} w:val="single" w:sz="4" w:space="0" w:color="auto"/>' for edge in ('top', 'left', 'bottom', 'right', 'insideH'))
        return (f'<w:tbl><w:tblPr><w:tblBorders>{borders}</w:tblBorders></w:tblPr><w:tblGrid><w:gridCol w:w="4000"/></w:tblGrid>'
                + ''.join(f'<w:tr>{properties}<w:tc><w:tcPr><w:tcW w:w="4000" w:type="dxa"/></w:tcPr>{content}</w:tc></w:tr>'
                          for properties, content in rows) + '</w:tbl>' + p(t(CLOSING)))

    first, second, third = (p(t(text)) for text in MOORING)
    for control in (False, True):
        def tracked(rev, name):
            return '' if control else change(rev, name)
        rev = Revisions()
        inserted = first + p(rev.ins(t(MOORING[1])), mark=rev.mark('ins') + '<w:b/>' + tracked(rev, 'rPr')) + third
        rev = Revisions()
        moves = moved(rev, 'From', MOORING[1]) + first + moved(rev, 'To', MOORING[1], '<w:b/>' + tracked(rev, 'rPr')) + third
        rev = Revisions()
        row = berths([('', first), (f'<w:trPr><w:cantSplit/>{rev.mark("ins")}{tracked(rev, "trPr")}</w:trPr>',
                                    p(rev.ins(t(MOORING[1])), mark=rev.mark('ins')))])
        for case_id, what, before, source in [
                ('inserted-paragraph-reformatted', 'an inserted paragraph whose mark was made bold', first + third, inserted),
                ('moved-paragraph-reformatted', 'a moved paragraph whose mark was made bold at its new place', second + first + third, moves),
                ('inserted-row-reformatted', 'an inserted table row then kept on one page', berths([('', first)]), row)]:
            name = 'redline-reject-' + case_id + ('-control' if control else '')
            document, original = corpus.file(name, 'tracked', body=source), corpus.file(name, 'original', body=before)
            corpus.add(name, 'revisions', 'control' if control else 'reproducer', 'JSv4/Docxodus#2024',
                       f'Rejecting {what}, that formatting {"not " if control else ""}tracked as a change', 'reject',
                       [dict(document, role='input')], {'output': original}, original,
                       [{'type': 'revision-count', 'version': 1, 'scope': 'output', 'max': 0}, paragraph_count(before.count('<w:p>'), 'output')])


def deleted_moved_tables(corpus):
    """A table moved with tracking on whose moved copy was then deleted, rejected in the session (JSv4/Docxodus#2025).

    A row can be marked inserted or deleted, not moved. In Word's own files the rows of such a copy carry only `w:del`, and
    the range of the move, which starts in the paragraph before the table and ends as the table's last child, is the one record
    that they came with it. `DocxSession.RejectAllRevisions` in Docxodus `78a13854` kept the rows, because their deletion was
    rejected, and removed their text, because the move was: an empty table stayed. The controls are a copy that was not
    deleted, and text moved into the empty rows of a table that was there, which must stay."""
    borders = ''.join(f'<w:{edge} w:val="single" w:sz="4" w:space="0" w:color="auto"/>' for edge in ('top', 'left', 'bottom', 'right', 'insideH'))

    def table(rows, last=''):
        return (f'<w:tbl><w:tblPr><w:tblBorders>{borders}</w:tblBorders></w:tblPr><w:tblGrid><w:gridCol w:w="4000"/></w:tblGrid>'
                + ''.join(f'<w:tr>{f"<w:trPr>{mark}</w:trPr>" if mark else ""}<w:tc><w:tcPr><w:tcW w:w="4000" w:type="dxa"/></w:tcPr>{cell}</w:tc></w:tr>'
                          for mark, cell in rows) + last + '</w:tbl>')

    def moved(rev, side, text, deleted=False):
        """Text at one end of the move: `side` is From or To."""
        return f'<w:move{side} {rev.attrs(AUTHOR)}>{rev.dele(t(text)) if deleted else t(text)}</w:move{side}>' if text else ''

    def moved_table(side, before, texts, mark):
        """The paragraph `before` and the table of `texts` after it, as Word writes one end of a table's move."""
        rev = Revisions(100 if side == 'From' else 200)
        attributes = rev.attrs(AUTHOR)
        deleted = side == 'To' and mark == 'del'
        return (p(t(before) + f'<w:move{side}RangeStart {attributes} w:name="move1"/>')
                + table([(rev.mark(mark), p(moved(rev, side, text, deleted), mark=rev.mark(mark))) for text in texts],
                        f'<w:move{side}RangeEnd w:id="{attributes.split(chr(34))[1]}"/>'))

    def put_into_empty_rows(texts):
        """Three empty rows into which three paragraphs were moved, the rows then deleted, and those paragraphs."""
        rev = Revisions()
        to, source = rev.attrs(AUTHOR), rev.attrs(AUTHOR)
        end = lambda side, attributes: f'<w:move{side}RangeEnd w:id="{attributes.split(chr(34))[1]}"/>'
        last = len(texts) - 1
        cells = [p((f'<w:moveToRangeStart {to} w:name="move1"/>' if index == 0 else '') + moved(rev, 'To', text, True)
                   + (end('To', to) if index == last else ''), mark=rev.mark('del')) for index, text in enumerate(texts)]
        return (table([(rev.mark('del'), cell) for cell in cells]),
                f'<w:moveFromRangeStart {source} w:name="move1"/>'
                + ''.join(p(moved(rev, 'From', text), mark=rev.mark('moveFrom')) for text in texts) + end('From', source))

    first, second, third = MOORING
    berths, sparse, closing = ['Berth one', 'Berth two'], ['Berth one', '', 'Berth three'], p(t(CLOSING))
    whole = lambda texts: table([('', p(t(text)) if text else p()) for text in texts])
    filled, emptied = put_into_empty_rows(MOORING)
    cases = [
        ('deleted-table-copy', 'reproducer', 'a table moved down whose moved copy was then deleted',
         moved_table('From', first, berths, 'del') + moved_table('To', second, berths, 'del') + closing,
         p(t(first)) + whole(berths) + p(t(second)) + closing, 3),
        ('deleted-table-copy-control', 'control', 'a table moved down whose moved copy was kept',
         moved_table('From', first, berths, 'del') + moved_table('To', second, berths, 'ins') + closing,
         p(t(first)) + whole(berths) + p(t(second)) + closing, 3),
        ('deleted-table-copy-above', 'reproducer', 'a table with an empty row, moved up, whose moved copy was then deleted',
         moved_table('To', first, sparse, 'del') + moved_table('From', second, sparse, 'del') + closing,
         p(t(first)) + p(t(second)) + whole(sparse) + closing, 3),
        ('deleted-table-copy-above-control', 'control', 'text moved into the empty rows of a table that was then deleted',
         p(t('Harbour rules')) + filled + p(t('To be sorted:')) + emptied + closing,
         p(t('Harbour rules')) + whole([''] * 3) + p(t('To be sorted:')) + ''.join(p(t(text)) for text in MOORING) + closing, 2),
    ]
    for case_id, kind, what, source, before, count in cases:
        name = 'redline-reject-' + case_id
        document, original = corpus.file(name, 'tracked', body=source), corpus.file(name, 'original', body=before)
        corpus.add(name, 'revisions', kind, 'JSv4/Docxodus#2025', f'Rejecting {what}', 'revision-resolve',
                   [dict(document, role='source')], {'output': original}, original,
                   [{'type': 'revision-count', 'version': 1, 'scope': 'output', 'max': 0}, paragraph_count(before.count('<w:p>'), 'output')])
        corpus.cases[-1]['revisionResolve'] = {'version': 1, 'resolution': 'reject-all'}
        corpus.cases[-1]['resolutionReview'] = {'version': 1, 'beforeCount': count, 'supported': True, 'resolutionSuccess': True}
        corpus.cases[-1]['revisionRegistry'] = {'version': 1, 'count': 0}


def respelled_spaces(corpus):
    """A space between two words that became a no-break space (JSv4/Docxodus#2033).

    Docxodus matches the two spaces by default, so the words around them stay matched, but the redline must still give back
    each document's own space. Docxodus `eb32fa82` did that by deleting and inserting the whole run of matched text, here the
    whole paragraph. Accepting and rejecting were right, so `untracked-text` carries the requirement: the words beside the space
    are untracked. `revision-count` only keeps the change from being cut into more pieces. In the second reproducer a word at the other end
    of the paragraph changes too. The control changes that word alone."""
    nbsp = '\u00a0'
    start, middle, end, closing = 'The pilot boat meets every ship at buoy', '12 and leads it to the', ' quay before dark.', p(t(CLOSING))
    cases = [
        ('respelled-space', 'reproducer', 'A space between two words that became a no-break space', True, False),
        ('respelled-space-beside-edit', 'reproducer', 'A space that became a no-break space, and a word that changed further on', True, True),
        ('respelled-space-control', 'control', 'A word that changed, every space the same', False, True)]
    for case_id, kind, what, respelled, edited in cases:
        rev = Revisions()

        def change(before, after, changed):
            return rev.dele(t(before)) + rev.ins(t(after)) if changed else t(before)

        corpus.compare('redline-' + case_id, 'revisions', kind, 'JSv4/Docxodus#2033', what,
                       {'body': p(t(f'{start} {middle} east{end}')) + closing},
                       {'body': p(t(f'{start}{nbsp if respelled else " "}{middle} {"west" if edited else "east"}{end}')) + closing},
                       {'body': p(t(start) + change(' ', nbsp, respelled) + t(middle + ' ') + change('east', 'west', edited) + t(end)) + closing},
                       [untracked(start, middle, end.strip(), CLOSING), paragraph_count(2),
                        {'type': 'revision-count', 'version': 1, 'scope': 'redline', 'max': 2 * (respelled + edited)}])


def inline_control_edges(corpus):
    """Words added or removed just before an inline content control that starts with a space (JSv4/Docxodus#2034).

    The words bring a space of their own, so the space at the control's edge can be matched with it. Docxodus `fa616acd` then
    wrote the control with the kept text on one side and with the edit on the other. With words added, rejecting lost the
    control's text; with words removed, accepting left an empty control and rejecting wrote the text twice. In the control case
    the space stands outside the content control. The added words and their space may be two revisions beside each other."""
    def control(text):
        return ('<w:sdt><w:sdtPr><w:tag w:val="Term"/><w:id w:val="2034"/></w:sdtPr><w:sdtContent>'
                + t(text) + '</w:sdtContent></w:sdt>')
    start, added, end, closing = 'The mooring fee falls due', ' on demand', ' at the quay office.', p(t(CLOSING))
    cases = [
        ('control-edge-insertion', 'reproducer', 'Words added before an inline content control that starts with a space', True, False),
        ('control-edge-deletion', 'reproducer', 'Words removed before an inline content control that starts with a space', True, True),
        ('control-edge-control', 'control', 'Words added before an inline content control, the space outside it', False, False)]
    for case_id, kind, what, inside, removed in cases:
        rev, space = Revisions(), '' if inside else ' '
        held = control(' weekly' if inside else 'weekly')

        def body(words):
            return {'body': p(t(start) + words + (t(space) if space else '') + held + t(end)) + closing}

        corpus.compare('redline-' + case_id, 'revisions', kind, 'JSv4/Docxodus#2034', what,
                       body(t(added) if removed else ''), body('' if removed else t(added)),
                       body(rev.dele(t(added)) if removed else rev.ins(t(added))),
                       [untracked(start, 'weekly', end.strip(), CLOSING), paragraph_count(2),
                        {'type': 'revision-count', 'version': 1, 'scope': 'redline', 'max': 2}])


def empty_controls_and_equation_links(corpus):
    """An empty inline content control between two replaced words, and a link that holds only an equation (JSv4/Docxodus#2040).

    An empty control gives a comparison nothing to match. Docxodus `d267e3cc` wrote it with the deleted words and again with the
    inserted ones, so accepting and rejecting each gave two. In its control case only the word before the content control changes.
    The space between the two replaced words may be replaced with them, each word and space a revision of its own.
    It also left a link that holds only an equation out of the redline, although nothing in the link changed: a comparison first
    accepts the changes its inputs already have, and that step dropped such a link. In its control case the link holds a word too."""
    def change(rev, old, new):
        return rev.dele(t(old)) + rev.ins(t(new))

    closing = p(t(CLOSING))
    empty = '<w:sdt><w:sdtPr><w:tag w:val="Berth"/><w:id w:val="2040"/></w:sdtPr><w:sdtContent/></w:sdt>'
    for case_id, kind, what, after in [
            ('empty-control-between-edits', 'reproducer', 'The words on both sides of an empty inline content control replaced', ('morning', 'evening')),
            ('empty-control-between-edits-control', 'control', 'Only the word before an empty inline content control replaced', ('morning', 'morning'))]:
        rev = Revisions()

        def body(first, second):
            return {'body': p(t('Moor the ') + first + t(' ') + empty + second + t(' tide at the north quay.')) + closing}

        edited = after[0] != after[1]
        corpus.compare('redline-' + case_id, 'revisions', kind, 'JSv4/Docxodus#2040', what,
                       body(t('barge'), t(after[0])), body(t('ferry'), t(after[1])),
                       body(change(rev, 'barge', 'ferry'), change(rev, *after) if edited else t(after[0])),
                       [untracked('Moor the', 'tide at the north quay.', CLOSING), paragraph_count(2),
                        {'type': 'revision-count', 'version': 1, 'scope': 'redline', 'max': 6 if edited else 2}])

    equation = '<m:oMath><m:r><m:t>d=3</m:t></m:r></m:oMath>'
    closing = p('<w:bookmarkStart w:id="1" w:name="Depth"/>' + t(CLOSING) + '<w:bookmarkEnd w:id="1"/>')
    for case_id, kind, what, word in [
            ('equation-link-beside-edit', 'reproducer', 'A word replaced beside a link that holds only an equation', ''),
            ('equation-link-beside-edit-control', 'control', 'A word replaced beside a link that holds a word and an equation', 'depth ')]:
        rev, link = Revisions(), '<w:hyperlink w:anchor="Depth">' + (t(word) if word else '') + equation + '</w:hyperlink>'

        def body(changed):
            return {'body': p(t('The ') + changed + t(' needs ') + link + t(' at low water.')) + closing}

        corpus.compare('redline-' + case_id, 'revisions', kind, 'JSv4/Docxodus#2040', what,
                       body(t('barge')), body(t('ferry')), body(change(rev, 'barge', 'ferry')),
                       [untracked('The', 'needs', 'at low water.', CLOSING), paragraph_count(2),
                        {'type': 'revision-count', 'version': 1, 'scope': 'redline', 'max': 2}])


def renumbered_pictures(corpus):
    """A figure removed before a picture, whose two ids are renumbered in the revised document.

    A picture has two ids: `wp:docPr/@id`, one per drawing in the document, and `pic:cNvPr/@id`, its own id inside the
    graphic. After a figure before it was removed, one real Word document numbered the picture that followed one lower in
    both; this was not reproduced in a controlled Word session. Docxodus `fa616acd` ignored the first id when it compared
    drawings and kept the second, so it deleted the unchanged picture and inserted it again. Accepting and rejecting are right
    either way, so `revision-count` carries the requirement: the removed figure, its run and its paragraph mark, is the only
    change. The control also changes the picture's image, which the comparison must mark; `inline-trees` reads each side's
    images by their bytes."""
    figure, picture, changed = (png(8, 8, lambda x, y, rgb=rgb: rgb) for rgb in ((0x22, 0x66, 0x88), (176, 64, 32), (0, 128, 128)))
    images = {'rFigure': figure, 'rPicture': picture, 'rChanged': changed}
    hashes = {rid: hashlib.sha256(payload).hexdigest() for rid, payload in images.items()}
    intro = 'The harbour office posts two plans at the gate.'

    def drawing(number, name, rid):
        return ('<w:r><w:drawing xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
                'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
                f'<wp:inline><wp:extent cx="914400" cy="457200"/><wp:docPr id="{number}" name="{name}"/><a:graphic>'
                '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic>'
                f'<pic:nvPicPr><pic:cNvPr id="{number}" name="{name}"/><pic:cNvPicPr/></pic:nvPicPr>'
                f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
                '<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="914400" cy="457200"/></a:xfrm>'
                '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>'
                '</wp:inline></w:drawing></w:r>')

    def document(body, *rids):
        return {'body': p(t(intro)) + body + p(t(CLOSING)),
                'relations_extra': [(rid, 'image', f'media/{rid[1:].lower()}.png') for rid in rids],
                'content_types_extra': '<Default Extension="png" ContentType="image/png"/>',
                'extra_parts': {f'word/media/{rid[1:].lower()}.png': images[rid] for rid in rids}}

    removed, kept = drawing(1, 'Harbour map', 'rFigure'), drawing(2, 'Quay plan', 'rPicture')
    assets = ('All text is generated here. word/media/*.png are original single-colour 8x8 PNG squares written by fixtures.png '
              'in this function; no other images or embedded font files')
    for control in (False, True):
        rev = Revisions()
        revised = drawing(1, 'Quay plan', 'rChanged' if control else 'rPicture')
        left, right = p(removed) + p(kept), p(revised)
        tracked = p(rev.dele(removed), mark=rev.mark('del')) + (
            p(rev.dele(kept), mark=rev.mark('del')) + p(rev.ins(revised.replace('<wp:docPr id="1"', '<wp:docPr id="3"')), mark=rev.mark('ins')) if control else p(kept))
        checks = [untracked(intro, CLOSING)]
        if control:
            checks += [{'type': 'inline-trees', 'version': 1, 'scope': scope, 'name': 'drawing',
                        'trees': [ET.tostring(e, encoding='unicode') for e in
                                  ET.fromstring(f'<root {NAMESPACES}>{content}</root>').iter(f'{{{W}}}drawing')],
                        'images': hashes} for scope, content in (('rejected', left), ('accepted', right))]
        else:
            checks.append({'type': 'revision-count', 'version': 1, 'scope': 'redline', 'max': 2})
        corpus.compare('redline-renumbered-picture' + ('-control' if control else ''), 'revisions',
                       'control' if control else 'reproducer', None,
                       'A figure removed before a picture ' + ('whose image changed' if control else 'that did not change')
                       + ', both of whose ids the revised document numbers one lower',
                       document(left, 'rFigure', 'rPicture'), document(right, 'rChanged' if control else 'rPicture'),
                       document(tracked, 'rFigure', 'rPicture', *(['rChanged'] if control else [])), checks, assets=assets)
