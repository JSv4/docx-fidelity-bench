"""Compose labelled screenshot sheets and evidence.json for the redline-v71 cases (Docxodus #2033) from focused runs.

Usage: Compose.py AUTHORED BEFORE FIXED
Each is a `bench redline run --case ...` output over the three cases: the authored calibration, Docxodus `main` before the
fix, and a build with the fix. A sheet shows the original and, for each run, the redline it saved, as LibreOffice
exports them to PDF, with the number of tracked characters in it and the checks that failed. Nothing is retouched.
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
from bench.revisions import Package, w

out = Path(__file__).resolve().parent
runs = dict(zip(('Authored calibration', 'Before', 'Fixed'), (Path(a).resolve() for a in sys.argv[1:4])))
WHEN = {'Before': '(main before the fix)', 'Fixed': '(with the fix)'}
fonts = '/usr/share/fonts/truetype/dejavu/DejaVuSans'
font, mono, bold = (ImageFont.truetype(fonts + name, size) for name, size in (('.ttf', 14), ('Mono.ttf', 13), ('-Bold.ttf', 17)))
INK, MUTED, GOOD, BAD = '#16283b', '#33475b', '#21623c', '#8b4a15'


def read(path):
    return json.loads(Path(path).read_text())


def page(docx):
    """Page 1 of LibreOffice's PDF export at 96 DPI."""
    with tempfile.TemporaryDirectory(prefix='sheet-') as scratch:
        folder = Path(scratch)
        (folder / 'page.docx').write_bytes(docx.read_bytes())
        subprocess.run(['soffice', '-env:UserInstallation=' + (folder / 'profile').as_uri(), '--headless', '--convert-to', 'pdf',
                        '--outdir', scratch, str(folder / 'page.docx')], capture_output=True, text=True, check=True)
        subprocess.run(['pdftoppm', '-r', '96', '-png', '-f', '1', '-l', '1', '-singlefile', str(folder / 'page.pdf'), str(folder / 'page')],
                       check=True, capture_output=True)
        return Image.open(folder / 'page.png').convert('RGB')


def tracked(docx):
    """How many characters the redline marks as deleted or inserted."""
    body = Package(docx).story_parts()['word/document.xml']
    return sum(len(text.text or '') for kind in ('ins', 'del') for change in body.iter(w(kind)) for text in change.iter()
               if text.tag in (w('t'), w('delText')))


def ink(images):
    """The box that holds everything drawn on any of the pages, with a margin."""
    edges = [ImageChops.difference(i, Image.new('RGB', i.size, 'white')).getbbox() for i in images]
    return (max(min(e[0] for e in edges) - 12, 0), max(min(e[1] for e in edges) - 12, 0),
            max(e[2] for e in edges) + 12, max(e[3] for e in edges) + 12)


manifest = read(root / 'fixtures/redline/manifest.json')
cases = [c for c in manifest['cases'] if c['issue'] == 'JSv4/Docxodus#2033']
reports = {label: read(folder / 'result.json') for label, folder in runs.items()}
libreoffice, = {r['contract']['environment']['libreoffice']['version'] for r in reports.values()}
assert all(r['contract']['suiteDigest'] == identity(manifest) for r in reports.values())
sheets = {}
for case in cases:
    cid, rows = case['id'], []
    required = tracked(root / case['authored']['path'])
    record = {'kind': case['kind'], 'issue': case['issue'], 'inputSha256': case['inputs'][0]['sha256'], 'renderers': {}}
    for label, folder in runs.items():
        result = next(c for c in reports[label]['cases'] if c['id'] == cid)
        output = folder / cid / 'candidate-redline.docx'
        assert result['status'] == 'measured' and digest(output) == result['adapter']['outputSha256']
        bad = [c for c in result['checks'] if c.get('passed') is False]
        record['renderers'][label] = item = {
            'score': result['score'], 'trackedCharacters': tracked(output), 'failedChecks': [c['name'] for c in bad],
            'commit': reports[label]['candidate'], 'outputSha256': digest(output), 'diffs': {c['name']: c['diff'] for c in bad if 'diff' in c}}
        rows.append((label, item, page(output)))
    source = page(root / case['inputs'][0]['path'])
    box = ink([source, *(image for *_, image in rows)])
    width, height = box[2] - box[0], box[3] - box[1]
    sheet = Image.new('RGB', (max(24 + width, 1300), 120 + height + len(rows) * (height + 72)), '#e9eef3')
    draw = ImageDraw.Draw(sheet)
    draw.text((12, 10), f'{cid}  ({case["kind"]}, {case["issue"]})', font=bold, fill=INK)
    draw.text((12, 36), case['description'], font=font, fill=MUTED)
    draw.text((12, 58), f'Redline track. {libreoffice} PDF exports, page 1 at 96 DPI, cropped alike. No Word parity claim.', font=font, fill=MUTED)
    draw.text((12, 84), 'Original', font=font, fill=MUTED)
    sheet.paste(source.crop(box), (12, 104))
    for index, (label, item, image) in enumerate(rows):
        y, colour = 120 + height + index * (height + 72), GOOD if item['score'] == 100 else BAD
        name = f'Docxodus {item["commit"][:8]} {WHEN[label]}' if label in WHEN else label
        draw.text((12, y), f'{name}: case score {item["score"]:g}/100', font=bold, fill=colour)
        draw.text((12, y + 24), f'tracked characters: {item["trackedCharacters"]} (authored {required}); '
                  + ('every applicable check passes' if not item['failedChecks'] else 'failed: ' + ', '.join(item['failedChecks'])), font=mono, fill=colour)
        sheet.paste(image.crop(box), (12, y + 46))
    sheet.save(out / (cid + '.png'), optimize=True)
    record['screenshot'], record['screenshotSha256'] = cid + '.png', digest(out / (cid + '.png'))
    sheets[cid] = record

evidence = {'schema': 1, 'scope': 'Focused runs of the three new comparison-track cases; not a suite score. No reference application capture.',
            'composeSha256': digest(Path(__file__)), 'suite': manifest['suite']['id'],
            'metric': reports['Fixed']['contract']['metric']['version'], 'libreoffice': libreoffice,
            'builds': {label: r['candidate'] for label, r in reports.items()}, 'cases': sheets}
(out / 'evidence.json').write_text(json.dumps(evidence, indent=2, sort_keys=True) + '\n', newline='\n')
print('Composed', len(sheets), 'sheets')
