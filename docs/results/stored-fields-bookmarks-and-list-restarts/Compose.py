"""Compose labelled screenshot sheets and evidence.json for the redline-v66 cases (Docxodus #1941, #1949, #1951, #1952,
#1953, #1956) from focused runs.

Usage: Compose.py AUTHORED BEFORE FIXED
Each is a `bench redline run --case ...` output over the sixteen cases: the authored calibration, Docxodus `main` before
the fixes, and the head of the stack of fixes. Sheets show each package as LibreOffice exports it to PDF: the redline as
opened, and the documents LibreOffice's own Reject All and Accept All saved during the run (`bench/lo_revisions.py`);
the stored-form checks these cases add are not visible on a page, so each row also prints the failed checks and what the
case's own assertion found. Nothing is retouched.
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
runs = dict(zip(('Authored calibration', 'Before', 'Fixed'), (Path(a).resolve() for a in sys.argv[1:4])))
ISSUES = {f'JSv4/Docxodus#{n}' for n in (1941, 1949, 1951, 1952, 1953, 1956)}
SHOWN = {'assertion-field-nesting': 'findings', 'assertion-bookmark-names': 'findings', 'assertion-list-starts': 'observed',
         'assertion-revision-count': 'observed'}
font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 14)
mono = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf', 13)
bold = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 17)
INK, MUTED, GOOD, BAD = '#16283b', '#33475b', '#21623c', '#8b4a15'


def read(path):
    return json.loads(Path(path).read_text())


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
reports = {label: read(folder / 'result.json') for label, folder in runs.items()}
libreoffice = {r['contract']['environment']['libreoffice']['version'] for r in reports.values()}
assert len(libreoffice) == 1
libreoffice = libreoffice.pop()
for report in reports.values():
    assert report['contract']['suiteDigest'] == identity(manifest)
    assert all(next(c for c in report['cases'] if c['id'] == case['id'])['status'] == 'measured' for case in cases)
evidence = {'schema': 1, 'scope': 'Focused runs of the sixteen new cases only; not a suite score. No reference application capture.',
            'composeSha256': digest(Path(__file__)), 'suite': manifest['suite']['id'], 'libreoffice': libreoffice,
            'builds': {label: report['candidate'] for label, report in reports.items()},
            'metric': reports['Fixed']['contract']['metric']['version'], 'cases': {}}
with tempfile.TemporaryDirectory(prefix='sheet-render-') as scratch:
    scratch = Path(scratch)
    for case in cases:
        cid, rows, record = case['id'], [], {'kind': case['kind'], 'issue': case['issue'], 'renderers': {}}
        for label, folder in runs.items():
            result = next(c for c in reports[label]['cases'] if c['id'] == cid)
            redline = folder / cid / 'candidate-redline.docx'
            assert digest(redline) == result['adapter']['outputSha256']
            item = {'score': result['score'], 'failedChecks': [c['name'] for c in result['checks'] if c.get('passed') is False],
                    'outputSha256': digest(redline), 'commit': reports[label]['candidate'], 'observed': {}}
            for check in result['checks']:
                if check['name'] in SHOWN:
                    item['observed'].setdefault(check['name'] + ':' + check['declaration']['scope'], check.get(SHOWN[check['name']]))
                if check.get('passed') is False and 'diff' in check:
                    item.setdefault('diffs', {})[check['name']] = check['diff']
            panels = []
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
        sheet = Image.new('RGB', (max(24 + 3 * (cell_w + 16), 1200), 130 + len(rows) * (cell_h + 118)), '#e9eef3')
        draw = ImageDraw.Draw(sheet)
        draw.text((12, 10), f'{cid}  ({case["kind"]}, {case["issue"]})', font=bold, fill=INK)
        draw.text((12, 36), case['description'][:190], font=font, fill=MUTED)
        draw.text((12, 58), 'Redline track. Columns: the redline as opened, after LibreOffice Reject All, after LibreOffice Accept All.',
                  font=font, fill=MUTED)
        draw.text((12, 78), f'{libreoffice} PDF exports, page 1 at 96 DPI, cropped alike. No Word parity claim.', font=font, fill=MUTED)
        for index, (label, commit, score, item, panels) in enumerate(rows):
            y = 116 + index * (cell_h + 118)
            name = label if label.startswith('Authored') else f'Docxodus {commit[:8]} ' + {
                'Before': '(main before the fixes)', 'Fixed': '(head of the #1941-#1953 fix stack)'}[label]
            draw.text((12, y), f'{name}: case score {score:g}/100', font=bold, fill=GOOD if score == 100 else BAD)
            draw.text((12, y + 26), ('failed: ' + ', '.join(item['failedChecks'])) if item['failedChecks'] else 'every applicable check passes',
                      font=mono, fill=BAD if item['failedChecks'] else GOOD)
            found = '; '.join(f'{k.split(":")[0].removeprefix("assertion-")}: {json.dumps(v)}' for k, v in item['observed'].items()
                              if v and k.split(':')[0] in item['failedChecks'])
            draw.text((12, y + 48), found[:200], font=mono, fill=BAD)
            for column, (view, image) in enumerate(panels):
                x = 12 + column * (cell_w + 16)
                top = y + 76
                draw.text((x, top - 2), view, font=font, fill=MUTED)
                if image is None:
                    draw.text((x, top + 20), 'not produced', font=font, fill=MUTED)
                else:
                    sheet.paste(image.crop(box), (x, top + 18))
        target = out / (cid + '.png')
        sheet.save(target, optimize=True)
        record['screenshot'], record['screenshotSha256'] = target.name, digest(target)
        evidence['cases'][cid] = record
(out / 'evidence.json').write_text(json.dumps(evidence, indent=2, sort_keys=True) + '\n', newline='\n')
print('Composed', len(cases), 'sheets')
