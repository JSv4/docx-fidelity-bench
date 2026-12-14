"""The benchmark's own tracked-change engine and semantic document views.

Nothing here is derived from a comparison product. `resolve` applies ECMA-376 Part 1 §17.13.5
revision markup to parsed WordprocessingML parts: accepting keeps insertions and drops deletions,
rejecting does the reverse, and both drop property-change records or restore their prior
properties. `view` reads a package (or resolved parts) into a declared, normalized semantic view:
per story, the ordered blocks with their container path, paragraph style and an inline token
stream of text, field characters, bookmark and comment markers and note references. Formatting
other than the paragraph style is outside view version 1.
"""
from __future__ import annotations

import copy
import posixpath
import re
import zipfile
import xml.etree.ElementTree as ET

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
M = 'http://schemas.openxmlformats.org/officeDocument/2006/math'
W14 = 'http://schemas.microsoft.com/office/word/2010/wordml'
W15 = 'http://schemas.microsoft.com/office/word/2012/wordml'
MC = 'http://schemas.openxmlformats.org/markup-compatibility/2006'
FALLBACK = '{' + MC + '}Fallback'
REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
VIEW_VERSION = 1


def w(name):
    return '{' + W + '}' + name


def m(name):
    return '{' + M + '}' + name


WRAPPERS = {w('ins'), w('del'), w('moveFrom'), w('moveTo')}
# A revision element under these parents marks its owner (a paragraph mark, a math run, a row or a
# numbering reference) rather than wrapping content.
MARKER_PARENTS = {w('rPr'), w('trPr'), w('numPr')}
CHANGES = {w(n) for n in ('rPrChange', 'pPrChange', 'sectPrChange', 'tblPrChange', 'trPrChange',
                          'tcPrChange', 'tblGridChange', 'tblPrExChange', 'numberingChange')}
CELL_MARKERS = {w('cellIns'), w('cellDel'), w('cellMerge')}
RANGE_REVISIONS = {w(n) for n in ('moveFromRangeStart', 'moveFromRangeEnd', 'moveToRangeStart', 'moveToRangeEnd',
                                  'customXmlInsRangeStart', 'customXmlInsRangeEnd', 'customXmlDelRangeStart',
                                  'customXmlDelRangeEnd', 'customXmlMoveFromRangeStart', 'customXmlMoveFromRangeEnd',
                                  'customXmlMoveToRangeStart', 'customXmlMoveToRangeEnd')}
BLOCK_MARKERS = {w(n) for n in ('bookmarkStart', 'bookmarkEnd', 'commentRangeStart', 'commentRangeEnd', 'permStart', 'permEnd')}
RUNS = {w('r'), m('r')}
REMOVED = {'accept': {w('del'), w('moveFrom')}, 'reject': {w('ins'), w('moveTo')}}
CELL_REMOVED = {'accept': w('cellDel'), 'reject': w('cellIns')}
# Story parts whose content the engine resolves, by relationship type from the main document.
STORY_TYPES = ('header', 'footer', 'footnotes', 'endnotes', 'comments')
MARK_REMOVED = '{urn:docx-fidelity-bench}markRemoved'
# Set on each hyperlink that has content before resolution, so only one the resolution empties is removed.
HAD_CONTENT = '{urn:docx-fidelity-bench}hadContent'

# ISO/IEC 29500 Strict packages spell the same names under purl.oclc.org URIs. The engine reads them
# under the Transitional names it matches, so either conformance class is resolved and viewed alike.
# The extendedProperties type precedes the relationships prefix it starts with: Transitional
# hyphenates that one name.
STRICT_URIS = ((b'http://purl.oclc.org/ooxml/officeDocument/relationships/extendedProperties', (REL + 'extended-properties').encode()),
               (b'http://purl.oclc.org/ooxml/wordprocessingml/main', W.encode()),
               (b'http://purl.oclc.org/ooxml/officeDocument/relationships', REL.rstrip('/').encode()),
               (b'http://purl.oclc.org/ooxml/officeDocument/math', M.encode()))


def _transitional(data):
    for strict, transitional in STRICT_URIS:
        data = data.replace(strict, transitional)
    return data


class Package:
    """A read-only OOXML package: raw members, relationships and the main story parts."""

    def __init__(self, source):
        if isinstance(source, dict):
            self.members = dict(source)
        else:
            with zipfile.ZipFile(source) as archive:
                self.members = {name: archive.read(name) for name in archive.namelist()}
        self.members = {name: _transitional(data) if name.endswith(('.xml', '.rels')) else data
                        for name, data in self.members.items()}
        root_rels = self.relationships('')
        mains = [target for kind, target in root_rels.values() if kind == 'officeDocument']
        if len(mains) != 1 or mains[0] not in self.members:
            raise ValueError('Package has no unique main document part')
        self.main = mains[0]
        self.main_rels = self.relationships(self.main)

    def relationships(self, part):
        folder, name = posixpath.split(part)
        path = posixpath.join(folder, '_rels', name + '.rels')
        if path not in self.members:
            return {}
        result = {}
        for item in ET.fromstring(self.members[path]):
            if item.get('TargetMode') == 'External':
                continue
            target = item.get('Target', '')
            target = target[1:] if target.startswith('/') else posixpath.normpath(posixpath.join(folder, target))
            result[item.get('Id')] = (item.get('Type', '').rsplit('/', 1)[-1], target)
        return result

    def xml(self, name):
        return ET.fromstring(self.members[name])

    def story_parts(self):
        """The main part and every story part it relates to, as freshly parsed trees."""
        parts = {self.main: self.xml(self.main)}
        for kind, target in self.main_rels.values():
            if kind in STORY_TYPES and target in self.members and target not in parts:
                parts[target] = self.xml(target)
        return parts


# ---------------------------------------------------------------------------------------------
# Accept / reject engine
# ---------------------------------------------------------------------------------------------

def _policy(mode, author=None):
    """The resolution each revision record takes: one mode for all, or accept one author's only."""
    if author is None:
        return lambda record: mode
    return lambda record: 'accept' if record.get(w('author')) == author else 'reject'


def _removes(record, policy):
    return record.tag in REMOVED[policy(record)]


def _marked(element, policy):
    """Whether a run, row or paragraph mark carries a revision marker that removes its owner."""
    holder = element.find(w('rPr')) if element.tag in RUNS else element.find(w('trPr'))
    return holder is not None and any(child.tag in WRAPPERS and _removes(child, policy) for child in holder)


def _removed_custom_xml(root, policy):
    """Find envelopes whose opening and closing tags are both removed by markup ranges.

    ECMA-376 §17.13.5.5/7/9/11 ranges apply to XML tags, independently of their payload.
    Event positions allow one enclosing range or separate ranges crossing each boundary.
    Partial tag removal needs tree reconstruction that this engine does not implement.
    """
    positions, starts, ends = {}, {}, {}
    clock = 0

    def visit(element):
        nonlocal clock
        opening = clock
        clock += 1
        tag = element.tag
        if tag in RANGE_REVISIONS and tag.startswith(w('customXml')):
            start = tag.endswith('Start')
            key = (tag[:-5] if start else tag[:-3], element.get(w('id')))
            records = starts if start else ends
            if key[1] is None or (start and key in records):
                raise ValueError('Invalid custom-XML revision range identity')
            records.setdefault(key, (opening, element))
        for child in element:
            visit(child)
        positions[element] = (opening, clock)
        clock += 1

    visit(root)
    removed_ranges = []
    for key, (opening, record) in starts.items():
        if key not in ends or ends[key][0] <= opening:
            raise ValueError('Unmatched custom-XML revision range')
        kind = key[0].removeprefix(w('customXml')).removesuffix('Range')
        if w(kind[0].lower() + kind[1:]) in REMOVED[policy(record)]:
            removed_ranges.append((opening, ends[key][0]))
    removed = set()
    for element, boundaries in positions.items():
        if element.tag != w('customXml'):
            continue
        covered = [any(start < boundary < end for start, end in removed_ranges) for boundary in boundaries]
        if any(covered) and not all(covered):
            raise ValueError('Partial custom-XML tag removal is unsupported')
        if all(covered):
            removed.add(element)
    return removed


def _control_marks(element):
    """Revision marks on a math object's control character (m:*Pr/m:ctrlPr), with the deletion nested
    in an inserted one. Word resolves the whole object, text included, by these marks alone:
    measured in Word 2024 for Docxodus #1189 (docs/results/math-control-revisions)."""
    if not element.tag.startswith('{' + M + '}'):
        return
    for properties in element:
        if properties.tag.startswith('{' + M + '}') and properties.tag.endswith('Pr'):
            for mark in properties.iterfind(m('ctrlPr') + '/*'):
                if mark.tag in (w('ins'), w('del')):
                    yield mark
                    yield from mark.iterfind(w('del'))


def _resolve_content(element, policy, removed_xml):
    kept = []
    for child in list(element):
        tag = child.tag
        if any(_removes(mark, policy) for mark in _control_marks(child)):
            continue
        if tag in WRAPPERS and element.tag not in MARKER_PARENTS:
            if not _removes(child, policy):
                _resolve_content(child, policy, removed_xml)
                kept.extend(list(child))
            continue
        if tag in RANGE_REVISIONS:
            continue
        if tag in RUNS and _marked(child, policy):
            continue
        if tag == w('tr') and _marked(child, policy):
            continue
        if tag == w('tc'):
            properties = child.find(w('tcPr'))
            markers = [c for c in properties if c.tag in (w('cellIns'), w('cellDel'))] if properties is not None else []
            if any(CELL_REMOVED[policy(c)] == c.tag for c in markers):
                continue
        if tag == w('p'):
            mark = child.find(w('pPr') + '/' + w('rPr'))
            if mark is not None and any(item.tag in WRAPPERS and _removes(item, policy) for item in mark):
                child.set(MARK_REMOVED, '1')
        _resolve_content(child, policy, removed_xml)
        if child in removed_xml:
            kept.extend(c for c in child if c.tag != w('customXmlPr'))
            continue
        if tag in MARKER_PARENTS or tag == w('tcPr'):
            for item in [c for c in child if c.tag in WRAPPERS or c.tag in CELL_MARKERS]:
                child.remove(item)
        kept.append(child)
    element[:] = kept


def _resolve_properties(element, policy):
    retained = {w('pPr'): (w('rPr'), w('sectPr')), w('sectPr'): (w('headerReference'), w('footerReference'))}
    for parent in list(element.iter()):
        for change in [c for c in parent if c.tag in CHANGES]:
            parent.remove(change)
            # A numbering change records its prior numbering in attributes only; it is dropped.
            if policy(change) != 'reject' or change.tag == w('numberingChange'):
                continue
            prior = list(change)[0] if len(change) else None
            keep = [c for c in parent if c.tag in retained.get(parent.tag, ())]
            restored = list(prior) if prior is not None else []
            parent[:] = restored + keep


def _content(paragraph):
    return [c for c in paragraph if c.tag != w('pPr')]


def _merge_paragraphs(container, story_root, body):
    for child in container:
        _merge_paragraphs(child, story_root, body)
    children = list(container)
    index = 0
    changed = False
    while index < len(children):
        paragraph = children[index]
        if paragraph.tag != w('p') or paragraph.get(MARK_REMOVED) is None:
            index += 1
            continue
        following = index + 1
        while following < len(children) and children[following].tag in BLOCK_MARKERS:
            following += 1
        if following < len(children) and children[following].tag == w('p'):
            target = children[following]
            properties = target.find(w('pPr'))
            moved = _content(paragraph) + children[index + 1:following] + _content(target)
            target[:] = ([properties] if properties is not None else []) + moved
            del children[index:following]
            changed = True
            continue
        paragraphs = [c for c in children if c.tag == w('p')]
        final_body = container is body and paragraph is paragraphs[-1]
        sole = container.tag in (w('tc'), w('footnote'), w('endnote'), w('comment'), w('hdr'), w('ftr')) and len(paragraphs) == 1
        if not _content(paragraph) and not final_body and not sole:
            del children[index]
            changed = True
            continue
        del paragraph.attrib[MARK_REMOVED]
        index += 1
    if changed:
        container[:] = children


def _prune(element):
    for child in list(element):
        _prune(child)
    kept = []
    for child in element:
        block = element.tag not in (w('p'), w('r'), w('hyperlink'), w('fldSimple'), w('smartTag'))
        if block and child.tag == w('sdt'):
            content = child.find(w('sdtContent'))
            if content is not None and not len(content):
                continue
        if block and child.tag == w('customXml') and not any(c.tag != w('customXmlPr') for c in child):
            continue
        # A hyperlink has no tracked-change form of its own: resolving away all its runs removes it.
        # A hyperlink that was already empty is kept, as the source wrote it.
        if child.tag == w('hyperlink') and not len(child) and child.get(HAD_CONTENT):
            continue
        if child.tag == w('tbl') and child.find(w('tr')) is None:
            continue
        if child.tag == w('tr') and child.find(w('tc')) is None:
            continue
        kept.append(child)
    element[:] = kept


def resolve(parts, mode, author=None):
    """Return new trees with every revision accepted (`accept`) or rejected (`reject`).

    With `author`, only that author's revisions are accepted and every other revision is rejected,
    which reproduces one reviewer's document from a consolidation.
    """
    if mode not in REMOVED:
        raise ValueError('Unknown revision mode: ' + mode)
    policy = _policy(mode, author)
    resolved = {}
    for name, root in parts.items():
        tree = copy.deepcopy(root)
        for link in tree.iter(w('hyperlink')):
            if len(link):
                link.set(HAD_CONTENT, '1')
        _resolve_content(tree, policy, _removed_custom_xml(tree, policy))
        _resolve_properties(tree, policy)
        body = tree.find(w('body'))
        _merge_paragraphs(tree, tree, body)
        _prune(tree)
        for link in tree.iter(w('hyperlink')):
            link.attrib.pop(HAD_CONTENT, None)
        resolved[name] = tree
    return resolved


def revision_count(parts):
    """Revision records in the given parts: wrappers, owner markers, cell markers and changes, plus
    deleted-text elements left outside any deletion."""
    total = 0
    def walk(element, deleted):
        nonlocal total
        for child in element:
            if child.tag in WRAPPERS or child.tag in CHANGES or child.tag in CELL_MARKERS or child.tag in RANGE_REVISIONS:
                total += 1
            if child.tag in (w('delText'), w('delInstrText')) and not deleted:
                total += 1
            walk(child, deleted or child.tag in (w('del'), w('moveFrom')))
    for root in parts.values():
        walk(root, False)
    return total


def unowned_deleted_text(parts):
    """The text of each deleted-text element with no w:del or w:moveFrom around it inside its own
    story. A text box (w:txbxContent) is a story of its own, which a deletion around the run that
    anchors the box does not reach into; Word 2024 reports a package holding one as corrupt."""
    found = []
    def walk(element, deleted):
        for child in element:
            if child.tag in (w('delText'), w('delInstrText')) and not deleted:
                found.append(child.text or '')
            walk(child, child.tag != w('txbxContent') and (deleted or child.tag in (w('del'), w('moveFrom'))))
    for root in parts.values():
        walk(root, False)
    return found


# ---------------------------------------------------------------------------------------------
# Semantic view
# ---------------------------------------------------------------------------------------------

class _Walker:
    def __init__(self, styles):
        self.styles = styles
        self.comments = {}
        self.footnotes = {}
        self.endnotes = {}
        self.bookmarks = {}

    def ordinal(self, table, key):
        if key not in table:
            table[key] = len(table) + 1
        return table[key]

    def style(self, paragraph):
        node = paragraph.find(w('pPr') + '/' + w('pStyle'))
        if node is None:
            return ''
        identifier = node.get(w('val'), '')
        resolved = self.styles.get(identifier)
        return resolved if resolved else 'id:' + identifier

    def inline(self, element, tokens):
        tag = element.tag
        local = tag.split('}', 1)[-1]
        namespace = tag[1:].split('}', 1)[0] if tag.startswith('{') else ''
        if tag == FALLBACK:
            return
        if tag in (w('pPr'), w('rPr'), w('sdtPr'), w('sdtEndPr'), w('customXmlPr'), w('proofErr'),
                   w('lastRenderedPageBreak'), w('separator'), w('continuationSeparator')) or tag in RANGE_REVISIONS:
            return
        if namespace == M and local in ('rPr', 'ctrlPr') or tag in CHANGES:
            return
        if tag in (w('t'), w('delText'), m('t')):
            tokens.append(['t', element.text or ''])
        elif tag in (w('instrText'), w('delInstrText')):
            tokens.append(['i', element.text or ''])
        elif tag in (w('tab'), w('ptab')):
            tokens.append(['t', '\t'])
        elif tag in (w('br'), w('cr')):
            kind = element.get(w('type'), 'textWrapping')
            tokens.append(['t', {'page': '\f', 'column': '\v'}.get(kind, '\n')])
        elif tag == w('noBreakHyphen'):
            tokens.append(['t', '‑'])
        elif tag == w('softHyphen'):
            tokens.append(['t', '­'])
        elif tag == w('sym'):
            tokens.append(['m', 'symbol:' + element.get(w('font'), '') + ':' + element.get(w('char'), '')])
        elif tag == w('fldChar'):
            tokens.append(['m', 'field-' + element.get(w('fldCharType'), '?')])
        elif tag == w('fldSimple'):
            tokens.append(['m', 'field-simple:' + ' '.join(element.get(w('instr'), '').split())])
            self.children(element, tokens)
            tokens.append(['m', 'field-simple-end'])
        elif tag in (w('footnoteReference'), w('endnoteReference')):
            table = self.footnotes if local == 'footnoteReference' else self.endnotes
            tokens.append(['m', local[:-9] + ':' + str(self.ordinal(table, element.get(w('id'))))])
        elif tag in (w('footnoteRef'), w('endnoteRef'), w('annotationRef')):
            tokens.append(['m', local])
        elif tag == w('commentReference'):
            tokens.append(['m', 'comment-reference:' + str(self.ordinal(self.comments, element.get(w('id'))))])
        elif tag in BLOCK_MARKERS:
            tokens.append(['m', self.marker(element)])
        elif tag in (w('drawing'), w('pict'), w('object')):
            tokens.append(['m', 'object:' + local])
        elif tag == w('customXml'):
            tokens.append(['m', 'customXml-begin:' + element.get(w('uri'), '') + '|' + element.get(w('element'), '')])
            self.children(element, tokens)
            tokens.append(['m', 'customXml-end'])
        elif tag in (w('sdt'), w('hyperlink'), w('smartTag'), w('ruby'), w('rt'), w('rubyBase')) or tag in (m('oMath'), m('oMathPara')):
            tokens.append(['m', local + '-begin'])
            self.children(element, tokens)
            tokens.append(['m', local + '-end'])
        else:
            self.children(element, tokens)

    def children(self, element, tokens):
        for child in element:
            self.inline(child, tokens)

    def marker(self, element):
        local = element.tag.split('}', 1)[-1]
        identifier = element.get(w('id'))
        if local == 'bookmarkStart':
            return 'bookmark-start:' + element.get(w('name'), '')
        if local == 'bookmarkEnd':
            return 'bookmark-end:' + self.bookmarks.get(identifier, '#' + str(identifier))
        if local.startswith('commentRange'):
            return 'comment-' + local[12:].lower() + ':' + str(self.ordinal(self.comments, identifier))
        return local

    def paragraph(self, paragraph, path):
        raw = []
        self.children(paragraph, raw)
        tokens = []
        for kind, value in raw:
            if tokens and kind == tokens[-1][0] and kind in ('t', 'i'):
                tokens[-1][1] += value
            elif kind == 't' and not value:
                continue
            else:
                tokens.append([kind, value])
        content = []
        for kind, value in tokens:
            if kind == 'i':
                content.append(['m', 'field-instruction:' + ' '.join(value.split())])
            else:
                content.append([kind, value])
        return {'path': path, 'style': self.style(paragraph), 'content': content}

    def blocks(self, container, path, out, counters=None):
        counters = {} if counters is None else counters
        def index(kind):
            counters[kind] = counters.get(kind, -1) + 1
            return counters[kind]
        for child in container:
            tag = child.tag
            if tag == w('p'):
                out.append(self.paragraph(child, path))
            elif tag == w('tbl'):
                table = path + '/tbl' + str(index('tbl'))
                self.table_stream(child, w('tr'), table, out)
            elif tag == w('sdt'):
                content = child.find(w('sdtContent'))
                self.blocks(content if content is not None else [], path + '/sdt' + str(index('sdt')), out)
            elif tag == w('customXml'):
                self.blocks(child, path + '/customXml' + str(index('customXml')) + ':' + child.get(w('element'), ''), out)
            elif tag in BLOCK_MARKERS:
                out.append({'path': path, 'marker': self.marker(child)})
            elif tag in WRAPPERS or (tag.startswith('{' + MC + '}') and tag != FALLBACK):
                self.blocks(child, path, out, counters)

    def table_stream(self, container, child_tag, path, out):
        index = 0
        for child in _flatten(container, child_tag):
            if child.tag in BLOCK_MARKERS:
                out.append({'path': path, 'marker': self.marker(child)})
                continue
            child_path = path + '/' + child_tag.split('}', 1)[-1] + str(index)
            index += 1
            if child_tag == w('tr'):
                self.table_stream(child, w('tc'), child_path, out)
            else:
                self.blocks(child, child_path, out)


def _flatten(element, tag):
    """Rows/cells and their boundary markers, looking through structural wrappers."""
    for child in element:
        if child.tag == tag or child.tag in BLOCK_MARKERS:
            yield child
        elif child.tag in (w('sdt'), w('customXml')):
            inner = child.find(w('sdtContent')) if child.tag == w('sdt') else child
            if inner is not None:
                yield from _flatten(inner, tag)


def style_names(package):
    names = {}
    styles = [t for k, t in package.main_rels.values() if k == 'styles']
    if styles and styles[0] in package.members:
        for style in package.xml(styles[0]).findall(w('style')):
            name = style.find(w('name'))
            names.setdefault(style.get(w('styleId'), ''), style.get(w('type'), 'paragraph') + ':' + (name.get(w('val'), '') if name is not None else ''))
    return names


def view(package, parts=None, text_only=False):
    """The semantic view of a package, optionally over already resolved story parts."""
    parts = parts if parts is not None else package.story_parts()
    walker = _Walker(style_names(package))
    # Bookmark ends are named by their start wherever the start lies, so walk order cannot leak ids.
    for root in parts.values():
        for start in root.iter(w('bookmarkStart')):
            walker.bookmarks.setdefault(start.get(w('id')), start.get(w('name'), ''))
    stories = {}
    main = parts[package.main]
    body = main.find(w('body'))
    blocks = []
    walker.blocks(body, 'body', blocks)
    # A document's final paragraph mark cannot be deleted, so accepting the deletion of trailing
    # paragraphs leaves an empty last paragraph. One trailing body paragraph with no content is not
    # part of the view.
    if blocks and blocks[-1].get('content') == [] and blocks[-1]['path'] == 'body':
        blocks.pop()
    stories['body'] = blocks
    sections = [s for s in body.iter(w('sectPr'))]
    for number, section in enumerate(sections):
        for reference in section:
            if reference.tag not in (w('headerReference'), w('footerReference')):
                continue
            kind = reference.tag.split('}', 1)[1][:6]
            target = package.main_rels.get(reference.get('{' + REL[:-1] + '}id'), (None, None))[1]
            if target in parts:
                story = []
                walker.blocks(parts[target], kind, story)
                stories[f'section{number}:{kind}:{reference.get(w("type"), "default")}'] = story
    for kind in ('footnote', 'endnote'):
        table = walker.footnotes if kind == 'footnote' else walker.endnotes
        targets = [t for k, t in package.main_rels.values() if k == kind + 's' and t in parts]
        notes = {n.get(w('id')): n for t in targets for n in parts[t].findall(w(kind))}
        done = set()
        while set(table) - done:
            for identifier, ordinal in sorted(table.items(), key=lambda item: item[1]):
                if identifier in done:
                    continue
                done.add(identifier)
                story = []
                if identifier in notes:
                    walker.blocks(notes[identifier], kind, story)
                stories[f'{kind}{ordinal}'] = story if identifier in notes else None
    targets = [t for k, t in package.main_rels.values() if k == 'comments' and t in parts]
    comments = {c.get(w('id')): c for t in targets for c in parts[t].findall(w('comment'))}
    done = set()
    while set(walker.comments) - done:
        for identifier, ordinal in sorted(walker.comments.items(), key=lambda item: item[1]):
            if identifier in done:
                continue
            done.add(identifier)
            comment = comments.get(identifier)
            if comment is None:
                stories[f'comment{ordinal}'] = None
                continue
            story = []
            walker.blocks(comment, 'comment', story)
            stories[f'comment{ordinal}'] = {'author': comment.get(w('author'), ''), 'blocks': story}
    if text_only:
        return text_view(stories)
    return {'version': VIEW_VERSION, 'stories': stories}


def text_view(stories):
    """Paragraph texts and container paths only: the view compared through LibreOffice."""
    result = {}
    for key, story in stories.items():
        blocks = story['blocks'] if isinstance(story, dict) else story
        if blocks is None:
            result[key] = None
            continue
        result[key] = [{'path': b['path'], 'text': ''.join(v for k, v in b['content'] if k == 't')}
                       for b in blocks if 'content' in b]
    return {'version': VIEW_VERSION, 'text': True, 'stories': result}


def flatten_view(value):
    """A token sequence for the similarity diagnostic."""
    items = []
    for key, story in value['stories'].items():
        items.append('story|' + key)
        blocks = story['blocks'] if isinstance(story, dict) else story
        for block in blocks or []:
            if 'marker' in block:
                items.append('block-marker|' + block['path'] + '|' + block['marker'])
            elif 'content' in block:
                items.append('p|' + block['path'] + '|' + block['style'])
                items.extend(k + '|' + v for k, v in block['content'])
            else:
                items.append('p|' + block['path'])
                items.append('t|' + block['text'])
    return items


# ---------------------------------------------------------------------------------------------
# Raw-package facts for declared assertions
# ---------------------------------------------------------------------------------------------

def body_paragraph_count(package, parts=None):
    root = parts[package.main] if parts is not None else package.xml(package.main)
    return sum(1 for _ in root.find(w('body')).iter(w('p')))


def story_roots(package, story):
    """The elements whose paragraphs a scored story holds: the body, or every referenced header and footer."""
    main = package.xml(package.main)
    if story == 'body':
        return [main.find(w('body'))]
    if story == 'headers':
        targets = []
        for reference in main.iter():
            if reference.tag in (w('headerReference'), w('footerReference')):
                target = package.main_rels.get(reference.get('{' + REL[:-1] + '}id'), (None, None))[1]
                if target in package.members and target not in targets:
                    targets.append(target)
        return [package.xml(t) for t in targets]
    raise ValueError('Unknown story: ' + story)


def untracked_text(package, story='body'):
    """Each paragraph's text outside revision wrappers in one scored story; a tracked span leaves a
    separator. Only stories the view reads count, so text parked in an unreferenced part cannot
    satisfy a preservation check."""
    texts = []
    for root in story_roots(package, story):
        for paragraph in root.iter(w('p')):
            pieces = []
            def walk(element, tracked):
                for child in element:
                    if child.tag in WRAPPERS and element.tag not in MARKER_PARENTS:
                        pieces.append('\0')
                        walk(child, True)
                        pieces.append('\0')
                    elif child.tag == w('p') or child.tag == FALLBACK:
                        continue
                    elif child.tag == w('t') and not tracked:
                        pieces.append(child.text or '')
                    else:
                        walk(child, tracked)
            walk(paragraph, False)
            texts.append(''.join(pieces))
    return texts


def para_id_findings(package):
    seen, findings = {}, []
    for name in sorted(package.members):
        if not name.endswith('.xml'):
            continue
        try:
            root = ET.fromstring(package.members[name])
        except ET.ParseError:
            continue
        for element in root.iter():
            value = element.get('{' + W14 + '}paraId')
            if value is None:
                continue
            if not re.fullmatch('[0-9A-Fa-f]{8}', value) or int(value, 16) >= 0x80000000:
                findings.append({'part': name, 'paraId': value, 'problem': 'out of range'})
            key = value.upper()
            if key in seen:
                findings.append({'part': name, 'paraId': value, 'problem': 'duplicate of ' + seen[key]})
            seen.setdefault(key, name)
    return findings


def comment_thread_findings(package, threads):
    """Reply links that do not resolve, and declared [reply, parent] pairs the package does not thread.

    A comment is keyed by its last paragraph's w14:paraId, as commentsExtended entries name it, and
    identified by its text (every w:t it holds). Every entry must name a comment, and every
    w15:paraIdParent must name a comment that has its own entry; each declared reply must be the only comment with its text and name the parent
    comment's paraId."""
    def part(kind):
        targets = [t for k, t in package.main_rels.values() if k == kind and t in package.members]
        return package.xml(targets[0]) if targets else None
    comments, extended = part('comments'), part('commentsExtended')
    by_para_id, by_text = {}, {}
    for comment in (comments.findall(w('comment')) if comments is not None else []):
        text = ''.join(t.text or '' for t in comment.iter(w('t'))).strip()
        paragraphs = comment.findall(w('p'))
        para_id = paragraphs[-1].get('{' + W14 + '}paraId', '').upper() if paragraphs else ''
        by_text.setdefault(text, []).append(para_id)
        if para_id:
            by_para_id[para_id] = text
    parents = {}
    for entry in (extended.findall('{' + W15 + '}commentEx') if extended is not None else []):
        parents[entry.get('{' + W15 + '}paraId', '').upper()] = (entry.get('{' + W15 + '}paraIdParent') or '').upper() or None
    findings = []
    for para_id, parent in sorted(parents.items()):
        if para_id not in by_para_id:
            findings.append({'paraId': para_id, 'problem': 'entry names no comment'})
        if parent is not None and (parent not in by_para_id or parent not in parents):
            findings.append({'paraId': para_id, 'paraIdParent': parent, 'problem': 'parent is not a comment with its own entry'})
    for reply, parent in threads:
        matches = by_text.get(reply, [])
        if len(matches) != 1:
            findings.append({'reply': reply, 'problem': f'{len(matches)} comments carry this text'})
            continue
        actual = parents.get(matches[0]) if matches[0] else None
        if by_para_id.get(actual) != parent:
            findings.append({'reply': reply, 'parent': parent, 'observed': by_para_id.get(actual), 'problem': 'not threaded under its parent'})
    return findings


def relationship_id_findings(package):
    """Relationship-namespace attributes whose id the part's own relationships do not resolve.

    Every attribute in the relationships namespace (r:id, r:embed, ...), in every XML part, must
    name a relationship of that part that is external or whose target is in the package. Strict
    names are read as Transitional. The semantic view does not follow a drawing into the parts it
    names, and the SDK validator reports nothing for an id that names no relationship."""
    findings = []
    for name in sorted(package.members):
        if not name.endswith('.xml') or name == '[Content_Types].xml':
            continue
        folder, leaf = posixpath.split(name)
        path = posixpath.join(folder, '_rels', leaf + '.rels')
        held = {}
        for item in (ET.fromstring(package.members[path]) if path in package.members else []):
            target = item.get('Target', '')
            target = target[1:] if target.startswith('/') else posixpath.normpath(posixpath.join(folder, target))
            held[item.get('Id')] = item.get('TargetMode') == 'External' or target in package.members
        for element in package.xml(name).iter():
            for attribute, value in element.attrib.items():
                if attribute.startswith('{' + REL[:-1] + '}') and not held.get(value):
                    findings.append({'part': name, 'attribute': attribute.rsplit('}', 1)[1], 'id': value,
                                     'problem': 'target is not in the package' if value in held else 'names no relationship'})
    return findings


def note_citation_findings(package):
    """Footnote and endnote references in the main document that do not each name a note of their own.

    Every w:footnoteReference and w:endnoteReference must name exactly one content note (no w:type, or
    w:type="normal") of the related part, and no two references may name the same note, tracked or not.
    Desktop Word 2024 refuses to open a document in which two references share a note (Docxodus #1701).
    Accept All and Reject All each drop one of a deleted and an inserted reference, so neither round trip
    sees a redline that gives both one id."""
    findings = []
    for kind in ('footnote', 'endnote'):
        path = next((target for relation, target in package.main_rels.values() if relation == kind + 's'), None)
        notes = [] if path is None or path not in package.members else package.xml(path).findall(w(kind))
        defined = [note.get(w('id')) for note in notes if note.get(w('type')) in (None, 'normal')]
        cited = [reference.get(w('id')) for reference in package.xml(package.main).iter(w(kind + 'Reference'))]
        for identifier in sorted(set(cited), key=cited.index):
            if defined.count(identifier) != 1:
                findings.append({'kind': kind, 'id': identifier, 'problem': f'names {defined.count(identifier)} content notes'})
            elif cited.count(identifier) != 1:
                findings.append({'kind': kind, 'id': identifier, 'problem': f'cited by {cited.count(identifier)} references'})
    return findings


def field_nesting_findings(package):
    """Field characters of the raw redline that do not make whole fields, story by story.

    Walking each story's w:fldChar elements in document order, inserted, deleted and untouched alike, as a
    reader showing all markup lays them out: an end must close a field that has begun, a field holds at most
    one separate, and every field that begins must end in its story. A comparison that replaces the paragraph
    opening a field and gives its deleted and its inserted copy a begin each, sharing the one end, stores a
    field that never ends (Docxodus #1952); Accept All and Reject All each drop one of the two begins, so
    neither round trip sees it."""
    findings = []
    for name, root in package.story_parts().items():
        stack = []
        for index, mark in enumerate(root.iter(w('fldChar'))):
            kind = mark.get(w('fldCharType'))
            if kind == 'begin':
                stack.append(False)
            elif kind == 'separate':
                if not stack or stack[-1]:
                    findings.append({'part': name, 'index': index, 'problem': 'separate outside a field or a second one'})
                else:
                    stack[-1] = True
            elif kind == 'end':
                if stack:
                    stack.pop()
                else:
                    findings.append({'part': name, 'index': index, 'problem': 'end closes no field'})
        if stack:
            findings.append({'part': name, 'problem': f'{len(stack)} fields never end'})
    return findings


def _without_fallback(root):
    """Every element of `root` in document order except what lies in an mc:Fallback, which repeats its mc:Choice for
    readers that cannot read it (a text box written in DrawingML and again in VML); a reader takes one of the two."""
    for child in root:
        if child.tag == FALLBACK:
            continue
        yield child
        yield from _without_fallback(child)


def _field_instructions(root):
    """Each complex field's instruction as each endpoint reads it, in document order: the instruction text after
    Accept All (w:instrText) and after Reject All (w:instrText outside a w:ins, and w:delInstrText), each read whole
    across its runs; a tracked change of an instruction gives both. A text box's own paragraphs are read once."""
    found = []
    def close(field):
        if field[2] is False:
            found.extend(dict.fromkeys(x for x in field[:2] if x))
            field[2] = True
    def walk(element, inserted, fields):
        for child in element:
            if child.tag == FALLBACK:
                continue
            kind = child.get(w('fldCharType')) if child.tag == w('fldChar') else None
            if kind == 'begin':
                fields.append(['', '', False])
            elif kind == 'separate' and fields:
                close(fields[-1])
            elif kind == 'end' and fields:
                close(fields.pop())
            elif child.tag in (w('instrText'), w('delInstrText')) and fields and not fields[-1][2]:
                if child.tag == w('instrText'):
                    fields[-1][0] += child.text or ''
                if child.tag == w('delInstrText') or not inserted:
                    fields[-1][1] += child.text or ''
            walk(child, inserted or child.tag == w('ins'), fields)
    walk(root, False, [])
    return found


BOOKMARK_REFERENCE = re.compile(r'^\s*(?:REF|PAGEREF|NOTEREF)\s+("?)([^\s"\\]+)\1', re.IGNORECASE)


def bookmark_findings(package):
    """Bookmarks of the raw redline that are not each named once and whole, and references naming none.

    Across every story, inserted, deleted and untouched alike, outside mc:Fallback: each w:bookmarkStart name
    occurs once (ECMA-376 Part 1, 17.13.6.2: of bookmarks sharing a name, the first in document order shall be
    maintained and the later ones should be ignored), each start has one w:bookmarkEnd of its id in its story
    and each end one start, and every internal hyperlink (a w:anchor with no r:id) and every complex field whose
    instruction starts with REF, PAGEREF or NOTEREF names a bookmark the redline has. w:fldSimple,
    HYPERLINK \\l and a bare-name REF are not read; names are compared as written. A bookmarked paragraph replaced
    whole as a deleted and an inserted copy, each keeping the bookmark, names it twice (Docxodus #1951); a
    rebuilt table of contents whose original bookmarks the comparison drops leaves its deleted entries naming
    nothing (#1953). Accept All and Reject All each drop one copy, so neither round trip sees the first."""
    findings, names = [], []
    for part, root in package.story_parts().items():
        elements = list(_without_fallback(root))
        starts = [(e.get(w('id')), e.get(w('name')) or '') for e in elements if e.tag == w('bookmarkStart')]
        ends = [e.get(w('id')) for e in elements if e.tag == w('bookmarkEnd')]
        names.extend(name for _, name in starts)
        for identifier in sorted({i for i, _ in starts} | set(ends), key=str):
            opened = sum(1 for i, _ in starts if i == identifier)
            if opened != 1 or ends.count(identifier) != 1:
                findings.append({'part': part, 'id': identifier, 'problem': f'{opened} starts and {ends.count(identifier)} ends'})
        for link in elements:
            # A link with an r:id goes to its relationship's target, and its w:anchor is a location in that target.
            if link.tag == w('hyperlink') and link.get(w('anchor')) is not None and link.get('{' + REL[:-1] + '}id') is None:
                findings.append({'part': part, 'reference': link.get(w('anchor')), 'kind': 'hyperlink'})
        for instruction in _field_instructions(root):
            match = BOOKMARK_REFERENCE.match(instruction)
            if match:
                findings.append({'part': part, 'reference': match.group(2), 'kind': 'field'})
    declared = set(names)
    findings = [f for f in findings if 'reference' not in f or f['reference'] not in declared]
    for name in sorted({n for n in names if names.count(n) > 1}):
        findings.append({'name': name, 'problem': f'named by {names.count(name)} bookmarks'})
    return findings


def hyperlink_target_findings(package, targets):
    """Main-document hyperlinks whose relationship is not one external hyperlink, or whose targets differ.

    Each w:hyperlink with an r:id must resolve to exactly one relationship of the main part, of the
    hyperlink type with TargetMode External. The set of their Target values, compared as written
    (after XML parsing, with no URI normalization), must equal the declared targets; two links to one
    target are not a difference. The semantic view
    records only a hyperlink's boundaries, so neither round trip sees a rewritten or dropped target."""
    folder, name = posixpath.split(package.main)
    path = posixpath.join(folder, '_rels', name + '.rels')
    by_id = {}
    for item in (ET.fromstring(package.members[path]) if path in package.members else []):
        by_id.setdefault(item.get('Id'), []).append(item)
    findings, observed = [], []
    for link in package.xml(package.main).iter(w('hyperlink')):
        rid = link.get('{' + REL[:-1] + '}id')
        if rid is None:
            continue
        matches = by_id.get(rid, [])
        if len(matches) != 1 or matches[0].get('TargetMode') != 'External' or matches[0].get('Type') != REL + 'hyperlink':
            findings.append({'id': rid, 'problem': f'resolves to {len(matches)} relationships, not one external hyperlink',
                             'targets': [m.get('Target') for m in matches]})
        else:
            observed.append(matches[0].get('Target'))
    if set(observed) != set(targets):
        findings.append({'problem': 'targets differ', 'observed': sorted(set(observed)), 'expected': sorted(set(targets))})
    return findings


def style_id_findings(package):
    styles = [t for k, t in package.main_rels.values() if k == 'styles']
    if not styles or styles[0] not in package.members:
        return []
    counts = {}
    for style in package.xml(styles[0]).findall(w('style')):
        identifier = style.get(w('styleId'), '')
        counts.setdefault(identifier, []).append(style.get(w('type'), ''))
    return [{'styleId': k, 'types': v} for k, v in sorted(counts.items()) if len(v) > 1]
