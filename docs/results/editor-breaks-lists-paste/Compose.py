"""Compose labelled screenshot sheets and evidence.json for the editor-ui-v3 cases (Docxodus #1911, #1912, #1914, #1916).

Usage: Compose.py EDITOR_BASELINE EDITOR_FIXED
Both are `bench.editor` outputs. Each sheet places the shipped ribbon's own end-of-action screenshots from the two builds
side by side, with the checked facts under each. Nothing is retouched. evidence.json also records every earlier case's
outcome on both builds.
"""
import json
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root))
from bench.common import digest

out = Path(__file__).resolve().parent
runs = {'Baseline': Path(sys.argv[1]).resolve(), 'Fixed': Path(sys.argv[2]).resolve()}
ACTIONS = ('break-before-deletion', 'break-before-atom', 'list-deletion-shown', 'paste-formatting')
CASES = [action + suffix for action in ACTIONS for suffix in ('', '-control')]
SHOWN = ('text', 'shown', 'marked', 'fields', 'code', 'bold', 'links', 'page-number-before', 'page-number-after',
         'page-deletion', 'focus-moved')
font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 14)
mono = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf', 13)
bold = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 17)
INK, MUTED, GOOD, BAD = '#16283b', '#33475b', '#21623c', '#8b4a15'


def read(path):
    return json.loads(Path(path).read_text())


registry = read(root / 'fixtures/editor/manifest.json')
reports = {label: (read(folder / 'result.json'), read(folder / 'observations.json'), read(folder / 'build.json'))
           for label, folder in runs.items()}
for label, (result, observations, build) in reports.items():
    assert result['suite'] == registry['suite'] and result['summary']['complete']
    assert build['manifestSha256'] == digest(root / 'fixtures/editor/manifest.json')
    assert result['buildSha256'] == digest(runs[label] / 'build.json')
    assert result['observationsSha256'] == digest(runs[label] / 'observations.json')
evidence = {'schema': 1, 'scope': 'Focused editor-ui-v3 runs; unweighted, no reference application capture.',
            'composeSha256': digest(Path(__file__)), 'suite': registry['suite'],
            'builds': {label: r[0]['commit'] for label, r in reports.items()},
            'browser': {label: r[1]['browser'] for label, r in reports.items()},
            'summaries': {label: r[0]['summary'] for label, r in reports.items()}, 'cases': {}}
evidence['earlierCases'] = {case['id']: {label: {'passed': next(c['passed'] for c in r[0]['cases'] if c['id'] == case['id']),
                                                 'failedChecks': [ch['name'] for ch in next(c for c in r[0]['cases'] if c['id'] == case['id'])['checks']
                                                                  if not ch['passed']]}
                                         for label, r in reports.items()}
                            for case in registry['cases'] if case['id'] not in CASES}
for cid in CASES:
    case = next(c for c in registry['cases'] if c['id'] == cid)
    columns, record = [], {'control': case['control'], 'issue': case['issue'], 'renderers': {}}
    for label, folder in runs.items():
        result, observations, _ = reports[label]
        outcome = next(c for c in result['cases'] if c['id'] == cid)
        observed = next(c for c in observations['cases'] if c['id'] == cid)
        png = folder / (cid + '.png')
        assert digest(png) == observed['pngSha256'] and digest(folder / (cid + '.docx')) == observed['outputSha256']
        lines = [f"{'PASS' if check['passed'] else 'FAIL'} {check['name']}: {json.dumps(check.get('actual'))}"
                 for check in outcome['checks'] if check['name'] in SHOWN]
        lines += [f"FAIL {check['name']}" for check in outcome['checks'] if check['name'] not in SHOWN and not check['passed']]
        record['renderers'][label] = {'commit': result['commit'], 'passed': outcome['passed'],
                                      'failedChecks': [c['name'] for c in outcome['checks'] if not c['passed']],
                                      'facts': {c['name']: c.get('actual') for c in outcome['checks'] if c['name'] in SHOWN},
                                      'pngSha256': observed['pngSha256'], 'outputSha256': observed['outputSha256']}
        columns.append((label, result['commit'], outcome['passed'], lines, Image.open(png).convert('RGB').crop((20, 80, 1230, 620))))
    width = 1210
    sheet = Image.new('RGB', (24 + 2 * (width + 16), 700 + 22 * max(len(c[3]) for c in columns)), '#e9eef3')
    draw = ImageDraw.Draw(sheet)
    draw.text((12, 10), f'{cid}  ({"control" if case["control"] else "reproducer"}, {case["issue"]})', font=bold, fill=INK)
    gesture = {k: case[k] for k in ('track', 'caret', 'typed', 'backspaces', 'click', 'clipboard') if k in case}
    draw.text((12, 36), f'Editor diagnostic {registry["suite"]}: shipped ribbon in Chromium {reports["Fixed"][1]["browser"]}, '
              f'end-of-action screenshot. Action {case["action"]} {json.dumps(gesture)}'[:250], font=font, fill=MUTED)
    draw.text((12, 58), ('Expected: ' + json.dumps({k: v for k, v in case['expected'].items()
                                                    if k in ('text', 'shown', 'marked', 'fields', 'bold', 'links', 'marker', 'pageDeleted')}))[:190],
              font=mono, fill=MUTED)
    for index, (label, commit, passed, lines, image) in enumerate(columns):
        x = 12 + index * (width + 16)
        draw.text((x, 92), f'{label} Docxodus {commit[:8]}: {"PASS" if passed else "FAIL"}', font=bold, fill=GOOD if passed else BAD)
        sheet.paste(image, (x, 120))
        for line, text in enumerate(lines):
            draw.text((x, 672 + 22 * line), text[:150], font=mono, fill=GOOD if text.startswith('PASS') else BAD)
    target = out / (cid + '.png')
    sheet.save(target, optimize=True)
    record['screenshot'], record['screenshotSha256'] = target.name, digest(target)
    evidence['cases'][cid] = record
(out / 'evidence.json').write_text(json.dumps(evidence, indent=2, sort_keys=True) + '\n', newline='\n')
print('Composed', len(CASES), 'sheets')
