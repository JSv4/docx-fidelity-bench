# Link and field gaps in the HTML converter (Docxodus #1875, #1876, #1877, #1878, #1880)

`core-v180` adds fifteen cases for five defects in Docxodus's DOCX-to-HTML converter, which also feeds its PDF
export. Each reproducer has a control that differs from it only in the defect's trigger.

| Case | What it holds | Its control | What decides it |
| --- | --- | --- | --- |
| `link-script-target` ([#1880](https://github.com/JSv4/Docxodus/issues/1880), fix [#1881](https://github.com/JSv4/Docxodus/pull/1881)) | nine Nettle links: a `w:hyperlink`, a complex HYPERLINK field and a simple one, each to `javascript:void(0)`, `vbscript:void(0)` and `data:text/plain,inert` | `-control`: the same links to `https://example.com/` addresses | `marker-dom-attribute`: no `href` around each label (the control: its address) |
| `field-link-note-header` ([#1876](https://github.com/JSv4/Docxodus/issues/1876), fix [#1882](https://github.com/JSv4/Docxodus/pull/1882)) | a complex `HYPERLINK \l "VetchMark"` field in a footnote (`VetchNote`) and in the header (`VetchHeader`) | `-control`: both as `w:hyperlink w:anchor` | `marker-attribute`: each label's `href` is `#VetchMark` |
| `nested-field-code-if` ([#1875](https://github.com/JSv4/Docxodus/issues/1875), fix [#1883](https://github.com/JSv4/Docxodus/pull/1883)) | `{ IF { PAGE } > 1 "BurdockLater" "BurdockFirst" }`, the PAGE's cached result `1` | `-control`: `{ IF 1 > 1 … }` | the visible-word inventory: `BurdockFirst` alone |
| `nested-field-code-hyperlink` (#1875) | `{ HYPERLINK "{ MERGEFIELD BurdockUrl }" }`, the MERGEFIELD's cached result `https://example.com/burdock-merged`, the result `BurdockVisit` | `-control`: `{ HYPERLINK "https://example.com/burdock-merged" }` | the inventory (`BurdockVisit` alone) and `marker-attribute`: its `href` is the merged address |
| `field-link-toc-page-number-complex`, `-simple` ([#1877](https://github.com/JSv4/Docxodus/issues/1877), fix [#1884](https://github.com/JSv4/Docxodus/pull/1884)) | three Campion contents entries written as complex or simple HYPERLINK fields, each with its right dot-leader tab and a PAGEREF field; the headings start pages 2, 3 and 4 | `field-link-toc-page-number-element-control`: the entries as `w:hyperlink w:anchor` | `marker-reference-position` on the page numbers `2`, `3`, `4`, within 1.5pt of LibreOffice's |
| `toc-entry-own-format` ([#1878](https://github.com/JSv4/Docxodus/issues/1878), fix [#1885](https://github.com/JSv4/Docxodus/pull/1885)) | three Bryony entries (`w:hyperlink`): `BryonyRed` in the Hyperlink style with a direct `C00000`, `BryonyDouble` with a direct double underline, `BryonyPlain` with the style only | `-control`: no direct properties | computed `color` and painted `text-decoration-line` per entry; the reproducer's `C00000` ink in the PDF |
| `link-note-reference-inside` (#1878) | a `w:hyperlink` holding `BryonyBefore`, a footnote reference and `BryonyAfter` | `-control`: the reference after the link | `marker-dom-attribute`: both labels inside the link in the browser's document |

## Why each case is built this way

- **Script targets.** A target a browser would run as script must not reach the delivered HTML's `href`; the label
  must stay readable. The check reads the `href` from the document the browser built, and `equals: null` requires that
  no element around the label carries one. The link audit admits exactly these three inert targets, and only as
  main-document relationships; the benchmark never follows them.
- **Notes and headers.** The links point at a body bookmark, so no relationship lives outside the main document.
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
  blend. The control has no direct properties, so it has no red to check in the PDF.
- **A note reference inside a link.** A renderer that nests the reference's own link inside the outer one has the
  HTML parser close the outer link at the reference. A check of the HTML as written would still find the outer
  `href` around `BryonyAfter`; the DOM check does not. In both documents a space separates the reference from
  `BryonyAfter`, so the label stays a whole word.

## Measurements

Pending: the Docxodus fixes (JSv4/Docxodus pull requests 1881 to 1885) are open and the measured fix commit is not final yet. All fifteen LibreOffice references are eligible on the
equivalent-control track, and the `libreoffice-reference` calibration scores 100.00 on each; the direct captures of
`nested-field-code-if` (`BurdockWhen BurdockLater`) and `nested-field-code-hyperlink`
(`BurdockMerge https://example.com/burdock-mergedBurdockVisit`) are ineligible, as designed.

## Reproduce

Set `MANIFEST` to a manifest holding only these fifteen cases, `ENVIRONMENT` to the JSON that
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
