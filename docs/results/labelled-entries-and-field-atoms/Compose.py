"""Compose labelled screenshot sheets and evidence.json for the #1892 and #1886 cases from focused runs.

Usage: Compose.py AUTHORED BASELINE FIXED_STACK FIXED_1900 EDITOR_BASELINE EDITOR_FIXED
The first four are `bench redline run --case ...` outputs: the authored calibration, the baseline, the fixed stack head
(#1904, measured for the #1886 cases) and the #1900 head (measured for the #1892 cases); the last two are
`bench.editor` outputs. Redline sheets show each package as LibreOffice exports it to PDF: the redline as opened, and
the documents LibreOffice's own Reject All and Accept All saved during the run (`bench/lo_revisions.py`). Editor sheets
place the shipped ribbon's own end-of-action screenshots side by side with the checked facts. Nothing is retouched.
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
authored_run, baseline_run, stack_run, label_run, editor_baseline, editor_fixed = (Path(a).resolve() for a in sys.argv[1:7])
ISSUES = ('JSv4/Docxodus#1892', 'JSv4/Docxodus#1886')
EDITOR_CASES = [p + s for p in ('atom-edits', 'atom-delete', 'tab-after-typing', 'clipboard-html') for s in ('', '-control')]
font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 14)
mono = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf', 13)
bold = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 17)
INK, MUTED, GOOD, BAD = '#16283b', '#33475b', '#21623c', '#8b4a15'


def read(path):
    return json.loads(Path(path).read_text())


def failed(checks):
    return [c['name'] for c in checks if c.get('passed') is False]


def render(docx, folder):
    """Page 1 of LibreOffice's PDF export at 96 DPI."""
    with tempfile.TemporaryDirectory(prefix='sheet-profile-') as profile:
        subprocess.run(['soffice', '-env:UserInstallation=' + Path(profile).as_uri(), '--headless', '--convert-to', 'pdf',
                        '--outdir', str(folder), str(docx)], capture_output=True, text=True, check=True)
    pdf = folder / (docx.stem + '.pdf')
    subprocess.run(['pdftoppm', '-r', '96', '-png', '-f', '1', '-l', '1', '-singlefile', str(pdf), str(folder / docx.stem)],
                   check=True, capture_output=True)
    return pdf, folder / (docx.stem + '.png')


manifest = read(root / 'fixtures/redline/manifest.json')
cases = [c for c in manifest['cases'] if c['issue'] in ISSUES]
redline_runs = {'Authored calibration': authored_run, 'Baseline': baseline_run, 'Fixed stack': stack_run, 'Fixed #1900': label_run}
FIXED = {'JSv4/Docxodus#1886': 'Fixed stack', 'JSv4/Docxodus#1892': 'Fixed #1900'}
HEADS = {'Fixed stack': '#1904 stack head', 'Fixed #1900': '#1900 head'}
reports = {label: read(folder / 'result.json') for label, folder in redline_runs.items()}
for label, report in reports.items():
    assert report['contract']['suiteDigest'] == identity(manifest)
    measured = {c['id']: c for c in report['cases']}
    assert all(measured[c['id']]['status'] == 'measured' for c in cases if label not in FIXED.values() or FIXED[c['issue']] == label)
evidence = {'schema': 1, 'scope': 'Focused runs of the new cases only; not a suite score. No reference application capture.',
            'composeSha256': digest(Path(__file__)), 'redline': {'suite': manifest['suite']['id'],
            'builds': {label: report['candidate'] for label, report in reports.items()},
            'metric': reports['Fixed stack']['contract']['metric']['version'], 'cases': {}},
            'editor': {'cases': {}}}
with tempfile.TemporaryDirectory(prefix='sheet-render-') as scratch:
    scratch = Path(scratch)
    for case in cases:
        cid, rows, record = case['id'], [], {'kind': case['kind'], 'issue': case['issue'], 'renderers': {}}
        for label in ('Authored calibration', 'Baseline', FIXED[case['issue']]):
            folder = redline_runs[label]
            result = next(c for c in reports[label]['cases'] if c['id'] == cid)
            redline = folder / cid / 'candidate-redline.docx'
            assert digest(redline) == result['adapter']['outputSha256']
            panels, item = [], {'score': result['score'], 'failedChecks': failed(result['checks']), 'outputSha256': digest(redline),
                                'commit': reports[label]['candidate']}
            for check in result['checks']:
                if check['name'] == 'assertion-renumbered-labels' and not check['passed']:
                    item['renumberedLabels'] = {'observed': check['observed'], 'moves': check['moves']}
                if check['name'] == 'assertion-untracked-text' and not check['passed']:
                    item['untrackedMissing'] = check['missing']
            for number, (view, docx) in enumerate((('Redline as opened', redline),
                                                    ('LibreOffice Reject All', folder / cid / 'libreoffice/candidate-rejected.docx'),
                                                    ('LibreOffice Accept All', folder / cid / 'libreoffice/candidate-accepted.docx'))):
                if not docx.is_file():
                    panels.append((view, None))
                    continue
                target = scratch / label.split()[0] / cid / str(number)
                target.mkdir(parents=True)
                copy = target / 'page.docx'
                copy.write_bytes(docx.read_bytes())
                pdf, png = render(copy, target)
                item.setdefault('views', {})[view] = {'docxSha256': digest(docx), 'pdfSha256': digest(pdf)}
                panels.append((view, Image.open(png).convert('RGB')))
            rows.append((label, reports[label]['candidate'], result['score'], item['failedChecks'], panels))
            record['renderers'][label.split()[0]] = item
        images = [image for *_, panels in rows for _, image in panels if image is not None]
        box = None
        for image in images:
            edge = ImageChops.difference(image, Image.new('RGB', image.size, 'white')).getbbox()
            box = edge if box is None else (min(box[0], edge[0]), min(box[1], edge[1]), max(box[2], edge[2]), max(box[3], edge[3]))
        box = (max(box[0] - 12, 0), max(box[1] - 12, 0), box[2] + 12, box[3] + 12)
        cell_w, cell_h = box[2] - box[0], box[3] - box[1]
        sheet = Image.new('RGB', (max(24 + 3 * (cell_w + 16), 1200), 130 + len(rows) * (cell_h + 94)), '#e9eef3')
        draw = ImageDraw.Draw(sheet)
        draw.text((12, 10), f'{cid}  ({case["kind"]}, {case["issue"]})', font=bold, fill=INK)
        draw.text((12, 36), case['description'], font=font, fill=MUTED)
        draw.text((12, 58), 'Redline track. Columns: the redline as opened, after LibreOffice Reject All, after LibreOffice Accept All.',
                  font=font, fill=MUTED)
        draw.text((12, 78), 'LibreOffice 25.8.7.3 PDF exports, page 1 at 96 DPI, cropped alike. No Word parity claim.', font=font, fill=MUTED)
        for index, (label, commit, score, failures, panels) in enumerate(rows):
            y = 116 + index * (cell_h + 94)
            name = (label if label.startswith('Authored') else 'Baseline Docxodus ' + commit[:8] if label == 'Baseline'
                    else f'Fixed Docxodus {commit[:8]} ({HEADS[label]})')
            draw.text((12, y), f'{name}: case score {score:g}/100', font=bold, fill=GOOD if score == 100 else BAD)
            draw.text((12, y + 26), ('failed: ' + ', '.join(failures)) if failures else 'every applicable check passes',
                      font=mono, fill=BAD if failures else GOOD)
            for column, (view, image) in enumerate(panels):
                x = 12 + column * (cell_w + 16)
                y = 116 + index * (cell_h + 94) + 52
                draw.text((x, y - 2), view, font=font, fill=MUTED)
                if image is None:
                    draw.text((x, y + 20), 'not produced', font=font, fill=MUTED)
                else:
                    sheet.paste(image.crop(box), (x, y + 18))
        target = out / (cid + '.png')
        sheet.save(target, optimize=True)
        record['screenshot'], record['screenshotSha256'] = target.name, digest(target)
        evidence['redline']['cases'][cid] = record

# The numbered-entry cases share the aligner the #1892 fix changed; record their outcomes in every run too.
related = [c['id'] for c in manifest['cases'] if c['id'].startswith('redline-numbered-entry-')]
evidence['redline']['relatedCases'] = {cid: {label: next(c['score'] for c in report['cases'] if c['id'] == cid)
                                             for label, report in reports.items()} for cid in related}
evidence['redline']['measuredBy'] = {issue: reports[label]['candidate'] for issue, label in FIXED.items()}

editor_runs = {'Baseline': editor_baseline, 'Fixed': editor_fixed}
editor_reports = {label: (read(folder / 'result.json'), read(folder / 'observations.json'), read(folder / 'build.json'))
                  for label, folder in editor_runs.items()}
registry = read(root / 'fixtures/editor/manifest.json')
evidence['editor'].update(suite=registry['suite'], builds={label: r[0]['commit'] for label, r in editor_reports.items()},
                          browser=editor_reports['Fixed'][1]['browser'])
for label, (result, observations, build) in editor_reports.items():
    assert result['suite'] == registry['suite'] and result['summary']['complete']
    assert build['manifestSha256'] == digest(root / 'fixtures/editor/manifest.json')
evidence['editor']['v1Cases'] = {case['id']: {label: next(c['passed'] for c in r[0]['cases'] if c['id'] == case['id'])
                                              for label, r in editor_reports.items()}
                                  for case in registry['cases'] if case['id'] not in EDITOR_CASES}
for cid in EDITOR_CASES:
    case = next(c for c in registry['cases'] if c['id'] == cid)
    columns, record = [], {'control': case['control'], 'renderers': {}}
    for label, folder in editor_runs.items():
        result, observations, _ = editor_reports[label]
        outcome = next(c for c in result['cases'] if c['id'] == cid)
        observed = next(c for c in observations['cases'] if c['id'] == cid)
        png = folder / (cid + '.png')
        assert digest(png) == observed['pngSha256'] and digest(folder / (cid + '.docx')) == observed['outputSha256']
        lines = []
        for check in outcome['checks']:
            if check['name'] in ('shown', 'fields', 'code', 'text', 'clipboard-plain'):
                lines.append(f"{'PASS' if check['passed'] else 'FAIL'} {check['name']}: {json.dumps(check['actual'])}")
            elif check['name'] == 'clipboard-html-hidden-text':
                html = check.get('html') or ''
                at = html.find(check['hidden'])
                lines.append(f"{'PASS' if check['passed'] else 'FAIL'} clipboard HTML holds {check['hidden']!r}: "
                             + (repr(html[max(at - 40, 0):at + 30]) if at >= 0 else 'no'))
            elif not check['passed']:
                lines.append(f"FAIL {check['name']}")
        record['renderers'][label] = {'passed': outcome['passed'], 'failedChecks': failed(outcome['checks']),
                                      'pngSha256': observed['pngSha256'], 'outputSha256': observed['outputSha256']}
        columns.append((label, result['commit'], outcome['passed'], lines, Image.open(png).convert('RGB').crop((20, 80, 1230, 620))))
    width = 1210
    sheet = Image.new('RGB', (24 + 2 * (width + 16), 700 + 22 * max(len(c[3]) for c in columns)), '#e9eef3')
    draw = ImageDraw.Draw(sheet)
    draw.text((12, 10), f'{cid}  ({"control" if case["control"] else "reproducer"}, JSv4/Docxodus#1886)', font=bold, fill=INK)
    gesture = {k: case[k] for k in ('typing', 'caret', 'typed') if k in case}
    draw.text((12, 36), f'Editor diagnostic {registry["suite"]}: shipped ribbon in Chromium {editor_reports["Fixed"][1]["browser"]}, '
              f'end-of-action screenshot. Action {case["action"]} {json.dumps(gesture)}', font=font, fill=MUTED)
    draw.text((12, 58), 'Expected: ' + json.dumps({k: v for k, v in case['expected'].items()
                                                  if k in ('shown', 'fields', 'code', 'copied', 'hidden')}), font=mono, fill=MUTED)
    for index, (label, commit, passed, lines, image) in enumerate(columns):
        x = 12 + index * (width + 16)
        draw.text((x, 92), f'{label} Docxodus {commit[:8]}: {"PASS" if passed else "FAIL"}', font=bold, fill=GOOD if passed else BAD)
        sheet.paste(image, (x, 120))
        for line, text in enumerate(lines):
            draw.text((x, 672 + 22 * line), text[:150], font=mono, fill=GOOD if text.startswith('PASS') else BAD)
    target = out / (cid + '.png')
    sheet.save(target, optimize=True)
    record['screenshot'], record['screenshotSha256'] = target.name, digest(target)
    evidence['editor']['cases'][cid] = record
(out / 'evidence.json').write_text(json.dumps(evidence, indent=2, sort_keys=True) + '\n', newline='\n')
print('Composed', len(cases) + len(EDITOR_CASES), 'sheets')
