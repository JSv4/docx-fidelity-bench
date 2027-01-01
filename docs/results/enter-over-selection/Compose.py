"""Compose labelled screenshot sheets and evidence.json for the editor-ui-v7 pair (Docxodus #2004).

Usage: Compose.py EDITOR_BEFORE EDITOR_FIXED
Both are `bench.editor` outputs: Docxodus `main` before the fix, and the head of the fix's branch. Each sheet places the
shipped ribbon's own end-of-action screenshots side by side with the checked facts. Nothing is retouched.
"""
import json
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root))
from bench.common import digest

out = Path(__file__).resolve().parent
editor_runs = dict(zip(('Before', 'Fixed'), (Path(a).resolve() for a in sys.argv[1:3])))
WHEN = {'Before': '(main before the fix)', 'Fixed': '(with the fix)'}
fonts = '/usr/share/fonts/truetype/dejavu/DejaVuSans'
font, mono, bold = (ImageFont.truetype(fonts + name, size) for name, size in (('.ttf', 14), ('Mono.ttf', 13), ('-Bold.ttf', 17)))
INK, MUTED, GOOD, BAD = '#16283b', '#33475b', '#21623c', '#8b4a15'


def read(path):
    return json.loads(Path(path).read_text())


def failed(checks):
    return [c['name'] for c in checks if c.get('passed') is False]


def save(sheet, cid, record):
    sheet.save(out / (cid + '.png'), optimize=True)
    record['screenshot'], record['screenshotSha256'] = cid + '.png', digest(out / (cid + '.png'))
    return record


def editor_evidence():
    registry = read(root / 'fixtures/editor/manifest.json')
    cases = [c for c in registry['cases'] if c.get('issue') == 'JSv4/Docxodus#2004']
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
            saved = next(c['actual'] for c in outcome['checks'] if c['name'] == 'marked')
            record['renderers'][label] = {'commit': commit, 'passed': outcome['passed'], 'failedChecks': failed(outcome['checks']),
                                          'saved': saved, 'pngSha256': observed['pngSha256'], 'outputSha256': observed['outputSha256']}
            colour = GOOD if outcome['passed'] else BAD
            draw.text((x, 114), f'Docxodus {commit[:8]} {WHEN[label]}: {"PASS" if outcome["passed"] else "FAIL"}', font=bold, fill=colour)
            draw.text((x, 140), f'saved paragraphs: {json.dumps(saved)}', font=mono, fill=colour)
            sheet.paste(Image.open(png).convert('RGB').crop((20, 80, 20 + width, 480)), (x, 168))
        sheets[cid] = save(sheet, cid, record)
    earlier = {c['id'] for c in registry['cases']} - set(sheets)
    return {'suite': registry['suite'], 'browser': observations['Fixed']['browser'], 'cases': sheets,
            'builds': {label: r['commit'] for label, r in results.items()}, 'summaries': {label: r['summary'] for label, r in results.items()},
            'earlierCases': {c: {label: next(k['passed'] for k in r['cases'] if k['id'] == c) for label, r in results.items()} for c in sorted(earlier)}}


evidence = {'schema': 1, 'scope': 'Runs of the whole editor diagnostic; not a suite score. No reference application capture.',
            'composeSha256': digest(Path(__file__)), 'editor': editor_evidence()}
(out / 'evidence.json').write_text(json.dumps(evidence, indent=2, sort_keys=True) + '\n', newline='\n')
print('Composed', len(evidence['editor']['cases']), 'sheets')
