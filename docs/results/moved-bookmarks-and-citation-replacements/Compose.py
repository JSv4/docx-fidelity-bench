"""Compose labelled screenshot sheets and evidence.json for the redline-v67 cases (Docxodus #1957) and the editor-ui-v6
pairs (#1958) from focused runs.

Usage: Compose.py AUTHORED BEFORE FIXED EDITOR_BEFORE EDITOR_FIXED
The first three are `bench redline run --case ...` outputs over the six redline cases: the authored calibration, Docxodus
`main` before the fixes, and the head of the stack of fixes. The last two are `bench.editor` outputs on the same two
builds. Redline sheets show each package as LibreOffice exports it to PDF: the redline as opened, and the documents
LibreOffice's own Reject All and Accept All saved during the run (`bench/lo_revisions.py`). A page does not show a
bookmark, so each row also prints the checks that failed and what they found. Editor sheets place the shipped ribbon's own
end-of-action screenshots side by side with the checked facts. Nothing is retouched.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFont

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root))
from bench.common import digest, identity

out = Path(__file__).resolve().parent
folders = [Path(a).resolve() for a in sys.argv[1:6]]
redline_runs = dict(zip(('Authored calibration', 'Before', 'Fixed'), folders))
editor_runs = dict(zip(('Before', 'Fixed'), folders[3:]))
WHEN = {'Before': '(main before the fixes)', 'Fixed': '(head of the #1957 and #1958 fixes)'}
fonts = '/usr/share/fonts/truetype/dejavu/DejaVuSans'
font, mono, bold = (ImageFont.truetype(fonts + name, size) for name, size in (('.ttf', 14), ('Mono.ttf', 13), ('-Bold.ttf', 17)))
INK, MUTED, GOOD, BAD = '#16283b', '#33475b', '#21623c', '#8b4a15'


def read(path):
    return json.loads(Path(path).read_text())


def failed(checks):
    return [c['name'] for c in checks if c.get('passed') is False]


def page(docx, folder):
    """Page 1 of LibreOffice's PDF export at 96 DPI."""
    folder.mkdir(parents=True)
    copy = folder / 'page.docx'
    copy.write_bytes(docx.read_bytes())
    with tempfile.TemporaryDirectory(prefix='sheet-profile-') as profile:
        subprocess.run(['soffice', '-env:UserInstallation=' + Path(profile).as_uri(), '--headless', '--convert-to', 'pdf',
                        '--outdir', str(folder), str(copy)], capture_output=True, text=True, check=True)
    subprocess.run(['pdftoppm', '-r', '96', '-png', '-f', '1', '-l', '1', '-singlefile', str(folder / 'page.pdf'), str(folder / 'page')],
                   check=True, capture_output=True)
    return Image.open(folder / 'page.png').convert('RGB')


def ink(images):
    """The box that holds everything drawn on any of the pages, with a margin."""
    edges = [ImageChops.difference(i, Image.new('RGB', i.size, 'white')).getbbox() for i in images]
    return (max(min(e[0] for e in edges) - 12, 0), max(min(e[1] for e in edges) - 12, 0),
            max(e[2] for e in edges) + 12, max(e[3] for e in edges) + 12)


def save(sheet, cid, record):
    sheet.save(out / (cid + '.png'), optimize=True)
    record['screenshot'], record['screenshotSha256'] = cid + '.png', digest(out / (cid + '.png'))
    return record


def redline_evidence():
    manifest = read(root / 'fixtures/redline/manifest.json')
    cases = [c for c in manifest['cases'] if c['issue'] == 'JSv4/Docxodus#1957']
    reports = {label: read(folder / 'result.json') for label, folder in redline_runs.items()}
    libreoffice, = {r['contract']['environment']['libreoffice']['version'] for r in reports.values()}
    assert all(r['contract']['suiteDigest'] == identity(manifest) for r in reports.values())
    sheets = {}
    with tempfile.TemporaryDirectory(prefix='sheet-render-') as scratch:
        for case in cases:
            cid, rows, record = case['id'], [], {'kind': case['kind'], 'issue': case['issue'], 'renderers': {}}
            for label, folder in redline_runs.items():
                result = next(c for c in reports[label]['cases'] if c['id'] == cid)
                redline = folder / cid / 'candidate-redline.docx'
                assert result['status'] == 'measured' and digest(redline) == result['adapter']['outputSha256']
                views = {'Redline as opened': redline, **{f'LibreOffice {name} All': folder / cid / f'libreoffice/candidate-{name.lower()}ed.docx'
                                                          for name in ('Reject', 'Accept')}}
                panels = {view: page(docx, Path(scratch) / label / cid / str(n)) for n, (view, docx) in enumerate(views.items()) if docx.is_file()}
                record['renderers'][label] = item = {
                    'score': result['score'], 'failedChecks': failed(result['checks']), 'commit': reports[label]['candidate'],
                    'outputSha256': digest(redline), 'views': {view: digest(views[view]) for view in panels},
                    'diffs': {c['name']: c['diff'] for c in result['checks'] if c.get('passed') is False and 'diff' in c}}
                rows.append((label, item, panels))
            box = ink([image for *_, panels in rows for image in panels.values()])
            width, height = box[2] - box[0], box[3] - box[1]
            sheet = Image.new('RGB', (max(24 + 3 * (width + 16), 1300), 120 + len(rows) * (height + 100)), '#e9eef3')
            draw = ImageDraw.Draw(sheet)
            draw.text((12, 10), f'{cid}  ({case["kind"]}, {case["issue"]})', font=bold, fill=INK)
            draw.text((12, 36), case['description'][:190], font=font, fill=MUTED)
            draw.text((12, 58), f'Redline track. {libreoffice} PDF exports, page 1 at 96 DPI, cropped alike. Bookmarks are not drawn. '
                      'No Word parity claim.', font=font, fill=MUTED)
            for index, (label, item, panels) in enumerate(rows):
                y, good = 90 + index * (height + 100), item['score'] == 100
                name = label if label not in WHEN else f'Docxodus {item["commit"][:8]} {WHEN[label]}'
                draw.text((12, y), f'{name}: case score {item["score"]:g}/100', font=bold, fill=GOOD if good else BAD)
                draw.text((12, y + 26), 'every applicable check passes' if good else ('failed: ' + ', '.join(item['failedChecks']))[:200],
                          font=mono, fill=GOOD if good else BAD)
                for column, (view, image) in enumerate(panels.items()):
                    draw.text((12 + column * (width + 16), y + 50), view, font=font, fill=MUTED)
                    sheet.paste(image.crop(box), (12 + column * (width + 16), y + 72))
            sheets[cid] = save(sheet, cid, record)
    return {'suite': manifest['suite']['id'], 'metric': reports['Fixed']['contract']['metric']['version'], 'libreoffice': libreoffice,
            'builds': {label: r['candidate'] for label, r in reports.items()}, 'cases': sheets}


def editor_evidence():
    registry = read(root / 'fixtures/editor/manifest.json')
    cases = [c for c in registry['cases'] if c.get('issue') == 'JSv4/Docxodus#1958']
    results = {label: read(folder / 'result.json') for label, folder in editor_runs.items()}
    observations = {label: read(folder / 'observations.json') for label, folder in editor_runs.items()}
    for label, folder in editor_runs.items():
        assert results[label]['suite'] == registry['suite'] and results[label]['summary']['complete']
        assert read(folder / 'build.json')['manifestSha256'] == digest(root / 'fixtures/editor/manifest.json')
    sheets, width = {}, 1000
    for case in cases:
        cid, record = case['id'], {'control': case['control'], 'issue': case['issue'], 'renderers': {}}
        sheet = Image.new('RGB', (24 + 2 * (width + 16), 582), '#e9eef3')
        draw = ImageDraw.Draw(sheet)
        draw.text((12, 10), f'{cid}  ({"control" if case["control"] else "reproducer"}, {case["issue"]})', font=bold, fill=INK)
        draw.text((12, 36), f'Editor diagnostic {registry["suite"]}: shipped ribbon in Chromium {observations["Fixed"]["browser"]}, '
                  f'end-of-action screenshot.', font=font, fill=MUTED)
        draw.text((12, 58), 'Keys: ' + json.dumps(case['keys']), font=mono, fill=MUTED)
        draw.text((12, 80), 'Expected: ' + json.dumps({k: v for k, v in case['expected'].items() if v}), font=mono, fill=MUTED)
        for index, (label, folder) in enumerate(editor_runs.items()):
            outcome = next(c for c in results[label]['cases'] if c['id'] == cid)
            observed = next(c for c in observations[label]['cases'] if c['id'] == cid)
            png, commit, x = folder / (cid + '.png'), results[label]['commit'], 12 + index * (width + 16)
            assert digest(png) == observed['pngSha256'] and digest(folder / (cid + '.docx')) == observed['outputSha256']
            cited = next(c['actual'] for c in outcome['checks'] if c['name'] == 'cited')
            record['renderers'][label] = {'commit': commit, 'passed': outcome['passed'], 'failedChecks': failed(outcome['checks']),
                                          'cited': cited, 'pngSha256': observed['pngSha256'], 'outputSha256': observed['outputSha256']}
            colour = GOOD if outcome['passed'] else BAD
            draw.text((x, 114), f'Docxodus {commit[:8]} {WHEN[label]}: {"PASS" if outcome["passed"] else "FAIL"}', font=bold, fill=colour)
            draw.text((x, 140), f'saved, ^ is the citation: {json.dumps(cited)}', font=mono, fill=colour)
            sheet.paste(Image.open(png).convert('RGB').crop((20, 80, 20 + width, 480)), (x, 168))
        sheets[cid] = save(sheet, cid, record)
    earlier = {c['id'] for c in registry['cases']} - set(sheets)
    return {'suite': registry['suite'], 'browser': observations['Fixed']['browser'], 'cases': sheets,
            'builds': {label: r['commit'] for label, r in results.items()}, 'summaries': {label: r['summary'] for label, r in results.items()},
            'earlierCases': {c: {label: next(k['passed'] for k in r['cases'] if k['id'] == c) for label, r in results.items()} for c in sorted(earlier)}}


evidence = {'schema': 1, 'scope': 'Focused runs of the six new comparison cases, and of the whole editor diagnostic; not a suite score. '
            'No reference application capture.',
            'composeSha256': digest(Path(__file__)), 'redline': redline_evidence(), 'editor': editor_evidence()}
(out / 'evidence.json').write_text(json.dumps(evidence, indent=2, sort_keys=True) + '\n', newline='\n')
print('Composed', len(evidence['redline']['cases']) + len(evidence['editor']['cases']), 'sheets')
