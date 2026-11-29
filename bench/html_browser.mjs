// Original DOM observer. It reads the delivered artifact in a separate, script-disabled page;
// it does not call the renderer's layout or diagnostic helpers.
import { createHash } from 'node:crypto';
export const VERSION = 1;
export const VIEWPORT = { width: 1280, height: 1024 };
export const LAUNCH_ARGS = ['--force-color-profile=srgb', '--font-render-hinting=none'];
export const needsBrowser = declarations => declarations.some(d => d.type !== 'marker-attribute');

export function collectReadableFacts(declarations) {
  const rectangle = r => [r.left, r.top, r.right, r.bottom];
  const portRectangle = element => {
    const r = element.getBoundingClientRect();
    const sx = element.offsetWidth ? r.width / element.offsetWidth : 1;
    const sy = element.offsetHeight ? r.height / element.offsetHeight : 1;
    const left = r.left + element.clientLeft * sx, top = r.top + element.clientTop * sy;
    return [left, top, left + element.clientWidth * sx, top + element.clientHeight * sy];
  };
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const segments = [];
  let text = '', previousBlock = null, node;
  while ((node = walker.nextNode())) {
    if (segments.length > 100000) throw new Error('Delivered HTML exceeds the observer node limit');
    let hidden = false;
    for (let parent = node.parentElement; parent; parent = parent.parentElement) {
      const style = getComputedStyle(parent);
      if (parent.matches('script,style,template,head,[hidden]') || style.display === 'none' ||
          style.visibility === 'hidden' || Number(style.opacity) === 0 || parseFloat(style.fontSize) === 0) {
        hidden = true; break;
      }
    }
    if (hidden) continue;
    const block = node.parentElement?.closest('p,div,section,aside,li,td,h1,h2,h3,h4,h5,h6');
    if (block !== previousBlock) text += '\n';
    previousBlock = block;
    segments.push({ node, start: text.length, end: text.length + node.data.length });
    text += node.data;
  }
  const normalized = text.replace(/\s+/g, ' ').trim();
  const escape = value => value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const find = marker => Array.from(text.matchAll(new RegExp('(?<![\\p{L}\\p{N}_])' + escape(marker) + '(?![\\p{L}\\p{N}_])', 'gu')));
  const blockOf = offset => {
    let element = segments.find(s => s.start <= offset && s.end > offset)?.node.parentElement;
    while (element?.parentElement && !['block', 'flow-root', 'flex', 'grid', 'list-item', 'table-cell'].includes(getComputedStyle(element).display)) {
      element = element.parentElement;
    }
    return element;
  };
  // Content-box width of a marker's nearest block: the line length left for its text.
  // Padding and borders are scaled like the rendered box, as portRectangle scales client sizes.
  const contentWidth = element => {
    const style = getComputedStyle(element), width = element.getBoundingClientRect().width;
    const scale = element.offsetWidth ? width / element.offsetWidth : 1;
    return width - scale * ['paddingLeft', 'paddingRight', 'borderLeftWidth', 'borderRightWidth']
      .reduce((sum, name) => sum + parseFloat(style[name]), 0);
  };
  const SVG = 'http://www.w3.org/2000/svg', MATHML = 'http://www.w3.org/1998/Math/MathML';
  // A colour as opaque sRGB `rgb(R, G, B)` where it is one. The browser already writes most computed
  // colours that way; another notation (oklch(), lab(), color(srgb ...)) is drawn on a canvas and read
  // back. A value that is not a colour, such as an SVG paint server, is returned unchanged.
  const srgb = value => {
    if (/^rgba?\(/.test(value) || !CSS.supports('color', value)) return value;
    const context = Object.assign(document.createElement('canvas'), { width: 1, height: 1 }).getContext('2d');
    context.fillStyle = value; context.fillRect(0, 0, 1, 1);
    const [r, g, b, a] = context.getImageData(0, 0, 1, 1).data;
    return a === 255 ? `rgb(${r}, ${g}, ${b})` : `rgba(${r}, ${g}, ${b}, ${+(a / 255).toFixed(3)})`;
  };
  // Text paints with its colour in HTML and MathML, and with its fill in SVG (text placed directly in a
  // <foreignObject> is laid out as HTML and paints with its colour).
  const paintedColour = element => srgb(getComputedStyle(element).getPropertyValue(
    element.namespaceURI === SVG && element.localName !== 'foreignObject' ? 'fill' : 'color'));
  // The decoration lines painted on an element's text. text-decoration-line is not inherited: an
  // ancestor's line (an <a>'s default underline, say) is drawn through its in-flow inline content
  // while each descendant's own computed value stays "none". So collect the lines of the element and
  // of every ancestor whose decoration reaches it. In HTML, propagation stops at an inline block, a
  // float or an out-of-flow box: its own lines still apply, those of the boxes around it do not. No HTML
  // ancestor decorates the text inside an <svg> or <math> placed in HTML, while every element between
  // that outermost <svg> or <math> and the text does, the root itself, a nested <svg> and HTML in a
  // <foreignObject> included. An element with display: contents has no box and paints no line of its
  // own. A blink line is never painted, nor is a line whose text-decoration-color is fully transparent,
  // except in SVG, which paints its lines with the fill.
  const paintedDecorationLines = element => {
    const lines = new Set();
    for (let parent = element; parent; parent = parent.parentElement) {
      const style = getComputedStyle(parent), svg = parent.namespaceURI === SVG, math = parent.namespaceURI === MATHML;
      if (style.display !== 'contents' && (svg || !/^rgba\(.*, 0\)$/.test(srgb(style.textDecorationColor)))) {
        for (const line of style.textDecorationLine.split(/\s+/)) if (line && !['none', 'blink'].includes(line)) lines.add(line);
      }
      if (svg || math ? ['svg', 'math'].includes(parent.localName) && parent.parentElement?.namespaceURI !== parent.namespaceURI
        : style.float !== 'none' || ['absolute', 'fixed'].includes(style.position) ||
          ['inline-block', 'inline-table', 'inline-flex', 'inline-grid', '-webkit-inline-box'].includes(style.display)) break;
    }
    const order = ['underline', 'overline', 'line-through'];
    const painted = [...order.filter(line => lines.has(line)), ...[...lines].filter(line => !order.includes(line)).sort()];
    return painted.length ? painted.join(' ') : 'none';
  };
  const observations = [];
  for (let index = 0; index < declarations.length; index++) {
    const declaration = declarations[index];
    if (declaration.type === 'marker-attribute') continue;
    if (!['marker-readable', 'marker-computed-style', 'marker-dom-attribute', 'marker-block-width', 'named-checkbox', 'review-display', 'math-expression'].includes(declaration.type)) throw new Error('Unknown browser HTML assertion');
    if (declaration.type === 'math-expression') {
      const formulas = [...document.querySelectorAll('math')];
      const facts = { index, marker: declaration.marker, matches: formulas.length };
      if (formulas.length === 1) {
        const math = formulas[0];
        const tree = (element, depth = 0) => {
          if (depth > 16 || element.namespaceURI !== 'http://www.w3.org/1998/Math/MathML') return null;
          const tag = element.localName, children = [...element.children];
          if (['mi', 'mn', 'mo'].includes(tag)) return children.length ? null : [tag, element.textContent];
          if ([...element.childNodes].some(node => node.nodeType === 3 && node.textContent.trim())) return null;
          if (!['math', 'mrow', 'mfrac', 'msqrt', 'mroot'].includes(tag)) return null;
          const parts = children.map(child => tree(child, depth + 1));
          if (parts.some(part => part === null)) return null;
          return tag === 'math' || tag === 'mrow'
            ? parts.length === 1 ? parts[0] : ['mrow', ...parts] : [tag, ...parts];
        };
        Object.assign(facts, { namespace: math.namespaceURI, display: math.getAttribute('display') ?? 'inline',
          computedDisplay: getComputedStyle(math).display, tree: tree(math),
          fractionBars: [...math.querySelectorAll('mfrac')].map(fraction => fraction.getAttribute('linethickness')),
          rectangle: rectangle(math.getBoundingClientRect()), visible: true });
        const elements = [math, ...math.querySelectorAll('*')];
        for (let parent = math.parentElement; parent; parent = parent.parentElement) elements.push(parent);
        for (const element of elements) {
          const style = getComputedStyle(element);
          if (element.matches('[hidden]') || style.display === 'none' || parseFloat(style.fontSize) === 0 ||
              ['hidden', 'collapse'].includes(style.visibility) || Number(style.opacity) === 0) facts.visible = false;
        }
      }
      observations.push(facts);
      continue;
    }
    if (declaration.type === 'named-checkbox') {
      const controls = [...document.querySelectorAll('[role="checkbox"],input[type="checkbox"]')]
        .filter(element => element.getAttribute('aria-label') === declaration.marker);
      const facts = { index, marker: declaration.marker, matches: controls.length,
        text: controls.map(element => element.getAttribute('aria-label')).join(' '), ports: [] };
      if (controls.length === 1) {
        const control = controls[0];
        facts.checked = control.matches('input[type="checkbox"]') ? control.checked
          : control.getAttribute('aria-checked') === 'true' ? true : control.getAttribute('aria-checked') === 'false' ? false : null;
        facts.visible = true;
        facts.before = rectangle(control.getBoundingClientRect());
        for (let parent = control; parent; parent = parent.parentElement) {
          const style = getComputedStyle(parent);
          if (parent.matches('[hidden],[aria-hidden="true"]') || style.display === 'none' ||
              ['hidden', 'collapse'].includes(style.visibility) || Number(style.opacity) === 0) facts.visible = false;
          if (['auto', 'scroll', 'hidden', 'clip'].includes(style.overflowY) ||
              ['auto', 'scroll', 'hidden', 'clip'].includes(style.overflowX)) {
            const clip = portRectangle(parent);
            facts.ports.push({ overflowY: style.overflowY, overflowX: style.overflowX,
              before: facts.before, clipBefore: clip, clipAfter: clip,
              scrollHeight: parent.scrollHeight, clientHeight: parent.clientHeight });
          }
        }
        facts.after = facts.before;
        facts.viewport = [0, 0, document.documentElement.clientWidth, document.documentElement.clientHeight];
        const captions = segments.filter(s => s.node.data.trim() === declaration.caption);
        if (captions.length === 1) {
          const range = document.createRange();
          const caption = captions[0].node, start = caption.data.indexOf(declaration.caption);
          range.setStart(caption, start); range.setEnd(caption, start + declaration.caption.length);
          facts.caption = rectangle(range.getBoundingClientRect());
        }
      }
      observations.push(facts);
      continue;
    }
    const matches = find(declaration.marker);
    const facts = { index, marker: declaration.marker, matches: matches.length, text: normalized, ports: [] };
    if (matches.length !== 1) { observations.push(facts); continue; }
    const start = matches[0].index, end = start + declaration.marker.length;
    const first = segments.find(s => s.start <= start && s.end > start);
    const last = segments.find(s => s.start < end && s.end >= end);
    if (!first || !last) throw new Error('Marker offsets do not map to delivered text nodes');
    if (declaration.type === 'review-display') {
      const labels = [...document.querySelectorAll('.page-balloon b')].map(element => element.textContent);
      facts.reviewCounts = {
        formatBalloons: labels.filter(label => label.startsWith('Formatted')).length,
        commentBalloons: labels.filter(label => label.startsWith('Commented')).length,
        insertions: document.querySelectorAll('ins').length,
        deletions: document.querySelectorAll('del').length,
        areas: document.querySelectorAll('.page-markup-area').length,
        layers: document.querySelectorAll('.page-markup-layer').length,
      };
    }
    if (declaration.type === 'marker-computed-style') {
      if (!['font-size', 'color', 'text-decoration-line'].includes(declaration.property)) throw new Error('Unknown computed HTML style property');
      const value = element => declaration.property === 'text-decoration-line' ? paintedDecorationLines(element)
        : declaration.property === 'color' ? paintedColour(element) : getComputedStyle(element).getPropertyValue(declaration.property);
      facts.computedStyle = { [declaration.property]: segments.filter(s => s.start < end && s.end > start)
        .map(s => value(s.node.parentElement)) };
    }
    if (declaration.type === 'marker-dom-attribute') {
      // The attribute of the nearest element around each fragment that carries it, in the document the
      // browser built from the HTML: a parser that closes a link early leaves the later text outside it.
      if (!/^[a-z][a-z0-9-]*$/.test(declaration.attribute)) throw new Error('Unknown DOM attribute');
      facts.attribute = segments.filter(s => s.start < end && s.end > start)
        .map(s => s.node.parentElement.closest(`[${declaration.attribute}]`)?.getAttribute(declaration.attribute) ?? null);
    }
    const block = blockOf(start);
    if (declaration.type === 'marker-block-width') {
      const reference = find(declaration.reference);
      facts.blockWidth = contentWidth(block);
      facts.reference = { marker: declaration.reference, matches: reference.length,
        ...(reference.length === 1 ? { blockWidth: contentWidth(blockOf(reference[0].index)) } : {}) };
    }
    // Use the same visible-node inventory as the marker search. textContent would
    // count a hidden middle word as readable even when only the final word paints.
    facts.blockText = segments.filter(s => block?.contains(s.node)).map(s => s.node.data)
      .join('').replace(/\s+/g, ' ').trim();
    const range = document.createRange();
    range.setStart(first.node, start - first.start); range.setEnd(last.node, end - last.start);
    const ports = [];
    for (let parent = first.node.parentElement; parent; parent = parent.parentElement) {
      const style = getComputedStyle(parent);
      if (['auto', 'scroll', 'hidden', 'clip'].includes(style.overflowY) ||
          ['auto', 'scroll', 'hidden', 'clip'].includes(style.overflowX)) {
        ports.push({ element: parent, overflowY: style.overflowY, overflowX: style.overflowX });
      }
    }
    // Move only user-scrollable ports below. scrollIntoView could silently scroll a
    // hidden-overflow ancestor and make clipped content appear user-accessible.
    facts.before = rectangle(range.getBoundingClientRect());
    for (const port of ports) {
      const element = port.element, r = range.getBoundingClientRect(), clip = portRectangle(element);
      const outer = element.getBoundingClientRect();
      const sy = element.offsetHeight ? outer.height / element.offsetHeight : 1;
      const sx = element.offsetWidth ? outer.width / element.offsetWidth : 1;
      const observation = { overflowY: port.overflowY, overflowX: port.overflowX,
        before: rectangle(r), clipBefore: clip, scrollHeight: element.scrollHeight, clientHeight: element.clientHeight };
      let top = element.scrollTop, left = element.scrollLeft;
      if (['auto', 'scroll'].includes(port.overflowY)) {
        if (r.bottom > clip[3]) top += (r.bottom - clip[3]) / sy;
        else if (r.top < clip[1]) top += (r.top - clip[1]) / sy;
      }
      if (['auto', 'scroll'].includes(port.overflowX)) {
        if (r.right > clip[2]) left += (r.right - clip[2]) / sx;
        else if (r.left < clip[0]) left += (r.left - clip[0]) / sx;
      }
      element.scrollTo({ top, left, behavior: 'instant' });
      facts.ports.push(observation);
    }
    const final = range.getBoundingClientRect();
    window.scrollBy({ top: final.bottom > innerHeight ? final.bottom - innerHeight : Math.min(0, final.top),
      left: final.right > innerWidth ? final.right - innerWidth : Math.min(0, final.left), behavior: 'instant' });
    facts.after = rectangle(range.getBoundingClientRect());
    facts.viewport = [0, 0, document.documentElement.clientWidth, document.documentElement.clientHeight];
    facts.ports.forEach((observation, i) => { observation.clipAfter = portRectangle(ports[i].element); });
    observations.push(facts);
  }
  return observations;
}

export async function inspectReadableHtml(browser, html, declarations, timeoutMs) {
  if (!Number.isFinite(timeoutMs) || timeoutMs <= 0) throw new Error('No HTML observation budget remains');
  let context, timer;
  const work = (async () => {
    context = await browser.newContext({ viewport: VIEWPORT, javaScriptEnabled: false, offline: true });
    const page = await context.newPage();
    page.setDefaultTimeout(timeoutMs);
    await page.emulateMedia({ media: 'screen' });
    await page.setContent(html, { waitUntil: 'load', timeout: timeoutMs });
    await page.evaluate(() => document.fonts.ready);
    const observations = await page.evaluate(collectReadableFacts, declarations);
    // Read actual painted pixels independently of the delivered control's markup/ARIA.
    // A two-pixel border around its box supplies the local background color.
    if (declarations.some(d => d.type === 'named-checkbox')) {
      const screenshot = await page.screenshot({ animations: 'disabled' });
      const crops = await page.evaluate(async ({ png, rectangles }) => {
        const image = new Image(); image.src = 'data:image/png;base64,' + png; await image.decode();
        const canvas = document.createElement('canvas'); canvas.width = image.width; canvas.height = image.height;
        const context = canvas.getContext('2d'); context.drawImage(image, 0, 0);
        return rectangles.map(rect => {
          if (!rect) return null;
          const x = Math.floor(rect[0]) - 2, y = Math.floor(rect[1]) - 2;
          const width = Math.ceil(rect[2]) + 2 - x, height = Math.ceil(rect[3]) + 2 - y;
          if (x < 0 || y < 0 || width > 256 || height > 256 || x + width > image.width || y + height > image.height) return null;
          return { x, y, width, height, rgba: [...context.getImageData(x, y, width, height).data] };
        });
      }, { png: screenshot.toString('base64'), rectangles: observations.map(o =>
        declarations[o.index].type === 'named-checkbox' && o.matches === 1 ? o.after : null) });
      for (let i = 0; i < observations.length; i++) if (crops[i]) {
        const bytes = Buffer.from(crops[i].rgba);
        observations[i].raster = { ...crops[i], rgba: bytes.toString('base64'),
          sha256: createHash('sha256').update(bytes).digest('hex') };
      }
    }
    return { schema: VERSION, htmlSha256: createHash('sha256').update(html).digest('hex'),
      policy: { viewport: VIEWPORT, javaScriptEnabled: false, offline: true, media: 'screen' },
      observations };
  })();
  const expired = new Promise((_, reject) => {
    timer = setTimeout(() => reject(new Error('HTML observation exceeded the shared conversion budget')), timeoutMs);
  });
  try { return await Promise.race([work, expired]); }
  finally { clearTimeout(timer); if (context) await context.close(); }
}
