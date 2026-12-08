"""Compose labelled screenshot sheets and evidence.json for the #1894, #1906, #1907, #1898 and #1899 cases, and those found in
review of #1923, from focused runs.

Usage: Compose.py AUTHORED BASELINE FIXED EDITOR_BASELINE EDITOR_MAIN EDITOR_FOLLOW_UP
The first three are `bench redline run --case ...` outputs: the authored calibration, the baseline and the #1894 fix's
head; the last three are `bench.editor` outputs: the baseline, Docxodus main with the editor fixes merged, and the head
of the follow-up to #1915. The earlier pairs compare the baseline with main; the follow-up pairs, main with that head. Redline sheets show
each package as LibreOffice exports it to PDF: the redline as opened, and the documents LibreOffice's own Reject All and
Accept All saved during the run (`bench/lo_revisions.py`). Editor sheets place the shipped ribbon's own end-of-action
screenshots side by side with the checked facts. Nothing is retouched.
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
authored_run, baseline_run, fixed_run, editor_baseline, editor_main, editor_follow_up = (Path(a).resolve() for a in sys.argv[1:7])
ISSUE = 'JSv4/Docxodus#1894'
EDITOR_PAIRS = ('picture-backspace', 'picture-typing', 'break-before-field', 'space-after-field', 'empty-field-typing',
                'host-copy', 'link-display-text')
FOLLOW_UP_PAIRS = ('script-link-display-text', 'backspace-beside-citation', 'delete-before-citation-tab',
                   'delete-before-citation-join', 'backspace-over-deletion-to-citation', 'delete-end-of-split-note-part')
# The baseline predates the editable merge-built link (#1899): of every control, it fails only these.
BASELINE_FAILING_CONTROLS = {'script-link-display-text-control', 'backspace-beside-citation-control'}
EDITOR_CASES = [p + s for p in EDITOR_PAIRS + FOLLOW_UP_PAIRS for s in ('', '-control')]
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
cases = [c for c in manifest['cases'] if c['issue'] == ISSUE]
redline_runs = {'Authored calibration': authored_run, 'Baseline': baseline_run, 'Fixed': fixed_run}
reports = {label: read(folder / 'result.json') for label, folder in redline_runs.items()}
for label, report in reports.items():
    assert report['contract']['suiteDigest'] == identity(manifest)
    measured = {c['id']: c for c in report['cases']}
    assert all(measured[c['id']]['status'] == 'measured' for c in cases)
OFFICE = {report['contract']['environment']['libreoffice']['version'] for report in reports.values()}
assert len(OFFICE) == 1, OFFICE
OFFICE = OFFICE.pop()
OFFICE_NAME = ' '.join(OFFICE.split()[:2])
# The sheets are rendered here, by the LibreOffice the runs used.
assert subprocess.run(['soffice', '--version'], capture_output=True, text=True, check=True).stdout.strip().startswith(OFFICE)
evidence = {'schema': 1, 'scope': 'Focused runs of the new cases only; not a suite score. No reference application capture.',
            'composeSha256': digest(Path(__file__)), 'redline': {'suite': manifest['suite']['id'], 'libreoffice': OFFICE,
            'builds': {label: report['candidate'] for label, report in reports.items()},
            'metric': reports['Fixed']['contract']['metric']['version'], 'cases': {}},
            'editor': {'cases': {}}}
with tempfile.TemporaryDirectory(prefix='sheet-render-') as scratch:
    scratch = Path(scratch)
    for case in cases:
        cid, rows, record = case['id'], [], {'kind': case['kind'], 'issue': case['issue'], 'renderers': {}}
        for label, folder in redline_runs.items():
            result = next(c for c in reports[label]['cases'] if c['id'] == cid)
            redline = folder / cid / 'candidate-redline.docx'
            assert digest(redline) == result['adapter']['outputSha256']
            panels, item = [], {'score': result['score'], 'failedChecks': failed(result['checks']), 'outputSha256': digest(redline),
                                'commit': reports[label]['candidate']}
            for check in result['checks']:
                if check['name'] == 'assertion-revision-count' and not check['passed']:
                    item['revisionCount'] = {k: check[k] for k in ('observed', 'max') if k in check}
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
        draw.text((12, 36), case['description'][:190], font=font, fill=MUTED)
        draw.text((12, 58), 'Redline track. Columns: the redline as opened, after LibreOffice Reject All, after LibreOffice Accept All.',
                  font=font, fill=MUTED)
        draw.text((12, 78), f'{OFFICE_NAME} PDF exports, page 1 at 96 DPI, cropped alike. No Word parity claim.', font=font, fill=MUTED)
        for index, (label, commit, score, failures, panels) in enumerate(rows):
            y = 116 + index * (cell_h + 94)
            name = (label if label.startswith('Authored') else 'Baseline Docxodus ' + commit[:8] if label == 'Baseline'
                    else f'Fixed Docxodus {commit[:8]} (#1908 head)')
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

editor_runs = {'Baseline': editor_baseline, 'Main': editor_main, 'Follow-up': editor_follow_up}
editor_reports = {label: (read(folder / 'result.json'), read(folder / 'observations.json'), read(folder / 'build.json'))
                  for label, folder in editor_runs.items()}
registry = read(root / 'fixtures/editor/manifest.json')
evidence['editor'].update(suite=registry['suite'], builds={label: r[0]['commit'] for label, r in editor_reports.items()},
                          browser=editor_reports['Follow-up'][1]['browser'])
assert len({r[1]['browser'] for r in editor_reports.values()}) == 1
for label, (result, observations, build) in editor_reports.items():
    # Every case is observed on each build, and every control passes on main and the follow-up head. The baseline
    # predates the editable merge-built link (#1899), so it fails the controls named above and no other; the follow-up
    # pairs are shown on main and the follow-up head.
    assert result['suite'] == registry['suite'] and result['summary']['observed'] == result['summary']['required']
    failing_controls = {c['id'] for c in result['cases'] if c['control'] and not c['passed']}
    assert failing_controls == (BASELINE_FAILING_CONTROLS if label == 'Baseline' else set()), (label, failing_controls)
    assert label == 'Baseline' or result['summary']['complete']
    assert build['manifestSha256'] == digest(root / 'fixtures/editor/manifest.json')
evidence['editor']['earlierCases'] = {case['id']: {label: next(c['passed'] for c in r[0]['cases'] if c['id'] == case['id'])
                                                   for label, r in editor_reports.items()}
                                      for case in registry['cases'] if case['id'] not in EDITOR_CASES}
FACTS = ('shown', 'fields', 'code', 'text', 'sequence', 'tabs', 'notes', 'paragraphs', 'noteParagraphs', 'noteText',
         'clipboard-plain')


def shortened(value):
    """A fact as JSON, a long one shown by its two ends and its length."""
    text = json.dumps(value, ensure_ascii=False)
    return text if len(text) <= 90 else f'{text[:40]} … {text[-40:]} ({len(value)} characters)'


def steps_text(steps):
    """The steps in order, a run of the same step written once with its count."""
    out = []
    for step in steps:
        if out and out[-1][0] == step:
            out[-1][1] += 1
        else:
            out.append([step, 1])
    return ', '.join(json.dumps(step, ensure_ascii=False) + (f' x{n}' if n > 1 else '') for step, n in out)
for cid in EDITOR_CASES:
    case = next(c for c in registry['cases'] if c['id'] == cid)
    columns, record = [], {'control': case['control'], 'issue': case['issue'], 'renderers': {}}
    # Each pair is shown before and after its own fix.
    shown = ('Main', 'Follow-up') if case['pair'] in FOLLOW_UP_PAIRS else ('Baseline', 'Main')
    if case['pair'] in FOLLOW_UP_PAIRS:
        # Not shown on a sheet, but recorded: how the baseline did on this case.
        outcome = next(c for c in editor_reports['Baseline'][0]['cases'] if c['id'] == cid)
        record['baseline'] = {'commit': editor_reports['Baseline'][0]['commit'], 'passed': outcome['passed'],
                              'failedChecks': failed(outcome['checks'])}
        # Apart from the controls it predates, the baseline fails each reproducer and passes each control, as main does.
        if case['pair'] + '-control' not in BASELINE_FAILING_CONTROLS:
            assert outcome['passed'] == case['control'], (cid, 'Baseline')
    for index, (label, folder) in enumerate((label, editor_runs[label]) for label in shown):
        result, observations, _ = editor_reports[label]
        outcome = next(c for c in result['cases'] if c['id'] == cid)
        observed = next(c for c in observations['cases'] if c['id'] == cid)
        # A control passes in both columns; a reproducer fails before its fix and passes with it.
        assert outcome['passed'] if case['control'] else outcome['passed'] == (index == 1), (cid, label)
        png = folder / (cid + '.png')
        assert digest(png) == observed['pngSha256'] and digest(folder / (cid + '.docx')) == observed['outputSha256']
        lines = []
        for check in outcome['checks']:
            if check['name'] in FACTS:
                lines.append(f"{'PASS' if check['passed'] else 'FAIL'} {check['name']}: {shortened(check['actual'])}")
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
    draw.text((12, 10), f'{cid}  ({"control" if case["control"] else "reproducer"}, {case["issue"]})', font=bold, fill=INK)
    draw.text((12, 36), f'Editor diagnostic {registry["suite"]}: shipped ribbon in Chromium {editor_reports["Follow-up"][1]["browser"]}, '
              f'{case["view"]} view, end-of-action screenshot. Steps: {steps_text(case["steps"])}'[:300], font=font, fill=MUTED)
    draw.text((12, 58), 'Expected: ' + ', '.join(f'{k}: {shortened(v)}' for k, v in case['expected'].items()
                                                 if k in FACTS + ('copied', 'hidden'))[:240], font=mono, fill=MUTED)
    for index, (label, commit, passed, lines, image) in enumerate(columns):
        x = 12 + index * (width + 16)
        role = 'Before the fix' if index == 0 else 'With the fix'
        draw.text((x, 92), f'{role}, Docxodus {label.lower()} {commit[:8]}: {"PASS" if passed else "FAIL"}', font=bold,
                  fill=GOOD if passed else BAD)
        sheet.paste(image, (x, 120))
        for line, text in enumerate(lines):
            draw.text((x, 672 + 22 * line), text[:150], font=mono, fill=GOOD if text.startswith('PASS') else BAD)
    target = out / (cid + '.png')
    sheet.save(target, optimize=True)
    record['screenshot'], record['screenshotSha256'] = target.name, digest(target)
    evidence['editor']['cases'][cid] = record
(out / 'evidence.json').write_text(json.dumps(evidence, indent=2, sort_keys=True) + '\n', newline='\n')
print('Composed', len(cases) + len(EDITOR_CASES), 'sheets')
