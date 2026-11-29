# Link and field gaps in the HTML converter (Docxodus #1875, #1876, #1877, #1878)

`core-v180` adds twenty-one cases for four defects in Docxodus's DOCX-to-HTML converter, which also feeds its PDF
export. Each reproducer has a control that differs from it only in the defect's trigger.

There is no case for [JSv4/Docxodus#1880](https://github.com/JSv4/Docxodus/issues/1880), a `javascript:`, `vbscript:`
or `data:` link target written into the converter's `href`. The HTML the benchmark reads is the export's standalone
HTML, and the export keeps an `href` only for `#`, `http:`, `https:`, `mailto:` and `tel:` targets. A capture on
Docxodus `main` at `547fc77b` already delivered such links with no target, so a case could not tell the converter's
defect from its fix.

| Case | What it holds | Its control | What decides it |
| --- | --- | --- | --- |
| `field-link-note-header` ([#1876](https://github.com/JSv4/Docxodus/issues/1876), fix [#1882](https://github.com/JSv4/Docxodus/pull/1882)) | a complex `HYPERLINK \l "VetchMark"` field in a footnote (`VetchNote`) and in the header (`VetchHeader`) | `-control`: both as `w:hyperlink w:anchor` | `marker-attribute`: each label's `href` is `#VetchMark` |
| `field-link-endnote` (#1876) | the same field in an endnote (`VetchEndnote`) | `-control`: a `w:hyperlink w:anchor` | `marker-attribute`: its `href` is `#VetchMark` |
| `nested-field-code-if` ([#1875](https://github.com/JSv4/Docxodus/issues/1875), fix [#1883](https://github.com/JSv4/Docxodus/pull/1883)) | `{ IF { PAGE } > 1 "BurdockLater" "BurdockFirst" }`, the PAGE's cached result `1` | `-control`: `{ IF 1 > 1 … }` | the visible-word inventory: `BurdockFirst` alone |
| `nested-field-code-hyperlink` (#1875) | `{ HYPERLINK "{ MERGEFIELD BurdockUrl }" }`, the MERGEFIELD's cached result `https://example.com/burdock-merged`, the result `BurdockVisit` | `-control`: `{ HYPERLINK "https://example.com/burdock-merged" }` | the inventory (`BurdockVisit` alone) and `marker-attribute`: its `href` is the merged address |
| `field-link-toc-page-number-complex`, `-simple` ([#1877](https://github.com/JSv4/Docxodus/issues/1877), fix [#1884](https://github.com/JSv4/Docxodus/pull/1884)) | three Campion contents entries written as complex or simple HYPERLINK fields, each with its right dot-leader tab and a PAGEREF field; the headings start pages 2, 3 and 4 | `field-link-toc-page-number-element-control`: the entries as `w:hyperlink w:anchor` | `marker-reference-position` on the page numbers `2`, `3`, `4`, within 1.5pt of LibreOffice's |
| `toc-entry-own-format` ([#1878](https://github.com/JSv4/Docxodus/issues/1878), fix [#1885](https://github.com/JSv4/Docxodus/pull/1885)) | three Bryony entries (`w:hyperlink`): `BryonyRed` in the Hyperlink style with a direct `C00000`, `BryonyDouble` with a direct double underline, `BryonyPlain` with the style only | `-control`: no direct properties | computed `color` and painted `text-decoration-line` per entry; the reproducer's `C00000` ink in the PDF |
| `toc-entry-own-format-field` (#1878) | the same entries as complex HYPERLINK fields; `BryonyDouble`'s leader tab has the direct double underline too | `-control`: no direct properties | the same checks |
| `link-note-reference-inside` (#1878) | a `w:hyperlink` holding `BryonyBefore`, a footnote reference and `BryonyAfter` | `-control`: the reference after the link | `marker-dom-attribute`: both labels inside the link in the browser's document |
| `link-note-reference-inside-field` (#1878) | the same as a complex HYPERLINK field | `-control`: the reference after the field | the same check |
| `field-link-inside-simple-field` (#1878) | a simple QUOTE field (`w:fldSimple`) holding `FennelQuoted` and a complex HYPERLINK field (`FennelLinked`) | `-control`: the complex field just after the simple field | `marker-attribute`: `FennelLinked`'s `href` is its address; `marker-dom-attribute`: `FennelQuoted` is no link |

## Why each case is built this way

- **Notes and headers.** The links point at a body bookmark, so no relationship lives outside the main document. The
  delivered HTML is paginated, and a paginated view already grouped a header's or footer's fields before the fix, so
  the header half cannot tell the builds apart (there is no footer case for the same reason); the footnote and the
  endnote can.
- **Fields nested in a code.** A field shows its result only; one nested in another's code feeds that code and shows
  nothing, as measured in Word reference PDFs for #1875 (see JSv4/Docxodus#1883). LibreOffice 25.8.7.3 prints the nested result as text and
  evaluates the IF itself (`BurdockLater`), so the two direct captures are ineligible. The reproducers are measured
  against their controls' captures on the `libreoffice-equivalent-controls` track, under the
  `nested-field-result-in-code-v1` proof (`docs/REFERENCE_CONTROLS.md`).
- **Page numbers.** Each heading starts its own page, so each page number is a unique word. The check compares each
  number's top-left corner with LibreOffice's: a leader tab that is too short moves it several points left, while
  1.5pt leaves room for line-pitch differences down the three entries.
- **An entry's own format.** Word (measured in Word reference PDFs for #1878, with a direct `FF0000`; see JSv4/Docxodus#1885) and LibreOffice keep the colour and
  underline an entry's run sets itself and drop what the Hyperlink style gives it. The direct colour is `C00000`
  because the PDF colour check reads ink blended over white channel by channel, and a channel at 255 carries no
  blend. The control has no direct properties, so it has no red to check in the PDF. The `-field` pair also gives
  `BryonyDouble`'s leader tab a direct double underline, which LibreOffice draws under the leader. No check names the
  tab, which holds no word, and Word was not measured for it, so the tab affects only the raster score: a renderer
  that keeps the run's own colour and underline on the entry's text but draws no line across its tab passes every
  check of the case. The sheets show the line.
- **A note reference inside a link.** A renderer that nests the reference's own link inside the outer one writes HTML
  in which a browser's parser closes the outer link at the reference, so `BryonyAfter` is in no link. The export
  serializes the browser's parsed document (`outerHTML`), so the file the benchmark reads already shows that: a
  `marker-attribute` check of the file and the `marker-dom-attribute` check of the browser's document give the same
  verdicts on both builds. The DOM check is used because it also holds for a delivery path that writes a document
  built by API calls, where nested links would survive into the file and read differently there. In both documents a
  space separates the reference from `BryonyAfter`, so the label stays a whole word. No case puts a comment marker in
  a link: these cases hide comments, so the marker is not drawn.
- **A complex field inside a simple field.** The schema allows a complex field in a `w:fldSimple`'s result; it must
  convert as it would in a paragraph. QUOTE is a simple field whose result LibreOffice prints as written. Word was not
  measured for this case. Its cached result (`FennelQuoted` and the linked `FennelLinked`) deliberately differs from
  what the instruction `QUOTE "FennelLiteral"` would compute, so, like the rest of the suite, the case expects the
  cached result to be shown: a renderer that evaluated QUOTE again would print `FennelLiteral` and fail the word
  inventory.

## Measurements

| Case | Kind | LibreOffice 25.8.7.3 | Docxodus `main` `547fc77b` | Docxodus `62e18dd0` (with the fixes) |
| --- | --- | --- | --- | --- |
| `field-link-note-header` | reproducer | calibration 100.00 | PDF pass, raster 92.19; **HTML 1/2**: `VetchNote` is no link | PDF pass, raster 92.19; HTML 2/2 |
| `field-link-note-header-control` | control | calibration 100.00 | PDF pass, raster 92.19; HTML 2/2 | PDF pass, raster 92.19; HTML 2/2 |
| `field-link-endnote` | reproducer | calibration 100.00 | PDF pass, raster 96.07, close; **HTML 0/1**: `VetchEndnote` is no link | PDF pass, raster 96.07, close; HTML 1/1 |
| `field-link-endnote-control` | control | calibration 100.00 | PDF pass, raster 96.07, close; HTML 1/1 | PDF pass, raster 96.07, close; HTML 1/1 |
| `nested-field-code-if` | reproducer | control's capture, calibration 100.00 | **PDF fail** (prints `1BurdockFirst`), raster 93.97 | PDF pass, raster 99.99, close |
| `nested-field-code-if-control` | control | calibration 100.00 | PDF pass, raster 99.99, close | PDF pass, raster 99.99, close |
| `nested-field-code-hyperlink` | reproducer | control's capture, calibration 100.00 | **PDF fail** (prints `https://example.com/burdock-mergedBurdockVisit`), raster 58.06; **HTML 0/1**: no `BurdockVisit` word | PDF pass, raster 99.99, close; HTML 1/1 |
| `nested-field-code-hyperlink-control` | control | calibration 100.00 | PDF pass, raster 99.99, close; HTML 1/1 | PDF pass, raster 99.99, close; HTML 1/1 |
| `field-link-toc-page-number-complex` | reproducer | calibration 100.00 | **PDF fail**: page numbers 9.00, 10.74 and 8.26pt left of the reference's; raster 84.05 | PDF pass, 0.10pt left; raster 87.22 |
| `field-link-toc-page-number-simple` | reproducer | calibration 100.00 | **PDF fail**: the same 9.00, 10.74, 8.26pt; raster 84.05 | PDF pass, 0.10pt left; raster 87.22 |
| `field-link-toc-page-number-element-control` | control | calibration 100.00 | PDF pass, 0.10pt left; raster 87.22 | PDF pass, 0.10pt left; raster 87.22 |
| `toc-entry-own-format` | reproducer | calibration 100.00 | **PDF fail** (no `C00000` ink), raster 91.44; **HTML 4/6**: `BryonyRed` black, `BryonyDouble` no line | PDF pass, raster 93.08; HTML 6/6 |
| `toc-entry-own-format-control` | control | calibration 100.00 | PDF pass, raster 92.84; HTML 6/6 | PDF pass, raster 92.84; HTML 6/6 |
| `toc-entry-own-format-field` | reproducer | calibration 100.00 | **PDF fail** (no `C00000` ink), raster 81.64; **HTML 4/6**: the same | PDF pass, raster 94.23; HTML 6/6 |
| `toc-entry-own-format-field-control` | control | calibration 100.00 | PDF pass, raster 91.29; HTML 6/6 | PDF pass, raster 92.84; HTML 6/6 |
| `link-note-reference-inside` | reproducer | calibration 100.00 | PDF pass, raster 93.17; **HTML 1/2**: `BryonyAfter` outside the link | PDF pass, raster 93.43; HTML 2/2 |
| `link-note-reference-inside-control` | control | calibration 100.00 | PDF pass, raster 93.40; HTML 2/2 | PDF pass, raster 93.40; HTML 2/2 |
| `link-note-reference-inside-field` | reproducer | calibration 100.00 | PDF pass, raster 93.17; **HTML 1/2**: `BryonyAfter` outside the link | PDF pass, raster 93.43; HTML 2/2 |
| `link-note-reference-inside-field-control` | control | calibration 100.00 | PDF pass, raster 93.40; HTML 2/2 | PDF pass, raster 93.40; HTML 2/2 |
| `field-link-inside-simple-field` | reproducer | calibration 100.00 | PDF pass, raster 95.11, close; **HTML 1/2**: `FennelLinked` is no link | PDF pass, raster 95.11, close; HTML 2/2 |
| `field-link-inside-simple-field-control` | control | calibration 100.00 | PDF pass, raster 99.99, close; HTML 2/2 | PDF pass, raster 99.99, close; HTML 2/2 |

- **Every reproducer fails on `main` for its defect and passes with the fixes; every control passes on both.**
- "PDF pass" and "PDF fail" are the mandatory PDF checks: the visible-word inventory, the declared font family, page
  geometry, and each case's assertions (page-number positions; the `C00000` ink). A mandatory failure scores the case 0.
  "Raster" is the worst page's `100 × min(SSIM, ink F1)` against the LibreOffice reference, as `bench run` computes it;
  "close" is SSIM ≥ 0.98 and ink F1 ≥ 0.95 with every mandatory check passing. "HTML" counts the delivered HTML checks.
- **Notes and headers.** The header's `VetchHeader` is a link on both builds: the delivered HTML is paginated, and the
  paginated view already grouped header fields. The footnote's `VetchNote` and the endnote's `VetchEndnote` are plain
  text on `main`.
- **Nested fields.** On `main` the hyperlink case prints the merged address glued to `BurdockVisit`, so there is no
  `BurdockVisit` word to check a link on. The fix prints and links it as the control does.
- **Page numbers.** All three entries sit 0.25pt lower than LibreOffice's in every case and on both builds, a line-metric
  difference; the 1.5pt tolerance leaves 1.25pt of it. The defect moves the numbers 8.3 to 10.7pt across. With the
  fixes the field entries' page numbers sit exactly where the control's do (0.10pt left), and their raster equals the
  control's. No contents case reaches close on either build: Docxodus draws a dot leader as a dotted rule where
  LibreOffice prints dots, as in the `core-v177` cases. The `-field` own-format cases carry the same leader tabs, so
  their raster on `main` is lower again.
- **An entry's own format.** With the fixes the `C00000` ink spans 72.00–122.25pt (the reference's 72.00–123.00) with
  coverage 180.7 against 190.1 pixels, within the 1.5pt and 8% tolerances, in both forms.
- **The note reference.** The raster cannot see this defect, since a link here draws no different ink; the link checks
  decide it. A `marker-attribute` check of the delivered files gives the same verdicts as the DOM check on both builds.
- **The complex field inside a simple field.** `FennelLinked` is plain text on `main`; `FennelQuoted` is no link on
  either build. The reproducer's raster (95.11) is below the control's (99.99) on both builds because LibreOffice draws
  `FennelLinked` blue and underlined (a link's default look) in the reproducer only, while Docxodus draws it in its own
  run formatting, black with no line, in both documents and on both builds. A renderer that draws a field result in
  its own run formatting therefore loses about five raster points on this case; no check that decides it is affected.

All twenty-one LibreOffice references are eligible on the equivalent-control track, and the `libreoffice-reference`
calibration scores 100.00 on each. The direct captures of `nested-field-code-if` (`BurdockWhen BurdockLater`) and
`nested-field-code-hyperlink` (`BurdockMerge https://example.com/burdock-mergedBurdockVisit`) are ineligible, as
designed; those two reproducers are measured against their controls' captures.

The two Docxodus columns are **unscored diagnostics**, not registered candidate scores. On this host the benchmark's
own adapter reports `ENVIRONMENT_INELIGIBLE` (`user_namespaces_unavailable`) for both builds, so the PDFs, the
delivered HTML and the observer's facts were captured with `docs/results/export-reliability/Capture.mjs --html`: the
public export API in a system Chrome 158.0.8127.36, with its sandbox on and strict fonts. Both renderers were built
with `bench build-docxodus` from clean detached worktrees: `main` at `547fc77b2c19c65e53e1a5ff7cfa347fa859d7f1` and the
fixes at `62e18dd015417d679af363dff081e9ad1e771d31`, the head of the fix stack (JSv4/Docxodus#1885's branch), which
holds the fixes for #1876 (JSv4/Docxodus#1882), #1875 (JSv4/Docxodus#1883), #1877 (JSv4/Docxodus#1884) and #1878.
An earlier measurement of the first thirteen cases on the stack's `6b28aaaa` gave the same results. The stack's final
head, `c4d0db606fa3c12768b4a9acee8e81ca2312eae8`, was captured again with `547fc77b`: for all twenty-one cases both
builds delivered HTML byte-identical to the captures above and the same page rasters, so every result here holds for
it; `evidence.json` stays bound to the `62e18dd0` captures. `Compose.py`
decides the HTML checks from the capture's files rather than through `bench.html_artifacts.inspect`, which expects a
response from the benchmark's own adapter (its browser's executable digest), and records how often a static link
check's label is a whole word. `evidence.json` binds the twenty-one-case diagnostic manifest, the reference bundle,
the calibration, both build identities, the captures, every check and page measurement, and the hashes of every PDF,
delivered HTML file, raster and sheet.

## Reproduce

Set `MANIFEST` to a manifest holding only these twenty-one cases, `ENVIRONMENT` to the JSON that
`bench.environment.environment(['Liberation Serif'])` returns, and `RUN` to a scratch directory that holds `MANIFEST`
as `manifest.json`. Then run:

```sh
python3 -m bench build-docxodus --source SOURCE --commit FULL_SHA   # for each build
python3 -m bench reference libreoffice --manifest MANIFEST --out RUN/lo-direct
python3 -m bench reference equivalent-controls --manifest MANIFEST --reference RUN/lo-direct/bundle.json --out RUN/reference
python3 -m bench run --manifest MANIFEST --reference RUN/reference/bundle.json --adapter libreoffice-reference \
  --candidate reference-calibration --out RUN/calibration --gate close
node docs/results/export-reliability/Capture.mjs SOURCE MANIFEST RUN/capture-main ENVIRONMENT --html
python3 docs/results/export-reliability/Inspect.py MANIFEST RUN/capture-main/capture.json
python3 docs/results/link-field-gaps/Compose.py RUN
```

Before composing, repeat the capture and inspection for `RUN/capture-fix`, and copy each source's
`.docx-bench-build.json` to `RUN/main-docx-bench-build.json` and `RUN/fix-docx-bench-build.json`.
