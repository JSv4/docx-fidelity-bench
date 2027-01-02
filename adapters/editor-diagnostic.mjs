// Observe shipped browser UI and real clipboard actions; no renderer test harness is loaded.
import { createServer } from 'node:http';
import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { dirname, resolve, sep } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const source = resolve(process.argv[2]), registryPath = resolve(process.argv[3]), output = resolve(process.argv[4]);
const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const registry = JSON.parse(await readFile(registryPath, 'utf8'));
const build = JSON.parse(await readFile(resolve(output, 'build.json'), 'utf8'));
const { chromium } = await import(pathToFileURL(resolve(source, 'npm/node_modules/playwright/index.mjs')).href);
const sha = data => createHash('sha256').update(data).digest('hex');
const framework = resolve(source, 'npm/dist/wasm/_framework');
const server = createServer(async (req, res) => {
  try {
    const name = new URL(req.url, 'http://localhost').pathname;
    let file;
    if (name === '/') file = resolve(root, 'docs/editor/host.html');
    else if (name === '/editor.bundle.js') file = resolve(source, 'npm/dist/editor.bundle.js');
    else if (name.startsWith('/_framework/')) {
      file = resolve(framework, name.slice('/_framework/'.length));
      if (!file.startsWith(framework + sep)) throw new Error('Invalid asset path');
    } else { res.writeHead(404); res.end(); return; }
    res.setHeader('Content-Type', file.endsWith('.js') ? 'text/javascript' : file.endsWith('.wasm') ? 'application/wasm' : file.endsWith('.html') ? 'text/html' : 'application/octet-stream');
    res.end(await readFile(file));
  } catch { res.writeHead(404); res.end(); }
});
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
const url = `http://127.0.0.1:${server.address().port}`;
let browser;
const result = { schema: 1, suite: registry.suite, commit: build.commit, browser: null, richClipboardIsolation: 'separate-document', cases: [] };
try {
  const executablePath = chromium.executablePath();
  browser = await chromium.launch({ headless: true, executablePath });
  result.browser = browser.version();
  result.browserExecutableSha256 = sha(await readFile(executablePath));
  for (const item of registry.cases) {
    const page = await browser.newPage({ viewport: { width: 1250, height: 950 } });
    // Collapse the caret, as a click there would, just before content (at the end of the text node that precedes it:
    // 'before'), just after it (at the start of the text node that follows it: 'after') or just after the first
    // occurrence of some text ('at'; empty text is the start of the paragraph's first text node, or of the paragraph when it
    // holds none), in the first editable
    // paragraph that holds such a node.
    const caret = ([side, text]) => page.evaluate(({ side, text }) => {
      for (const p of window.editorDiagnostic.ribbon.surface.querySelectorAll('[data-anchor][contenteditable="true"]')) {
        const walker = document.createTreeWalker(p, NodeFilter.SHOW_TEXT);
        for (let node = walker.nextNode(); node; node = walker.nextNode()) {
          const value = node.textContent;
          const offset = side === 'before' && value.endsWith(text) ? value.length : side === 'after' && value.startsWith(text) ? 0
            : side === 'at' && value.includes(text) ? value.indexOf(text) + text.length : -1;
          if (offset >= 0) { p.focus(); window.getSelection().collapse(node, offset); return; }
        }
        // v6: Docxodus now draws an empty paragraph without a text node; its start is the paragraph's own.
        if (side === 'at' && !text) { p.focus(); window.getSelection().collapse(p, 0); return; }
      }
      throw new Error('Fixture text for the caret was not rendered');
    }, { side, text });
    // The list item holding `text` as the page shows it: its number (null outside a list) and the text of the deletions
    // the editor's public revisionElements() finds in it. The item is found again by its text, as a redraw replaces it.
    const listItem = text => page.evaluate(text => {
      const editor = window.editorDiagnostic.ribbon.editor;
      const block = [...window.editorDiagnostic.ribbon.surface.querySelectorAll('[data-anchor]')].find(b => b.textContent.includes(text));
      if (!block) throw new Error('List item text was not rendered');
      const marker = block.querySelector(':scope > [data-list-marker]');
      const deleted = editor.revisionElements().filter(mark => mark.tagName === 'DEL' && block.contains(mark));
      return { marker: marker ? marker.innerText.trim() : null, deleted: deleted.map(mark => mark.textContent).join('') };
    }, text);
    const record = { id: item.id, action: item.action, inputSha256: item.sha256, status: 'unmeasured', pageErrors: [] };
    page.on('pageerror', error => record.pageErrors.push(String(error)));
    try {
      await page.goto(url + (item.action === 'copy-classes' ? '/?classes=1' : item.view === 'page' ? '/?paginated=1'
        : item.revisions === 'hidden' ? '/?revisions=hidden' : '/'));
      await page.waitForFunction(() => !!window.editorDiagnostic, { timeout: 60000 });
      const bytes = await readFile(resolve(root, item.input));
      await page.evaluate(({ bytes, name, commit }) => {
        window.editorDiagnostic.ribbon.open(new Uint8Array(bytes), name + '.docx');
        document.getElementById('label').textContent = `${name} — Docxodus ${commit.slice(0, 8)}`;
      }, { bytes: [...bytes], name: item.id, commit: build.commit });
      await page.locator('[data-tab="review"]').click();
      if (item.action === 'revision-target') {
        record.targetText = await page.evaluate(() => {
          const editor = window.editorDiagnostic.ribbon.editor;
          const mark = editor.revisionElements()[0];
          const entry = editor.revisionAt(mark.cloneNode(true));
          if (entry) editor.acceptRevision(entry.id);
          return entry?.text ?? null;
        });
      } else if (item.action === 'caret') {
        await page.evaluate(() => {
          const p = window.editorDiagnostic.ribbon.surface.querySelector('[data-anchor][contenteditable="true"]');
          p.focus();
          const walker = document.createTreeWalker(p, NodeFilter.SHOW_TEXT);
          for (let node = walker.nextNode(); node; node = walker.nextNode()) {
            const start = node.textContent.indexOf('1.2');
            if (start >= 0) { window.getSelection().collapse(node, start + 3); return; }
          }
          throw new Error('Fixture prefix was not rendered');
        });
        await page.keyboard.press('ArrowRight');
        await page.keyboard.insertText('X');
        await page.evaluate(() => document.activeElement.blur());
      } else if (item.action === 'atom-edits' || item.action === 'atom-delete') {
        // Collapse the caret just before a field atom or just after one, as a click there would.
        if (item.action === 'atom-edits') {
          for (const [side, text, typed] of item.typing) { await caret([side, text]); await page.keyboard.type(typed); }
        } else {
          await caret(item.caret);
          await page.keyboard.press('ArrowRight');
          await page.keyboard.press('Delete');
        }
        await page.evaluate(() => document.activeElement.blur());
      } else if (item.action === 'break-before-deletion' || item.action === 'break-before-atom') {
        // Shift+Enter where the paragraph's live text ends before a deletion or an atom, type, and leave the paragraph.
        await caret(item.caret);
        await page.keyboard.press('Shift+Enter');
        await page.keyboard.type(item.typed);
        await page.evaluate(() => document.activeElement.blur());
      } else if (item.action === 'list-deletion-shown') {
        // Turn tracking on with the ribbon's own Track changes box, delete with Backspace at the item's end, then move
        // focus with a real click on another paragraph and read the item once the page has drawn it.
        if (item.track) await page.locator('[data-dxr="trackchanges"]').check();
        record.markerBefore = (await listItem(item.item)).marker;
        await caret(item.caret);
        for (let n = 0; n < item.backspaces; n++) await page.keyboard.press('Backspace');
        await page.locator('[data-anchor]', { hasText: item.click }).first().click();
        await page.evaluate(() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done))));
        const after = await listItem(item.item);
        Object.assign(record, { markerAfter: after.marker, pageDeleted: after.deleted,
          focused: await page.evaluate(() => document.activeElement?.closest('[data-anchor]')?.textContent ?? null) });
      } else if (item.action === 'paste-formatting') {
        // Put the declared plain text and HTML on the clipboard, then paste them with a real Ctrl+V and leave the paragraph.
        await page.context().grantPermissions(['clipboard-read', 'clipboard-write'], { origin: url });
        await page.evaluate(async flavours => navigator.clipboard.write([new ClipboardItem(Object.fromEntries(
          Object.entries(flavours).map(([type, value]) => [type, new Blob([value], { type })])))]), item.clipboard);
        await caret(item.caret);
        await page.keyboard.press('Control+v');
        await page.evaluate(() => document.activeElement.blur());
      } else if (item.action === 'gesture') {
        // v4: the declared steps, in order; then the caret leaves the paragraph.
        for (const [kind, ...args] of item.steps) {
          if (kind === 'caret') {
            await page.evaluate(([side, text, offset]) => {
              // 'note-end': the first paragraph of the page view's note areas, not the body's.
              const surface = window.editorDiagnostic.ribbon.surface;
              const p = surface.querySelector((side === 'note-end' ? '.page-footnotes ' : '') + '[data-anchor][contenteditable="true"]');
              if (!p) throw new Error('Fixture paragraph for the caret was not rendered');
              if (side === 'note-end') {
                // The layout the case declares (`text`): 'split', the paragraph continued in a later page's note area,
                // where the page view shows the rest of it as a copy without the paragraph's anchor, or 'whole'.
                const areas = [...surface.querySelectorAll('.page-footnotes')];
                const next = areas.slice(areas.findIndex(area => area.contains(p)) + 1)
                  .map(area => area.querySelector(p.localName)).find(Boolean);
                const split = !!next && !next.hasAttribute('data-anchor');
                if (split !== (text === 'split')) throw new Error(`The note paragraph is ${split ? '' : 'not '}split across pages`);
              }
              p.focus();
              const selection = window.getSelection();
              if (side === 'end' || side === 'note-end') { selection.selectAllChildren(p); selection.collapseToEnd(); return; }
              const walker = document.createTreeWalker(p, NodeFilter.SHOW_TEXT);
              for (let node = walker.nextNode(); node; node = walker.nextNode()) {
                const value = node.textContent;
                if (side === 'before' && value.endsWith(text)) { selection.collapse(node, value.length); return; }
                if (side === 'after' && value.startsWith(text)) { selection.collapse(node, 0); return; }
                if (side === 'in' && value.includes(text)) { selection.collapse(node, value.indexOf(text) + offset); return; }
              }
              throw new Error('Fixture text for the caret was not rendered');
            }, args);
          } else if (kind === 'press') await page.keyboard.press(args[0]);
          else if (kind === 'type') await page.keyboard.type(args[0]);
          else if (kind === 'copy-from-label') {
            // A selection that starts in the host page's own heading: the browser, not the editor, writes the copy.
            await page.context().grantPermissions(['clipboard-read', 'clipboard-write'], { origin: url });
            await page.evaluate(() => {
              const p = window.editorDiagnostic.ribbon.surface.querySelector('[data-anchor][contenteditable="true"]');
              const range = document.createRange();
              range.setStart(document.getElementById('label').firstChild, 0);
              range.setEnd(p, p.childNodes.length);
              window.getSelection().removeAllRanges();
              window.getSelection().addRange(range);
            });
            await page.keyboard.press('Control+c');
            Object.assign(record, await page.evaluate(async () => {
              const [entry] = await navigator.clipboard.read();
              const html = entry && entry.types.includes('text/html') ? await (await entry.getType('text/html')).text() : null;
              return { clipboardHtml: html, clipboardPlain: await navigator.clipboard.readText() };
            }));
          } else throw new Error('Unknown gesture step: ' + kind);
        }
        await page.evaluate(() => document.activeElement?.blur());
      } else if (item.action === 'note-enter' || item.action === 'enter-before-deletion' || item.action === 'bold-collapsed-caret'
          || item.action === 'tab-before-atom' || item.action === 'list-number-click' || item.action === 'list-citation-delete'
          || item.action === 'enter-over-text-after-citation' || item.action === 'type-over-text-after-citation'
          || item.action === 'type-after-deletion-after-citation' || item.action === 'enter-over-word'
          || item.action === 'delete-first-equal-word') {
        // v5: the declared steps, in order: a caret placed as a click would place it, a selection of the first
        // occurrence of some text, key presses, typing, and real mouse clicks; then the caret leaves the paragraph.
        for (const [kind, ...args] of item.keys) {
          if (kind === 'caret') await caret(args);
          else if (kind === 'press') await page.keyboard.press(args[0]);
          else if (kind === 'type') await page.keyboard.type(args[0]);
          else if (kind === 'select') {
            await page.evaluate(text => {
              for (const p of window.editorDiagnostic.ribbon.surface.querySelectorAll('[data-anchor][contenteditable="true"]')) {
                const walker = document.createTreeWalker(p, NodeFilter.SHOW_TEXT);
                for (let node = walker.nextNode(); node; node = walker.nextNode()) {
                  const at = node.textContent.indexOf(text);
                  if (at < 0) continue;
                  p.focus();
                  window.getSelection().setBaseAndExtent(node, at, node, at + text.length);
                  return;
                }
              }
              throw new Error('Fixture text for the selection was not rendered');
            }, args[0]);
          } else if (kind === 'extend') {
            // v6: extend the selection from the caret to the end of the first occurrence of some text.
            await page.evaluate(text => {
              const walker = document.createTreeWalker(window.editorDiagnostic.ribbon.surface, NodeFilter.SHOW_TEXT);
              for (let node = walker.nextNode(); node; node = walker.nextNode()) {
                const at = node.textContent.indexOf(text);
                if (at >= 0) { window.getSelection().extend(node, at + text.length); return; }
              }
              throw new Error('Fixture text to extend the selection to was not rendered');
            }, args[0]);
          } else if (kind === 'click') {
            // 'number': the list number of the block holding the text; 'start': the left edge of the text's first letter,
            // which puts the caret before it. The pointer first rests there, as a hand's would, and the click lands on the
            // point of the number nearest its centre that the page still shows once it has drawn its hover chrome (the
            // ribbon's block handle covers part of the number), so a click on the number never reaches anything else.
            const target = ([where, text]) => {
              const block = [...window.editorDiagnostic.ribbon.surface.querySelectorAll('[data-anchor]')].find(b => b.textContent.includes(text));
              if (!block) throw new Error('Fixture text for the click was not rendered');
              if (where === 'number') {
                const marker = block.querySelector(':scope > [data-list-marker]');
                if (!marker) throw new Error('The block has no list number');
                const box = marker.getBoundingClientRect(), y = box.top + box.height / 2, centre = box.left + box.width / 2;
                const hit = document.elementFromPoint(centre, y);
                const xs = [...Array(Math.floor(box.width / 2)).keys()].flatMap(d => [centre + d, centre - d]);
                const x = xs.find(x => x > box.left && x < box.right && marker.contains(document.elementFromPoint(x, y)));
                return { x: x ?? null, y, centre: hit && !marker.contains(hit) ? hit.className || hit.tagName : 'number' };
              }
              const walker = document.createTreeWalker(block, NodeFilter.SHOW_TEXT);
              for (let node = walker.nextNode(); node; node = walker.nextNode()) {
                const at = node.textContent.indexOf(text);
                if (at < 0) continue;
                const range = document.createRange();
                range.setStart(node, at);
                range.setEnd(node, at + 1);
                const box = range.getBoundingClientRect();
                return { x: box.left + 1, y: box.top + box.height / 2, centre: null };
              }
              throw new Error('Fixture text for the click was not rendered');
            };
            const first = await page.evaluate(target, args);
            await page.mouse.move(first.x ?? 0, first.y);
            await page.evaluate(() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done))));
            const point = await page.evaluate(target, args);
            if (point.x === null) throw new Error('No point of the list number is left to click');
            // What a click on the number's centre would reach, recorded for the evidence; not checked.
            (record.clicks ??= []).push({ where: args[0], centre: point.centre });
            await page.mouse.click(point.x, point.y);
          } else throw new Error('Unknown key step: ' + kind);
        }
        await page.evaluate(() => document.activeElement?.blur());
        await page.evaluate(() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done))));
        // The number each note citation in the body shows, in order (the notes' own numbers are left out).
        record.citations = await page.evaluate(() => [...window.editorDiagnostic.ribbon.surface.querySelectorAll('a.footnote-ref, a.endnote-ref')]
          .filter(a => !a.closest('section.footnotes, section.endnotes')).map(a => a.innerText.trim()));
      } else if (item.action === 'tab-after-typing') {
        // Type at the paragraph's end, step back one character and press Tab before the caret leaves the paragraph.
        await page.evaluate(() => {
          const p = window.editorDiagnostic.ribbon.surface.querySelector('[data-anchor][contenteditable="true"]');
          p.focus();
          window.getSelection().selectAllChildren(p);
          window.getSelection().collapseToEnd();
        });
        await page.keyboard.type(item.typed);
        await page.keyboard.press('ArrowLeft');
        await page.keyboard.press('Tab');
        await page.evaluate(() => document.activeElement.blur());
      } else if (item.action === 'clipboard-html') {
        // Read the clipboard's own text/html as written, rather than what a paste target would keep of it.
        await page.context().grantPermissions(['clipboard-read', 'clipboard-write'], { origin: url });
        await page.evaluate(() => {
          const p = window.editorDiagnostic.ribbon.surface.querySelector('[data-anchor][contenteditable="true"]');
          p.focus();
          const selection = window.getSelection(), range = document.createRange();
          range.selectNodeContents(p);
          selection.removeAllRanges(); selection.addRange(range);
        });
        await page.keyboard.press('Control+c');
        Object.assign(record, await page.evaluate(async () => {
          const [entry] = await navigator.clipboard.read();
          const html = entry && entry.types.includes('text/html') ? await (await entry.getType('text/html')).text() : null;
          return { clipboardHtml: html, clipboardPlain: await navigator.clipboard.readText() };
        }));
      } else if (item.action.startsWith('copy')) {
        await page.evaluate(() => {
          const p = window.editorDiagnostic.ribbon.surface.querySelector('[data-anchor][contenteditable="true"]');
          p.focus();
          const selection = window.getSelection(), range = document.createRange();
          range.selectNodeContents(p);
          selection.removeAllRanges(); selection.addRange(range);
        });
        await page.keyboard.press('Control+c');
        await page.locator('#paste-plain').focus();
        await page.keyboard.press('Control+v');
        record.copiedPlain = await page.locator('#paste-plain').inputValue();
        const richTarget = page.frameLocator('#paste-rich').locator('#target');
        await richTarget.focus();
        await page.keyboard.press('Control+v');
        Object.assign(record, await richTarget.evaluate(target => {
          const walker = document.createTreeWalker(target, NodeFilter.SHOW_TEXT), richRuns = [];
          for (let node = walker.nextNode(); node; node = walker.nextNode()) {
            if (!node.textContent) continue;
            const style = getComputedStyle(node.parentElement);
            richRuns.push({ text: node.textContent, weight: style.fontWeight, style: style.fontStyle });
          }
          return { richText: target.textContent.replace(/\u00a0/g, ' '), richRuns,
            richFormatted: richRuns.length > 0 && richRuns.every(run => Number(run.weight) >= 600 && run.style === 'italic') };
        }));
      }
      record.badge = await page.locator('[data-dxr="revcount"]').textContent();
      const saved = Buffer.from(await page.evaluate(() => [...window.editorDiagnostic.ribbon.editor.save()]));
      await writeFile(resolve(output, item.id + '.docx'), saved);
      record.outputSha256 = sha(saved);
      record.status = 'observed';
    } catch (error) { record.error = String(error); }
    const png = await page.screenshot({ path: resolve(output, item.id + '.png'), fullPage: true });
    record.pngSha256 = sha(png);
    result.cases.push(record);
    await page.close();
  }
} catch (error) { result.error = String(error); }
finally {
  if (browser) await browser.close();
  await new Promise(resolve => server.close(resolve));
  await writeFile(resolve(output, 'observations.json'), JSON.stringify(result, null, 2) + '\n');
}
