"""Unweighted, source-bound browser diagnostics for shipped editor interactions.

Build the production runtime with `bench build-docxodus` first. This lane additionally builds
its shipped ribbon bundle, exercises real browser actions, and inspects saved OOXML itself.
It does not share the PDF/redline track's metrics or export-environment eligibility contract.
"""
import argparse
import json
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile
from . import editor_fixtures
from .common import ROOT, contained, digest, execute, read_json, write_json
from .redline_build import _clean, validate_packages, verify_validator

SOURCES = ['bench/editor.py', 'bench/editor_fixtures.py', 'adapters/editor-diagnostic.mjs', 'docs/editor/host.html']
W = '{' + editor_fixtures.W + '}'


def verify_source(source, commit):
    source = Path(source).resolve()
    if not re.fullmatch('[0-9a-f]{40}', commit) or not _clean(source, commit):
        raise ValueError('Editor source must be clean at the exact requested commit')
    record = read_json(source / '.docx-bench-build.json')
    if (record.get('schema') != 1 or record['commit'] != commit
            or record['tree'] != execute(['git', '-C', source, 'rev-parse', 'HEAD^{tree}']).strip()
            or record['node'] != execute(['node', '--version']).strip()
            or record['recipeSha256'] != digest(ROOT / 'bench/build.py')):
        raise ValueError('Stale production build identity')
    for name, value in record['files'].items():
        if digest(contained(source, name)) != value:
            raise ValueError('Production build artifact changed: ' + name)
    assets = read_json(source / 'npm/dist/export-assets.json')
    for asset in assets['assets']:
        if digest(contained(source / 'npm/dist', asset['path'])) != asset['sha256']:
            raise ValueError('Production runtime asset changed: ' + asset['path'])
    return record


def package_facts(path):
    with ZipFile(path) as archive:
        document = ET.fromstring(archive.read('word/document.xml'))
        names = set(archive.namelist())
        relations = ET.fromstring(archive.read('word/_rels/document.xml.rels')) if 'word/_rels/document.xml.rels' in names else None
        footnotes = ET.fromstring(archive.read('word/footnotes.xml')) if 'word/footnotes.xml' in names else None
    targets = {} if relations is None else {item.get('Id'): item.get('Target') for item in relations}
    text, notes = [], [0]
    def walk(node, out):
        if node.tag in {W + 'del', W + 'moveFrom'}:
            return
        if node.tag in {W + 'footnoteReference', W + 'endnoteReference'}:
            notes[0] += 1
        elif node.tag == W + 't':
            out.append(node.text or '')
        elif node.tag == W + 'tab':
            out.append('\t')
        elif node.tag in {W + 'br', W + 'cr'}:
            out.append('\n')
        else:
            for child in node:
                walk(child, out)
    walk(document, text)
    # The footnotes a reader sees: their separators left out (a note with no type is a normal one).
    note_paragraphs = [] if footnotes is None else [
        paragraph for note in footnotes.findall(W + 'footnote') if note.get(W + 'type', 'normal') == 'normal'
        for paragraph in note.findall(W + 'p')]
    def shown(paragraph):
        out = []
        walk(paragraph, out)
        return ''.join(out)
    markers = {'moveFromRangeStart', 'moveFromRangeEnd', 'customXmlInsRangeStart', 'customXmlInsRangeEnd'}
    edits = edit_facts(document, targets)
    # v6: each body paragraph's own text, with a ^ for each note citation and ^( ) around other raised text, so a citation
    # a split moved shows, and so does typed text that took its raised format.
    citation = {W + 'footnoteReference', W + 'endnoteReference'}
    def cited(run):
        out = ''.join('^' if node.tag in citation else node.text or '' for node in run if node.tag in {W + 't', *citation})
        raised = run.find(f'{W}rPr/{W}vertAlign[@{W}val="superscript"]') is not None and out.strip('^')
        return f'^({out})' if raised else out
    return {'text': ''.join(text), 'tabs': len(document.findall('.//' + W + 'tab')),
            'insertions': len(document.findall('.//' + W + 'ins')),
            'rangeMarkers': sum(node.tag.removeprefix(W) in markers for node in document.iter()),
            # v4: note citations outside deletions, and the paragraphs directly in the body.
            'notes': notes[0], 'paragraphs': len(document.findall(W + 'body/' + W + 'p')),
            # v4: the footnotes' paragraphs, and their text, a line each.
            'noteParagraphs': len(note_paragraphs), 'noteText': '\n'.join(shown(paragraph) for paragraph in note_paragraphs),
            # v5: the body's marked text run together across paragraph marks, so the order of typed text and a
            # deletion reads the same whichever paragraph a split left the deletion in.
            'flow': ''.join(edits['marked']),
            'cited': [''.join(map(cited, paragraph.iter(W + 'r'))) for paragraph in document.findall(W + 'body/' + W + 'p')],
            **field_facts(document), **edits}


def field_facts(document):
    """What a reader sees, and the fields and pictures that remain: v2 and v4 facts.

    `shown` is the text a reader sees: each run's own `w:t`, `w:tab`, `w:br` and `w:cr` children, outside deletions
    (`w:del`, `w:moveFrom`), outside runs whose direct properties set `w:vanish`, and outside every complex field's
    code (between its begin and separate characters, at any depth), so a nested field's result in another field's code
    is hidden, as is an empty field's code. Paragraph and run properties are never text, so a tab stop is not a tab.
    Hidden text set by a style is not resolved. `fields` counts the complex fields (begin characters) and simple
    fields outside deletions; `code` joins every field instruction outside deletions in document order.

    v4 adds `sequence`: `shown`, with U+FFFC for each picture shown (a `w:drawing` or `w:pict` outside every field's
    code and outside runs with direct `w:vanish`), and each outermost complex or simple field outside deletions
    bracketed by U+27E6 where it begins and U+27E7 where it ends, so the order of text, pictures and fields shows
    even for a field or picture that adds no text."""
    shown, sequence, code, stack, fields = [], [], [], [], [0]

    def hidden(run):
        vanish = run.find(W + 'rPr/' + W + 'vanish')
        return vanish is not None and vanish.get(W + 'val', 'true') not in {'0', 'false', 'off'}

    def walk(node):
        tag = node.tag.removeprefix(W)
        if tag in {'del', 'moveFrom', 'pPr', 'rPr'}:
            return
        if tag == 'fldSimple':
            fields[0] += 1
            code.append(node.get(W + 'instr') or '')
            if not stack:
                sequence.append('\u27e6')
                stack.append('simple')
                for child in node:
                    walk(child)
                stack.pop()
                sequence.append('\u27e7')
                return
        if tag == 'r':
            invisible = hidden(node)
            for child in node:
                kind = child.tag.removeprefix(W)
                if kind == 'fldChar':
                    state = child.get(W + 'fldCharType')
                    if state == 'begin':
                        fields[0] += 1
                        if not stack:
                            sequence.append('\u27e6')
                        stack.append('code')
                    elif state == 'separate' and stack and stack[-1] != 'simple':
                        stack[-1] = 'result'
                    elif state == 'end' and stack and stack[-1] != 'simple':
                        stack.pop()
                        if not stack:
                            sequence.append('\u27e7')
                elif kind == 'instrText':
                    code.append(child.text or '')
                elif kind in {'t', 'tab', 'br', 'cr'} and 'code' not in stack and not invisible:
                    text = (child.text or '') if kind == 't' else '\t' if kind == 'tab' else '\n'
                    shown.append(text)
                    sequence.append(text)
                elif kind in {'drawing', 'pict'} and 'code' not in stack and not invisible:
                    sequence.append('\ufffc')
            return
        for child in node:
            walk(child)
    walk(document)
    return {'shown': ''.join(shown), 'sequence': ''.join(sequence), 'fields': fields[0], 'code': ''.join(code)}


def edit_facts(document, targets):
    """What a reader of the markup sees, and the bold and links a reader sees: v3 facts for the editing cases.

    `marked` holds one string per paragraph (`w:p`, in document order; a paragraph inside another's run is its own entry):
    what `shown` reads, plus deleted text (`w:delText`, and deleted tabs and breaks), with inserted text (`w:ins`,
    `w:moveTo`) in `[+...+]` and deleted text (`w:del`, `w:moveFrom`) in `[-...-]`; adjacent marks of one kind join.
    Revision marks on a paragraph mark or run properties are not text. `bold` holds each stretch of shown text whose runs
    set `w:b` in their own properties, and `links` each `w:hyperlink` outside deletions as [shown text, target]: the
    relationship's target, or `#` and the bookmark. Bold set by a style is not resolved, as hidden text is not."""
    paragraphs, shown, bold, links, stack = [], [], [], [], []

    def hidden(run, name):
        flag = run.find(W + 'rPr/' + W + name)
        return flag is not None and flag.get(W + 'val', 'true') not in {'0', 'false', 'off'}

    def walk(node, mark, link, out):
        tag = node.tag.removeprefix(W)
        if tag in {'pPr', 'rPr', 'p'}:
            return
        mark = '+' if tag in {'ins', 'moveTo'} else '-' if tag in {'del', 'moveFrom'} else mark
        if tag == 'hyperlink' and mark != '-':
            relation = node.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')
            link = [None, targets.get(relation) if relation else '#' + (node.get(W + 'anchor') or '')]
            links.append(link)
        if tag != 'r':
            for child in node:
                walk(child, mark, link, out)
            return
        invisible, strong = hidden(node, 'vanish'), hidden(node, 'b')
        for child in node:
            kind = child.tag.removeprefix(W)
            if kind == 'fldChar':
                state = child.get(W + 'fldCharType')
                if state == 'begin':
                    stack.append('code')
                elif state == 'separate' and stack:
                    stack[-1] = 'result'
                elif state == 'end' and stack:
                    stack.pop()
            elif kind in {'t', 'delText', 'tab', 'br', 'cr'} and 'code' not in stack and not invisible:
                out.append((mark, (child.text or '') if kind in {'t', 'delText'} else '\t' if kind == 'tab' else '\n',
                            strong, link))

    for paragraph in document.iter(W + 'p'):
        out = []
        for child in paragraph:
            walk(child, '', None, out)
        joined = []
        for mark, text, strong, link in out:
            if joined and joined[-1][0] == mark:
                joined[-1][1] += text
            else:
                joined.append([mark, text])
        paragraphs.append(''.join(text if not mark else f'[{mark}{text}{mark}]' for mark, text in joined if text))
        shown.append(''.join(text for mark, text, strong, link in out if mark != '-'))
        stretch = None
        for mark, text, strong, link in out:
            if mark == '-' or not text:
                continue
            if link is not None:
                link[0] = (link[0] or '') + text
            if strong:
                stretch = (stretch or '') + text
            elif stretch is not None:
                bold.append(stretch)
                stretch = None
        if stretch is not None:
            bold.append(stretch)
    # v5: `shownParagraphs`, each paragraph's text without its deletions, so a split shows wherever a deletion went.
    return {'marked': paragraphs, 'shownParagraphs': shown, 'bold': bold,
            'links': [[text or '', target] for text, target in links]}


def checks(case, observation, facts, schema_findings):
    expected = case['expected']
    out = [{'name': key, 'passed': facts[key] == expected[key], 'actual': facts[key], 'expected': expected[key]}
           for key in ('text', 'tabs', 'insertions', 'rangeMarkers', 'shown', 'fields', 'code', 'marked', 'bold', 'links',
                       'notes', 'paragraphs', 'noteParagraphs', 'noteText', 'sequence', 'flow', 'shownParagraphs', 'cited')
           if key in expected]
    out.append({'name': 'schema', 'passed': not schema_findings, 'findings': schema_findings})
    if case['action'] == 'review-count':
        out.append({'name': 'ribbon-badge', 'passed': observation.get('badge') == expected['badge'],
                    'actual': observation.get('badge'), 'expected': expected['badge']})
    if case['action'].startswith('copy'):
        out.append({'name': 'native-plain-paste', 'passed': observation.get('copiedPlain') == expected['text'],
                    'actual': observation.get('copiedPlain'), 'expected': expected['text']})
        out.append({'name': 'native-rich-text', 'passed': observation.get('richText') == expected['text'],
                    'actual': observation.get('richText'), 'expected': expected['text']})
    if case['action'] == 'copy-classes':
        out.append({'name': 'native-rich-paste', 'passed': observation.get('richFormatted') is True})
    if 'copied' in expected:
        out.append({'name': 'clipboard-plain', 'passed': observation.get('clipboardPlain') == expected['copied'],
                    'actual': observation.get('clipboardPlain'), 'expected': expected['copied']})
    if 'hidden' in expected:
        html = observation.get('clipboardHtml')
        out.append({'name': 'clipboard-html-hidden-text', 'passed': isinstance(html, str) and bool(html)
                    and expected['hidden'] not in html, 'hidden': expected['hidden'], 'html': html})
    if case['action'] == 'list-deletion-shown':
        # The item's number before the edit and after focus leaves, the deletion the page shows in it then, and that the
        # click moved focus to the paragraph it landed on.
        for name, key in (('page-number-before', 'markerBefore'), ('page-number-after', 'markerAfter')):
            out.append({'name': name, 'passed': key in observation and observation[key] == expected['marker'],
                        'actual': observation.get(key), 'expected': expected['marker']})
        out.append({'name': 'page-deletion', 'passed': observation.get('pageDeleted') == expected['pageDeleted'],
                    'actual': observation.get('pageDeleted'), 'expected': expected['pageDeleted']})
        out.append({'name': 'focus-moved', 'passed': observation.get('focused') == case['click'],
                    'actual': observation.get('focused'), 'expected': case['click']})
    if 'citations' in expected:
        # v5: the number each note citation in the body shows on the page once focus has left, in order.
        out.append({'name': 'page-citations', 'passed': observation.get('citations') == expected['citations'],
                    'actual': observation.get('citations'), 'expected': expected['citations']})
    out.append({'name': 'browser-errors', 'passed': observation.get('pageErrors') == []})
    return out


def run(source, commit, output, validator):
    registry = editor_fixtures.validate()
    source, output = Path(source).resolve(), Path(output).resolve()
    production = verify_source(source, commit)
    validation = verify_validator(validator)
    if output.exists():
        raise ValueError('Editor output directory already exists')
    output.mkdir(parents=True)
    command = ['npm', '--prefix', str(source / 'npm'), 'run', 'build:editor-bundle']
    subprocess.run(command, check=True, timeout=180)
    files = {'npm/dist/editor.bundle.js': digest(source / 'npm/dist/editor.bundle.js')}
    files.update({path.relative_to(source).as_posix(): digest(path)
                  for path in sorted((source / 'npm/dist/wasm/_framework').rglob('*')) if path.is_file()})
    build = {'schema': 1, 'commit': commit, 'tree': production['tree'],
             'productionBuildSha256': digest(source / '.docx-bench-build.json'),
             'commands': [command], 'node': execute(['node', '--version']).strip(), 'files': files,
             'harnessSources': {name: digest(ROOT / name) for name in SOURCES},
             'manifestSha256': digest(ROOT / 'fixtures/editor/manifest.json'), 'validator': validation}
    write_json(output / 'build.json', build)
    inputs = [ROOT / c['input'] for c in registry['cases']]
    input_schema = validate_packages(validator, inputs)
    if any(input_schema.values()):
        raise ValueError('Editor inputs must have zero actual SDK findings')
    write_json(output / 'input-validation.json', input_schema)
    build['inputValidationSha256'] = digest(output / 'input-validation.json')
    write_json(output / 'build.json', build)
    subprocess.run(['node', str(ROOT / 'adapters/editor-diagnostic.mjs'), str(source),
                    str(ROOT / 'fixtures/editor/manifest.json'), str(output)], check=True, timeout=900)
    observations = read_json(output / 'observations.json')
    if (observations.get('schema') != 1 or observations.get('commit') != commit
            or observations.get('suite') != registry['suite']
            or [c['id'] for c in observations.get('cases', [])] != [c['id'] for c in registry['cases']]):
        raise ValueError('Incomplete or mismatched editor observation envelope')
    results = []
    for case, observed in zip(registry['cases'], observations['cases']):
        item = {'id': case['id'], 'control': case['control'], 'status': 'unmeasured', 'checks': []}
        if observed['inputSha256'] != case['sha256'] or digest(output / (case['id'] + '.png')) != observed['pngSha256']:
            raise ValueError('Observation input/screenshot binding changed')
        if observed['status'] == 'observed':
            saved = output / (case['id'] + '.docx')
            if digest(saved) != observed['outputSha256']:
                raise ValueError('Saved editor document binding changed')
            findings = validate_packages(validator, [saved])[str(saved)]
            item.update(status='observed', checks=checks(case, observed, package_facts(saved), findings))
            item['passed'] = all(check['passed'] for check in item['checks'])
        results.append(item)
    verify_source(source, commit)
    if editor_fixtures.validate() != registry or any(digest(source / name) != value for name, value in files.items()):
        raise ValueError('Runtime or fixtures changed during browser observation')
    if build['harnessSources'] != {name: digest(ROOT / name) for name in SOURCES}:
        raise ValueError('Editor observation code changed during the run')
    summary = {'required': len(results), 'observed': sum(c['status'] == 'observed' for c in results),
               'passed': sum(c.get('passed', False) for c in results),
               'controlsPassed': all(c.get('passed', False) for c in results if c['control'])}
    summary['complete'] = summary['observed'] == summary['required'] and summary['controlsPassed']
    result = {'schema': 1, 'suite': registry['suite'], 'commit': commit, 'scope': registry['scope'],
              'buildSha256': digest(output / 'build.json'), 'observationsSha256': digest(output / 'observations.json'),
              'summary': summary, 'cases': results}
    write_json(output / 'result.json', result)
    print(json.dumps(summary))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source', 'commit', 'output', 'validator'):
        parser.add_argument('--' + name, required=True)
    args = parser.parse_args()
    run(args.source, args.commit, args.output, args.validator)
