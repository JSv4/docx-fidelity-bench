"""Read declared delivered HTML features independently of renderer diagnostics.

These feature checks accompany PDF evidence; they do not change the PDF raster score.
"""
from html.parser import HTMLParser
from collections import Counter
from itertools import combinations
import re
import json
import math
import base64
import hashlib
from pathlib import Path
from .common import digest

VERSION = 1

BROWSER_VERSION = 1
BROWSER_SOURCE = Path(__file__).with_name('html_browser.mjs')
BROWSER_POLICY = {'viewport': {'width': 1280, 'height': 1024}, 'javaScriptEnabled': False,
                  'offline': True, 'media': 'screen'}
REVIEW_COUNTS = {'formatBalloons', 'commentBalloons', 'insertions', 'deletions', 'areas', 'layers'}
# Each declarable computed style and the exact serialization a browser reports for it: a pixel size, an
# opaque sRGB colour, or the decoration lines painted on the text (see html_browser.mjs), in this order.
COMPUTED_STYLE_VALUES = {
    'font-size': r'(?:0|[1-9][0-9]*)(?:\.[0-9]+)?px',
    'color': r'rgb\((?:0|[1-9][0-9]{0,2}), (?:0|[1-9][0-9]{0,2}), (?:0|[1-9][0-9]{0,2})\)',
    'text-decoration-line': '|'.join(['none'] + [' '.join(lines) for n in (1, 2, 3)
                                                 for lines in combinations(['underline', 'overline', 'line-through'], n)]),
}


def needs_browser(declarations):
    return any(d['type'] != 'marker-attribute' for d in declarations)


def validate_declaration(declaration):
    if (not isinstance(declaration, dict) or type(declaration.get('version')) is not int or
            declaration['version'] != 1 or not isinstance(declaration.get('marker'), str) or not declaration['marker']):
        raise ValueError('Unknown or invalid delivered HTML assertion')
    if declaration.get('type') == 'marker-attribute':
        if set(declaration) != {'type', 'version', 'marker', 'attribute', 'equals'} or any(
                not isinstance(declaration[k], str) or not declaration[k] for k in ('attribute', 'equals')):
            raise ValueError('Unknown or invalid delivered HTML assertion')
    elif declaration.get('type') == 'marker-dom-attribute':
        equals = declaration.get('equals', '')
        if (set(declaration) != {'type', 'version', 'marker', 'attribute', 'equals'} or
                not isinstance(declaration.get('attribute'), str) or
                re.fullmatch(r'[a-z][a-z0-9-]*', declaration['attribute']) is None or
                equals is not None and (not isinstance(equals, str) or not equals)):
            raise ValueError('Unknown or invalid DOM attribute assertion')
    elif declaration.get('type') == 'math-expression':
        if (set(declaration) != {'type', 'version', 'marker', 'display', 'tree'} or
                declaration.get('display') not in {'inline', 'block'} or not valid_math_tree(declaration.get('tree'))):
            raise ValueError('Unknown or invalid MathML assertion')
    elif declaration.get('type') == 'marker-readable':
        tokens = declaration.get('tokens')
        if (set(declaration) != {'type', 'version', 'marker', 'tokens'} or not isinstance(tokens, list) or not tokens or
                any(not isinstance(t, str) or not t or re.search(r'\s', t) for t in tokens) or tokens[-1] != declaration['marker']):
            raise ValueError('Unknown or invalid readable HTML assertion')
    elif declaration.get('type') == 'marker-computed-style':
        grammar = COMPUTED_STYLE_VALUES.get(declaration.get('property'))
        if (set(declaration) != {'type', 'version', 'marker', 'property', 'equals'} or grammar is None or
                not isinstance(declaration.get('equals'), str) or re.fullmatch(grammar, declaration['equals']) is None or
                declaration['property'] == 'color' and any(int(channel) > 255 for channel in
                                                           re.findall('[0-9]+', declaration['equals']))):
            raise ValueError('Unknown or invalid computed HTML style assertion')
    elif declaration.get('type') == 'marker-block-width':
        tolerance = declaration.get('tolerancePx')
        if (set(declaration) != {'type', 'version', 'marker', 'reference', 'tolerancePx'} or
                not isinstance(declaration.get('reference'), str) or not declaration['reference'] or
                declaration['reference'] == declaration['marker'] or type(tolerance) not in (int, float) or
                not math.isfinite(tolerance) or not 0 < tolerance <= 2):
            raise ValueError('Unknown or invalid HTML block width assertion')
    elif declaration.get('type') == 'review-display':
        expected = declaration.get('expected')
        required, forbidden = declaration.get('requiredTokens'), declaration.get('forbiddenTokens')
        if (set(declaration) != {'type', 'version', 'marker', 'expected', 'requiredTokens', 'forbiddenTokens'} or not isinstance(expected, dict) or
                set(expected) != REVIEW_COUNTS or any(type(value) is not int or value < 0 for value in expected.values()) or
                not isinstance(required, dict) or not required or
                any(not isinstance(word, str) or len(word.split()) != 1 or word.strip() != word or
                    type(count) is not int or count < 1 for word, count in required.items()) or
                not isinstance(forbidden, list) or any(not isinstance(word, str) or len(word.split()) != 1 or word.strip() != word for word in forbidden) or
                len(set(forbidden)) != len(forbidden) or set(forbidden) & set(required)):
            raise ValueError('Unknown or invalid review display assertion')
    elif declaration.get('type') == 'named-checkbox':
        if (set(declaration) != {'type', 'version', 'marker', 'checked', 'sizePt', 'caption'} or
                type(declaration.get('checked')) is not bool or
                type(declaration.get('sizePt')) not in (int, float) or not 4 <= declaration['sizePt'] <= 72 or
                not isinstance(declaration.get('caption'), str) or not declaration['caption']):
            raise ValueError('Unknown or invalid checkbox HTML assertion')
    else:
        raise ValueError('Unknown or invalid delivered HTML assertion')


def valid_rectangle(value):
    return isinstance(value, list) and len(value) == 4 and all(
        type(n) in (int, float) and math.isfinite(n) for n in value) and value[2] >= value[0] and value[3] >= value[1]


def valid_math_tree(tree, depth=0):
    if not isinstance(tree, list) or len(tree) < 2 or not isinstance(tree[0], str) or depth > 8:
        return False
    if tree[0] in {'mi', 'mn', 'mo'}:
        return len(tree) == 2 and isinstance(tree[1], str) and bool(tree[1]) and not re.search(r'\s', tree[1])
    arity = {'mfrac': 2, 'msqrt': 1, 'mroot': 2}.get(tree[0])
    return ((arity == len(tree) - 1 or tree[0] == 'mrow' and 2 <= len(tree) - 1 <= 16) and
            all(valid_math_tree(child, depth + 1) for child in tree[1:]))


def math_expression_pass(declaration, observation, index):
    if (not isinstance(observation, dict) or type(observation.get('index')) is not int or observation['index'] != index or
            observation.get('marker') != declaration['marker'] or type(observation.get('matches')) is not int):
        raise ValueError('Malformed MathML observation')
    if observation['matches'] != 1: return False
    rectangle = observation.get('rectangle')
    if (not valid_rectangle(rectangle) or type(observation.get('visible')) is not bool or
            not isinstance(observation.get('computedDisplay'), str) or not isinstance(observation.get('fractionBars'), list)):
        raise ValueError('Malformed MathML geometry')
    def fractions(tree):
        return int(tree[0] == 'mfrac') + sum(fractions(child) for child in tree[1:] if isinstance(child, list))
    return (observation['visible'] and rectangle[2] > rectangle[0] and rectangle[3] > rectangle[1] and
            observation.get('namespace') == 'http://www.w3.org/1998/Math/MathML' and
            observation['computedDisplay'] == ('math' if declaration['display'] == 'inline' else 'block math') and
            observation['fractionBars'] == [None] * fractions(declaration['tree']) and
            observation.get('display') == declaration['display'] and observation.get('tree') == declaration['tree'])


def within(rectangle, clip, axis):
    return rectangle[axis] >= clip[axis] - 1 and rectangle[axis + 2] <= clip[axis + 2] + 1


def marker_geometry_pass(declaration, observation, index):
    if (not isinstance(observation, dict) or type(observation.get('index')) is not int or observation.get('index') != index or
            observation.get('marker') != declaration['marker'] or type(observation.get('matches')) is not int or
            observation['matches'] < 0 or not isinstance(observation.get('text'), str) or not isinstance(observation.get('ports'), list)):
        raise ValueError('Malformed browser HTML observation')
    actual_matches = len(list(re.finditer(r'(?<!\w)' + re.escape(declaration['marker']) + r'(?!\w)', observation['text'])))
    if actual_matches != observation['matches']:
        raise ValueError('Inconsistent HTML marker inventory')
    if observation['matches'] != 1:
        return False
    if not all(valid_rectangle(observation.get(k)) for k in ('before', 'after', 'viewport')):
        raise ValueError('Malformed readable marker geometry')
    after = observation['after']
    passed = (after[2] > after[0] and after[3] > after[1] and
              observation['viewport'][2] > observation['viewport'][0] and observation['viewport'][3] > observation['viewport'][1] and
              all(within(after, observation['viewport'], axis) for axis in (0, 1)))
    for port in observation['ports']:
        if (not isinstance(port, dict) or not all(valid_rectangle(port.get(k)) for k in ('before', 'clipBefore', 'clipAfter')) or
                any(port.get(k) not in {'auto', 'scroll', 'hidden', 'clip', 'visible'} for k in ('overflowX', 'overflowY')) or
                any(type(port.get(k)) not in (int, float) or not math.isfinite(port[k]) or port[k] < 0 for k in ('scrollHeight', 'clientHeight'))):
            raise ValueError('Malformed readable scrollport geometry')
        for axis, name in [(0, 'overflowX'), (1, 'overflowY')]:
            if port[name] in {'hidden', 'clip'} and not within(port['before'], port['clipBefore'], axis):
                passed = False
            if port[name] != 'visible' and (port['clipAfter'][axis + 2] <= port['clipAfter'][axis] or not within(after, port['clipAfter'], axis)):
                passed = False
    return passed


def readable_pass(declaration, observation, index):
    passed = marker_geometry_pass(declaration, observation, index)
    if observation['matches'] != 1: return False
    if not isinstance(observation.get('blockText'), str):
        raise ValueError('Missing readable paragraph text')
    return passed and observation['blockText'] == ' '.join(declaration['tokens'])


def checkbox_pass(declaration, observation, index):
    passed = marker_geometry_pass(declaration, observation, index)
    if observation['matches'] != 1: return False
    if (type(observation.get('visible')) is not bool or 'checked' not in observation or
            observation['checked'] is not None and type(observation['checked']) is not bool):
        raise ValueError('Malformed checkbox HTML observation')
    return (passed and observation['visible'] and observation['checked'] is declaration['checked'] and
            checkbox_ink_pass(declaration, observation))


def checkbox_ink_pass(declaration, observation):
    """Replay a black-on-light checkbox's pixels, without depending on its DOM drawing method.

    The authored controls have square borders and an X for checked. Require all four sides,
    both diagonals for checked, an empty center for unchecked, declared size, and caption
    alignment. The one-pixel bands tolerate antialiasing, not missing paint or opposite state.
    """
    raster = observation.get('raster')
    if raster is None: return False
    if (not isinstance(raster, dict) or any(type(raster.get(k)) is not int for k in ('x', 'y', 'width', 'height')) or
            not all(0 < raster[k] <= 256 for k in ('width', 'height')) or
            not isinstance(raster.get('rgba'), str)):
        raise ValueError('Malformed checkbox raster')
    try: pixels = base64.b64decode(raster['rgba'], validate=True)
    except ValueError as error: raise ValueError('Malformed checkbox pixels') from error
    width, height = raster['width'], raster['height']
    if len(pixels) != width * height * 4 or hashlib.sha256(pixels).hexdigest() != raster.get('sha256'):
        raise ValueError('Checkbox raster digest or size differs')
    bounds = observation['after']
    expected = [math.floor(bounds[0]) - 2, math.floor(bounds[1]) - 2, math.ceil(bounds[2]) + 2, math.ceil(bounds[3]) + 2]
    if [raster['x'], raster['y'], raster['x'] + width, raster['y'] + height] != expected:
        raise ValueError('Checkbox raster is not the observed control crop')
    # The source contract is black ink on a light background, including a clear 2px crop border.
    corners = [(0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)]
    if any(min(pixels[(y * width + x) * 4:(y * width + x) * 4 + 3]) < 230 for x, y in corners): return False
    ink = {(x, y) for y in range(height) for x in range(width)
           if max(pixels[(y * width + x) * 4:(y * width + x) * 4 + 3]) < 180}
    if not ink: return False
    left, right = min(x for x, _ in ink), max(x for x, _ in ink)
    top, bottom = min(y for _, y in ink), max(y for _, y in ink)
    size = declaration['sizePt'] / 0.75
    if any(abs(measured - size) > 1.5 for measured in (right - left + 1, bottom - top + 1)): return False
    if not valid_rectangle(observation.get('caption')): return False
    caption = observation['caption']
    if abs(raster['y'] + (top + bottom + 1) / 2 - (caption[1] + caption[3]) / 2) > 4: return False
    if not 0 <= raster['x'] + left - caption[2] <= 8: return False
    # A dark fill cannot impersonate a square outline; inspect its interior separately.
    sides = [[any((x, y) in ink for y in (top, top + 1)) for x in range(left, right + 1)],
             [any((x, y) in ink for y in (bottom - 1, bottom)) for x in range(left, right + 1)],
             [any((x, y) in ink for x in (left, left + 1)) for y in range(top, bottom + 1)],
             [any((x, y) in ink for x in (right - 1, right)) for y in range(top, bottom + 1)]]
    if any(sum(side) / len(side) < 0.75 for side in sides): return False
    inset = max(2, round(size * 0.2))
    interior = {(x, y) for y in range(top + inset, bottom - inset + 1)
                for x in range(left + inset, right - inset + 1)}
    painted = ink & interior
    if not declaration['checked']: return not painted
    if not interior or not 0.1 <= len(painted) / len(interior) <= 0.7: return False
    for reverse in (False, True):
        samples = []
        for x in range(left + inset, right - inset + 1):
            t = (x - left) / (right - left)
            y = round(bottom - t * (bottom - top) if reverse else top + t * (bottom - top))
            samples.append(any((x, y + offset) in ink for offset in (-1, 0, 1)))
        if not samples or sum(samples) / len(samples) < 0.7: return False
    return True


def computed_style_pass(declaration, observation, index):
    passed = marker_geometry_pass(declaration, observation, index)
    if observation['matches'] != 1: return False
    style = observation.get('computedStyle')
    values = style.get(declaration['property']) if isinstance(style, dict) else None
    if not isinstance(values, list) or not values or any(not isinstance(v, str) for v in values):
        raise ValueError('Missing computed HTML style observation')
    return passed and all(v == declaration['equals'] for v in values)


def dom_attribute_pass(declaration, observation, index):
    """Every visible fragment of the marker sits inside an element with the declared attribute value, read
    from the browser's document after it parsed the HTML; `equals: null` requires no such element at all."""
    passed = marker_geometry_pass(declaration, observation, index)
    if observation['matches'] != 1: return False
    values = observation.get('attribute')
    if (not isinstance(values, list) or not values or
            any(value is not None and not isinstance(value, str) for value in values)):
        raise ValueError('Missing DOM attribute observation')
    return passed and all(value == declaration['equals'] for value in values)


def block_width_pass(declaration, observation, index):
    passed = marker_geometry_pass(declaration, observation, index)
    if observation['matches'] != 1: return False
    reference = observation.get('reference')
    if (not isinstance(reference, dict) or reference.get('marker') != declaration['reference'] or
            type(reference.get('matches')) is not int or reference['matches'] !=
            len(list(re.finditer(r'(?<!\w)' + re.escape(declaration['reference']) + r'(?!\w)', observation['text'])))):
        raise ValueError('Missing or inconsistent HTML block width reference')
    if reference['matches'] != 1: return False
    widths = [observation.get('blockWidth'), reference.get('blockWidth')]
    if any(type(w) not in (int, float) or not math.isfinite(w) or w < 0 for w in widths):
        raise ValueError('Missing HTML block width observation')
    return passed and widths[0] > 0 and abs(widths[0] - widths[1]) <= declaration['tolerancePx']


def review_display_pass(declaration, observation, index):
    passed = marker_geometry_pass(declaration, observation, index)
    if observation['matches'] != 1: return False
    counts = observation.get('reviewCounts')
    if (not isinstance(counts, dict) or set(counts) != REVIEW_COUNTS or
            any(type(value) is not int or value < 0 for value in counts.values())):
        raise ValueError('Malformed review display observation')
    tokens = Counter(observation['text'].split())
    return (passed and counts == declaration['expected'] and
            all(tokens[word] == count for word, count in declaration['requiredTokens'].items()) and
            not any(tokens[word] for word in declaration['forbiddenTokens']))


def browser_metadata_valid(value, html_sha, inspector_sha, runtime):
    return (isinstance(value, dict) and isinstance(runtime, dict) and
            isinstance(html_sha, str) and re.fullmatch('[a-f0-9]{64}', html_sha) is not None and
            isinstance(inspector_sha, str) and re.fullmatch('[a-f0-9]{64}', inspector_sha) is not None and type(value.get('schema')) is int and value['schema'] == BROWSER_VERSION and
            value.get('htmlSha256') == html_sha and value.get('inspectorSha256') == inspector_sha and
            value.get('policy') == BROWSER_POLICY and isinstance(value.get('executableSha256'), str) and
            re.fullmatch('[a-f0-9]{64}', value['executableSha256']) is not None and
            value['executableSha256'] == runtime.get('executableSha256'))


class Document(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.chunks = []
        self.feed(source)
        self.close()

    def handle_starttag(self, tag, attrs):
        attributes = {}
        for name, value in attrs:
            attributes.setdefault(name, value)
        node = {'tag': tag, 'attrs': attributes}
        if tag == 'br':
            self.handle_data('\n')
        if tag not in {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if self.stack and self.stack[-1]['tag'] == tag:
            self.stack.pop()

    def handle_endtag(self, tag):
        if tag in {'p', 'div', 'section', 'li', 'tr', 'td', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6'}:
            self.handle_data('\n')
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i]['tag'] == tag:
                del self.stack[i:]
                break

    def handle_data(self, value):
        if not any(n['tag'] in {'head', 'script', 'style', 'template'} or 'hidden' in n['attrs'] for n in self.stack):
            self.chunks.append((value, tuple(self.stack)))


def check(source, declarations):
    document = Document(source)
    text = ''.join(value for value, _ in document.chunks)
    results = []
    for index, declaration in enumerate(declarations):
        if declaration['type'] != 'marker-attribute': continue
        marker = declaration['marker']
        matches = list(re.finditer(r'(?<!\w)' + re.escape(marker) + r'(?!\w)', text))
        actual = None
        if len(matches) == 1:
            start, end = matches[0].span()
            values, offset = [], 0
            for value, ancestors in document.chunks:
                if offset < end and offset + len(value) > start:
                    nearest = next((n['attrs'][declaration['attribute']] for n in reversed(ancestors)
                                    if declaration['attribute'] in n['attrs']), None)
                    values.append(nearest)
                offset += len(value)
            if values and all(value == values[0] for value in values):
                actual = values[0]
        results.append({'name': f'html-attribute-{index + 1}', 'marker': marker,
                        'attribute': declaration['attribute'], 'expected': declaration['equals'],
                        'actual': actual, 'passed': actual == declaration['equals']})
    return results


def inspect(folder, response, declarations, profile=None):
    record = response.get('htmlArtifact') if isinstance(response, dict) else None
    if not isinstance(record, dict) or record.get('status') != 'ok':
        return {'status': 'unmeasured', 'error': record.get('error', 'Renderer did not deliver requested HTML')
                if isinstance(record, dict) else 'Renderer did not deliver requested HTML'}
    path = folder / 'candidate.html'
    if not path.is_file() or digest(path) != record.get('sha256'):
        return {'status': 'unmeasured', 'error': 'Delivered HTML is missing or its digest differs'}
    if profile is not None and record.get('profile') != profile:
        return {'status': 'unmeasured', 'error': 'Delivered HTML profile differs from its declaration'}
    result = {'status': 'measured', 'sha256': record['sha256']}
    if profile is not None: result['profile'] = profile
    try:
        for declaration in declarations: validate_declaration(declaration)
        checks = check(path.read_text(encoding='utf-8'), declarations)
        if needs_browser(declarations):
            browser_path = folder / 'html-browser.json'
            if not browser_path.is_file() or digest(browser_path) != record.get('browserFactsSha256'):
                raise ValueError('Delivered HTML browser observations are missing or their digest differs')
            browser = json.loads(browser_path.read_text(encoding='utf-8'))
            renderer = response.get('renderer')
            runtime = renderer.get('runtime', {}) if isinstance(renderer, dict) else {}
            if not browser_metadata_valid(browser, record['sha256'], digest(BROWSER_SOURCE), runtime):
                raise ValueError('HTML browser observation identity differs')
            observations = browser.get('observations')
            indexes = [i for i, d in enumerate(declarations) if d['type'] != 'marker-attribute']
            if (not isinstance(observations, list) or len(observations) != len(indexes) or
                    [o.get('index') if isinstance(o, dict) else None for o in observations] != indexes):
                raise ValueError('HTML browser observations do not cover the declarations')
            result['browser'] = {k: v for k, v in browser.items() if k != 'observations'}
            for index, observation in zip(indexes, observations):
                declaration = declarations[index]
                if declaration['type'] == 'math-expression':
                    checks.append({'name': f'html-math-{index + 1}', 'marker': declaration['marker'],
                                   'observation': observation,
                                   'passed': math_expression_pass(declaration, observation, index)})
                elif declaration['type'] == 'marker-readable':
                    checks.append({'name': f'html-readable-{index + 1}', 'marker': declaration['marker'],
                                   'tokens': declaration['tokens'], 'observation': observation,
                                   'passed': readable_pass(declaration, observation, index)})
                elif declaration['type'] == 'marker-block-width':
                    checks.append({'name': f'html-width-{index + 1}', 'marker': declaration['marker'],
                                   'reference': declaration['reference'], 'tolerancePx': declaration['tolerancePx'],
                                   'observation': observation,
                                   'passed': block_width_pass(declaration, observation, index)})
                elif declaration['type'] == 'review-display':
                    checks.append({'name': f'html-review-{index + 1}', 'marker': declaration['marker'],
                                   'expected': declaration['expected'], 'observation': observation,
                                   'passed': review_display_pass(declaration, observation, index)})
                elif declaration['type'] == 'named-checkbox':
                    checks.append({'name': f'html-checkbox-{index + 1}', 'marker': declaration['marker'],
                                   'checked': declaration['checked'], 'observation': observation,
                                   'passed': checkbox_pass(declaration, observation, index)})
                elif declaration['type'] == 'marker-dom-attribute':
                    checks.append({'name': f'html-dom-attribute-{index + 1}', 'marker': declaration['marker'],
                                   'attribute': declaration['attribute'], 'expected': declaration['equals'],
                                   'observation': observation,
                                   'passed': dom_attribute_pass(declaration, observation, index)})
                elif declaration['type'] == 'marker-computed-style':
                    checks.append({'name': f'html-style-{index + 1}', 'marker': declaration['marker'],
                                   'property': declaration['property'], 'expected': declaration['equals'],
                                   'observation': observation,
                                   'passed': computed_style_pass(declaration, observation, index)})
                else:
                    raise ValueError('Unknown delivered HTML assertion')
        result['checks'] = sorted(checks, key=lambda c: int(c['name'].rsplit('-', 1)[1]))
    except (UnicodeError, ValueError, TypeError) as error:
        return {'status': 'unmeasured', 'error': str(error)}
    return result


def aggregate(cases, declarations, browser_sha=None, profiles=None):
    by_id = {case['id']: case for case in cases}
    profiles = profiles or {}
    measured = passed = 0
    for cid, required in declarations.items():
        for declaration in required: validate_declaration(declaration)
        case = by_id.get(cid, {})
        value = case.get('html', {})
        if not isinstance(value, dict):
            raise ValueError('Invalid delivered HTML measurement')
        if value.get('status') == 'measured':
            if cid in profiles and value.get('profile') != profiles[cid]:
                raise ValueError('Invalid delivered HTML profile coverage')
            if needs_browser(required):
                adapter = case.get('adapter')
                renderer = adapter.get('renderer') if isinstance(adapter, dict) else {}
                runtime = renderer.get('runtime', {}) if isinstance(renderer, dict) else {}
                if not browser_metadata_valid(value.get('browser'), value.get('sha256'), browser_sha, runtime):
                    raise ValueError('Invalid HTML browser measurement identity')
            checks = value.get('checks', [])
            if not isinstance(checks, list) or len(checks) != len(required):
                raise ValueError('Invalid delivered HTML check coverage')
            for index, (declaration, item) in enumerate(zip(required, checks)):
                if not isinstance(item, dict) or type(item.get('passed')) is not bool or item.get('marker') != declaration['marker']:
                    raise ValueError('Invalid delivered HTML check coverage')
                if declaration['type'] == 'marker-attribute':
                    valid = (item.get('name') == f'html-attribute-{index + 1}' and item.get('attribute') == declaration['attribute'] and
                             item.get('expected') == declaration['equals'] and item['passed'] == (item.get('actual') == declaration['equals']))
                elif declaration['type'] == 'math-expression':
                    valid = (item.get('name') == f'html-math-{index + 1}' and
                             item['passed'] == math_expression_pass(declaration, item.get('observation'), index))
                elif declaration['type'] == 'marker-readable':
                    valid = (item.get('name') == f'html-readable-{index + 1}' and item.get('tokens') == declaration['tokens'] and
                             item['passed'] == readable_pass(declaration, item.get('observation'), index))
                elif declaration['type'] == 'marker-block-width':
                    valid = (item.get('name') == f'html-width-{index + 1}' and item.get('reference') == declaration['reference'] and
                             item.get('tolerancePx') == declaration['tolerancePx'] and
                             item['passed'] == block_width_pass(declaration, item.get('observation'), index))
                elif declaration['type'] == 'review-display':
                    valid = (item.get('name') == f'html-review-{index + 1}' and item.get('expected') == declaration['expected'] and
                             item['passed'] == review_display_pass(declaration, item.get('observation'), index))
                elif declaration['type'] == 'named-checkbox':
                    valid = (item.get('name') == f'html-checkbox-{index + 1}' and item.get('checked') is declaration['checked'] and
                             item['passed'] == checkbox_pass(declaration, item.get('observation'), index))
                elif declaration['type'] == 'marker-dom-attribute':
                    valid = (item.get('name') == f'html-dom-attribute-{index + 1}' and
                             item.get('attribute') == declaration['attribute'] and
                             'expected' in item and item['expected'] == declaration['equals'] and
                             item['passed'] == dom_attribute_pass(declaration, item.get('observation'), index))
                elif declaration['type'] == 'marker-computed-style':
                    valid = (item.get('name') == f'html-style-{index + 1}' and item.get('property') == declaration['property'] and
                             item.get('expected') == declaration['equals'] and
                             item['passed'] == computed_style_pass(declaration, item.get('observation'), index))
                else:
                    valid = False
                if not valid: raise ValueError('Invalid delivered HTML check coverage')
            measured += 1
            passed += all(c['passed'] for c in checks)
    return {'required': len(declarations), 'measured': measured, 'passed': passed,
            'complete': measured == len(declarations)}
