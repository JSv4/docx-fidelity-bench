"""Compose labelled screenshot sheets and evidence.json for the Docxodus #1939 redline cases and the #1924-#1928 editor
cases from focused runs.

Usage: Compose.py AUTHORED BEFORE FIX_1939 FIXED EDITOR_BEFORE EDITOR_FIXED [V3_BEFORE V3_FIXED]
The first four are `bench redline run --case ...` outputs: the authored calibration, Docxodus `main` before the fixes,
the head of the #1939 fix and `main` with the fixes merged; the next two are `bench.editor` outputs on the two `main`
commits. The
optional last two are outputs of the `editor-ui-v3` runner (the repository before this change) on the same two builds;
evidence.json then records, per build, which earlier cases it observed differently from this runner (checks, saved
facts and observations other than digests). Redline
sheets show each package as LibreOffice exports it to PDF: the redline as opened, and the documents LibreOffice's own
Reject All and Accept All saved during the run (`bench/lo_revisions.py`). Editor sheets place the shipped ribbon's own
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
authored_run, main_run, fix_run, stack_run, editor_main, editor_stack = (Path(a).resolve() for a in sys.argv[1:7])
REDLINE_ISSUE = 'JSv4/Docxodus#1939'
EDITOR_ISSUES = {f'JSv4/Docxodus#{n}' for n in (1924, 1925, 1926, 1927, 1928)}
RELATED = ['redline-indented-copy', 'redline-indented-copy-control', 'redline-picture-bullet-inserted',
           'redline-picture-bullet-symbol-control', 'redline-picture-bullet-shared-id', 'redline-numbered-entry-insert',
           'redline-numbered-entry-remove', 'redline-numbered-entry-append-control', 'redline-style-id-cross-type',
           'redline-style-id-same-type-control', 'redline-field-default-spacing-simple', 'redline-field-default-spacing-complex',
           'redline-field-default-spacing-literal-control', 'redline-default-spacing-document-defaults',
           'redline-default-spacing-normal-style-control', 'redline-default-spacing-missing-default',
           'redline-default-spacing-stated-default-control']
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
cases = [c for c in manifest['cases'] if c['issue'] == REDLINE_ISSUE]
redline_runs = {'Authored calibration': authored_run, 'Before': main_run, 'Fix #1943': fix_run, 'Fixed': stack_run}
reports = {label: read(folder / 'result.json') for label, folder in redline_runs.items()}
libreoffice = {read(folder / 'result.json')['contract']['environment']['libreoffice']['version'] for folder in redline_runs.values()}
assert len(libreoffice) == 1
libreoffice = libreoffice.pop()
for label, report in reports.items():
    assert report['contract']['suiteDigest'] == identity(manifest)
    measured = {c['id']: c for c in report['cases']}
    assert all(measured[c['id']]['status'] == 'measured' for c in cases + [{'id': r} for r in RELATED])
evidence = {'schema': 1, 'scope': 'Focused runs of the new cases and related ones only; not a suite score. No reference application capture.',
            'composeSha256': digest(Path(__file__)), 'redline': {'suite': manifest['suite']['id'], 'libreoffice': libreoffice,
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
                if check['name'] == 'assertion-revision-count':
                    item['revisionCount'] = check['observed']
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
            rows.append((label, reports[label]['candidate'], result['score'], item, panels))
            record['renderers'][label] = item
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
        draw.text((12, 78), f'{libreoffice} PDF exports, page 1 at 96 DPI, cropped alike. No Word parity claim.',
                  font=font, fill=MUTED)
        for index, (label, commit, score, item, panels) in enumerate(rows):
            y = 116 + index * (cell_h + 94)
            name = (label if label.startswith('Authored') else f'Docxodus {commit[:8]} '
                    + {'Before': '(main before the fixes)', 'Fix #1943': '(head of #1943, the #1939 fix)', 'Fixed': '(main with #1942 to #1948 merged)'}[label])
            count = f', revision records {item["revisionCount"]}' if 'revisionCount' in item else ''
            draw.text((12, y), f'{name}: case score {score:g}/100{count}', font=bold, fill=GOOD if score == 100 else BAD)
            draw.text((12, y + 26), ('failed: ' + ', '.join(item['failedChecks'])) if item['failedChecks'] else 'every applicable check passes',
                      font=mono, fill=BAD if item['failedChecks'] else GOOD)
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
evidence['redline']['relatedCases'] = {cid: {label: next(c['score'] for c in report['cases'] if c['id'] == cid)
                                             for label, report in reports.items()} for cid in RELATED}

editor_runs = {'Before': editor_main, 'Fixed': editor_stack}
editor_reports = {label: (read(folder / 'result.json'), read(folder / 'observations.json'), read(folder / 'build.json'))
                  for label, folder in editor_runs.items()}
registry = read(root / 'fixtures/editor/manifest.json')
EDITOR_CASES = [c['id'] for c in registry['cases'] if c.get('issue') in EDITOR_ISSUES]
evidence['editor'].update(suite=registry['suite'], builds={label: r[0]['commit'] for label, r in editor_reports.items()},
                          browser=editor_reports['Fixed'][1]['browser'],
                          summaries={label: r[0]['summary'] for label, r in editor_reports.items()})
for label, (result, observations, build) in editor_reports.items():
    assert result['suite'] == registry['suite'] and result['summary']['complete']
    assert build['manifestSha256'] == digest(root / 'fixtures/editor/manifest.json')
if len(sys.argv) > 8:
    from bench import editor as editor_module
    evidence['editor']['v3Runner'] = {}
    for label, folder in zip(editor_runs, (Path(a).resolve() for a in sys.argv[7:9])):
        old_result, old_observations = read(folder / 'result.json'), read(folder / 'observations.json')
        assert old_result['commit'] == editor_reports[label][0]['commit']
        new_result, new_observations = editor_reports[label][0], editor_reports[label][1]
        strip = lambda o: {k: v for k, v in o.items() if k not in ('outputSha256', 'pngSha256')}
        differing = []
        for case in old_result['cases']:
            new = next(c for c in new_result['cases'] if c['id'] == case['id'])
            same = ([(c['name'], c['passed'], c.get('actual')) for c in case['checks']]
                    == [(c['name'], c['passed'], c.get('actual')) for c in new['checks']]
                    and editor_module.package_facts(folder / (case['id'] + '.docx'))
                    == editor_module.package_facts(editor_runs[label] / (case['id'] + '.docx'))
                    and strip(next(o for o in old_observations['cases'] if o['id'] == case['id']))
                    == strip(next(o for o in new_observations['cases'] if o['id'] == case['id'])))
            if not same:
                differing.append(case['id'])
        evidence['editor']['v3Runner'][label] = {'suite': old_result['suite'], 'summary': old_result['summary'],
                                                 'cases': len(old_result['cases']), 'differing': differing}
evidence['editor']['earlierCases'] = {case['id']: {label: next(c['passed'] for c in r[0]['cases'] if c['id'] == case['id'])
                                                   for label, r in editor_reports.items()}
                                      for case in registry['cases'] if case['id'] not in EDITOR_CASES}
SHOWN = ('text', 'shown', 'tabs', 'fields', 'marked', 'flow', 'paragraphs', 'notes', 'noteParagraphs', 'noteText', 'bold', 'page-citations')
for cid in EDITOR_CASES:
    case = next(c for c in registry['cases'] if c['id'] == cid)
    columns, record = [], {'control': case['control'], 'issue': case['issue'], 'renderers': {}}
    for label, folder in editor_runs.items():
        result, observations, _ = editor_reports[label]
        outcome = next(c for c in result['cases'] if c['id'] == cid)
        observed = next(c for c in observations['cases'] if c['id'] == cid)
        png = folder / (cid + '.png')
        assert digest(png) == observed['pngSha256'] and digest(folder / (cid + '.docx')) == observed['outputSha256']
        lines = []
        for check in outcome['checks']:
            if check['name'] in SHOWN:
                lines.append(f"{'PASS' if check['passed'] else 'FAIL'} {check['name']}: {json.dumps(check['actual'])}")
            elif not check['passed']:
                lines.append(f"FAIL {check['name']}")
        if observed.get('clicks'):
            lines.append('note: ' + '; '.join(f"a click on the {c['where']}'s centre would reach {c['centre']}"
                                              for c in observed['clicks'] if c.get('centre') not in (None, 'number')))
        record['renderers'][label] = {'commit': result['commit'], 'passed': outcome['passed'], 'failedChecks': failed(outcome['checks']),
                                      'pngSha256': observed['pngSha256'], 'outputSha256': observed['outputSha256'],
                                      **({'clicks': observed['clicks']} if observed.get('clicks') else {}),
                                      **({'citations': observed['citations']} if 'citations' in case['expected'] else {})}
        columns.append((label, result['commit'], outcome['passed'], [l for l in lines if l != 'note: '],
                        Image.open(png).convert('RGB').crop((20, 80, 1230, 620))))
    width = 1210
    sheet = Image.new('RGB', (24 + 2 * (width + 16), 716 + 22 * max(len(c[3]) for c in columns)), '#e9eef3')
    draw = ImageDraw.Draw(sheet)
    draw.text((12, 10), f'{cid}  ({"control" if case["control"] else "reproducer"}, {case["issue"]})', font=bold, fill=INK)
    gesture = {k: case[k] for k in ('keys', 'revisions') if k in case}
    draw.text((12, 36), f'Editor diagnostic {registry["suite"]}: shipped ribbon in Chromium {editor_reports["Fixed"][1]["browser"]}, '
              f'end-of-action screenshot. Keys: {json.dumps(gesture)}'[:230], font=font, fill=MUTED)
    draw.text((12, 58), ('Expected: ' + json.dumps({k: v for k, v in case['expected'].items()
                                                   if k not in ('tabs', 'insertions', 'rangeMarkers') or v}))[:200], font=mono, fill=MUTED)
    for index, (label, commit, passed, lines, image) in enumerate(columns):
        x = 12 + index * (width + 16)
        name = f'Docxodus {commit[:8]} ' + ('(main before the fixes)' if label == 'Before' else '(main with #1942 to #1948 merged)')
        draw.text((x, 92), f'{name}: {"PASS" if passed else "FAIL"}', font=bold, fill=GOOD if passed else BAD)
        sheet.paste(image, (x, 120))
        for line, text in enumerate(lines):
            draw.text((x, 672 + 22 * line), text[:150], font=mono, fill=GOOD if text.startswith('PASS') else MUTED if text.startswith('note') else BAD)
    target = out / (cid + '.png')
    sheet.save(target, optimize=True)
    record['screenshot'], record['screenshotSha256'] = target.name, digest(target)
    evidence['editor']['cases'][cid] = record
(out / 'evidence.json').write_text(json.dumps(evidence, indent=2, sort_keys=True) + '\n', newline='\n')
print('Composed', len(cases) + len(EDITOR_CASES), 'sheets')
