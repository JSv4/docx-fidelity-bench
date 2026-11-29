# Renderer adapter protocol

Protocol version 1 uses one JSON request on stdin and one JSON response on stdout. The runner invokes an explicit command vector without a shell. Fixture records cannot select executable commands. Add adapter selection in `bench/__main__.py`; metrics and fixture IDs stay unchanged.

The request contains `protocol`, absolute `input` and `output` paths, `inputSha256`, a production `report` destination, an explicit `profile` (`review`, `comments`, optional `markupPresentation`, `commentColumnPlacement` and `markupVisibility`), `fontDirectories`, exact `candidate` identity, and `timeoutMs`. `markupPresentation: "word"` selects Word-style tracked-change appearance for a markup review profile; omitting it retains the renderer default. `commentColumnPlacement` accepts `margin` or `balloons`. `markupVisibility` is a closed object with optional boolean `formatting`, `insertionsAndDeletions` and `comments` fields; omitted values retain the renderer defaults. The production report must record the same placement and canonical false-only visibility policy. The input is immutable. Output paths are new and must not be overwritten. The renderer must use the declared fonts and view.

An `ok` response contains `protocol: 1`, `status: "ok"`, `pdfSha256`, and `renderer` identity. Candidate PDF bytes must exist at the requested path and match the digest. Include candidate source/build identity and runtime identity. The Docxodus adapter retains a complete production report and source-bound build record.

A known conversion or unsupported-feature failure returns `status: "failed"` and structured `error`; the case scores zero. An unavailable host, unverifiable build, or unsuitable capture environment returns `status: "unmeasured"` and the reason; complete coverage is blocked. The runner independently reads the produced PDF and scores it. Internal layout metadata cannot substitute for that evidence.

`bench build-docxodus` builds only production WASM/TypeScript and public export assets, then writes `.docx-bench-build.json` in the separately provisioned renderer checkout. The adapter checks source commit/tree, clean tracked files, Node version, module path, build recipe, lockfiles, and build artifact hashes. It checks the supported sandboxed export runtime and configured fonts. It does not run renderer test suites or import their fixtures.

## Redline adapters

PDF cases may declare `preparation: {operation: "build" | "compare", inputs: [{path, sha256}, ...]}`.
`build` takes at least two sources; `compare` takes exactly two, original then revised, and uses
the existing public `DocxCompare.Compare` adapter. The declared review profile resolves the resulting
redline during production export, so both final and original views can be measured.
Their ordinary `input` is an independently authored expected document used for reference capture;
it is never substituted for a candidate build. The harness invokes the existing native adapter's
`build` operation, verifies its source-bound build and source digests, retains `candidate.docx`,
then renders those bytes through the public WASM/PDF path with the remaining conversion deadline.
The operation uses `DocumentBuilder.BuildDocument` with `KeepSections=false` for every source.
The harness independently checks that the built package has unique style IDs; a duplicate is a
measured preparation failure, even if a PDF renderer would tolerate the invalid package.
Set `DOCXODUS_OPERATION_BUILD` to a directory produced by `bench redline build-docxodus` at the
same candidate commit. Missing operation support is unmeasured. `libreoffice-reference` calibrates
the authored composite's PDF only; it does not attest the document-building operation.
Preparation source packages follow the same generation, rights, digest and external-resource
checks as ordinary PDF inputs. Build identity and the produced package digest accompany each result.

The redline track uses its own protocol version 1. The request carries `protocol`, `operation` (`compare`, `consolidate`, `reject` or `accept`), `inputs` (absolute `path`, `sha256` and, for consolidation reviewers, `author`), a new `output` path and fixed `settings` (`author`, `date`). An `ok` response carries `status`, `outputSha256` and `engine` identity; `failed` and `unmeasured` carry a structured `error` with the phase that failed. The harness re-verifies the output digest and the unchanged inputs. `adapters/docxodus-redline` is the Docxodus implementation; it is compiled from a clean, exact-commit checkout by `bench redline build-docxodus`, and the harness checks that build record, not the adapter, before each case. See [the redline scoring contract](REDLINE.md).

## Optional delivered HTML evidence

A case can declare version 1 `htmlAssertions` of type `marker-attribute`, with a unique literal
`marker`, an `attribute` name and its exact expected `equals` value. The runner then supplies new
`htmlOutput` and `htmlReport` destinations alongside the PDF destinations. These paths are selected
by the harness, never by a fixture. The Docxodus adapter calls the public standalone HTML API,
requires the same verified pinned runtime as the PDF, shares the request conversion deadline, retains its production report, and returns
`htmlArtifact: { status: "ok", sha256: "…" }`. An unavailable API, failed delivery or unverified
runtime returns `htmlArtifact: { status: "unmeasured", error: "…" }` while retaining the measured PDF.
It never converts a missing HTML observation into a PDF score of zero or a feature pass.

The harness verifies the delivered file's digest and reads its actual markup independently of
renderer diagnostics. It checks the nearest attribute across all inline fragments of one unique
marker, decodes entities, preserves the browser's first duplicate attribute, and excludes head,
script, style, template and explicitly hidden content. Attribute assertions check attributes rather than computed CSS. PDF reference eligibility and reference-engine calibration stay PDF-only.

A `marker-readable` version 1 assertion declares a unique final `marker` and the complete ordered
`tokens` of its authored paragraph. The runner supplies `htmlAssertions` and a new
`htmlObservations` destination. An optional full `htmlProfile` replaces the PDF profile for the HTML
conversion, including any omitted markup-presentation setting; both profiles are bound to the run
contract. For example, a hidden-comments PDF can have a margin-comments HTML companion.

The original observer in `bench/html_browser.mjs` opens the delivered bytes in a separate browser
context with a 1280×1024 viewport, scripts disabled, offline mode and screen media. It uses the same
verified browser executable as the production renderer, with the process sandbox enabled. It records
visible text, nearest-block text, marker ranges, ancestor clipping rectangles and overflow modes before
and after scrolling only `auto`/`scroll` ports. It also scrolls the browser viewport. It never scrolls a
`hidden`/`clip` port to manufacture access. All observation work shares the original conversion deadline.

The adapter writes raw observations, their HTML/source/executable identities and the fixed policy to
`htmlObservations`, then returns its digest as `htmlArtifact.browserFactsSha256`. The Python inspector
verifies those identities and independently derives the result from the raw facts. Passing requires an
intact ordered paragraph, one positive-sized tail range, and full containment in the final viewport and
every clipping ancestor. Content initially clipped by a non-scrollable ancestor fails. Missing evidence
is unmeasured. This checks the declared paragraph and tail access; it is not a general per-word pixel,
paint-occlusion or interactive-application fidelity test.


Version 1 `review-display` declares a unique `marker` and exact nonnegative counts in
`expected` for `formatBalloons`, `commentBalloons`, `insertions`, `deletions`, `areas` and
`layers`, a nonempty `requiredTokens` count map, and a `forbiddenTokens` list (which may
be empty). The latter are checked against the observer’s visible document text, so missing
comment text and plain-text leaks cannot pass through correct element counts alone.
The independent browser observer counts delivered balloon labels, revision
elements and markup containers. Python replays the counts and requires the marker to
remain accessible under the same clipping rules. These are structural observations;
paired companion-PDF token/paint checks verify printed source content. They do not claim
Word balloon geometry or general paint-occlusion coverage.

Version 1 `marker-computed-style` declares a unique `marker`, a `property` and its exact value in
`equals`, written as the browser serializes it:

- `font-size`: a pixel value, such as `"13.6px"`;
- `color`: an opaque `rgb(R, G, B)` value with a single space after each comma, such as `"rgb(5, 99, 193)"`;
- `text-decoration-line`: `"none"`, or the decoration lines painted on the marker's text, in the order
  `underline overline line-through`, such as `"underline"`.

Other properties and malformed values are rejected. The same independent browser observer records
`computedStyle`, mapping the property to its value for every visible text-node fragment covered by the
marker, read from the fragment's parent element:

- `font-size` is its computed value.
- `color` is the colour the text is drawn in: the computed `color` of HTML and MathML text (and of text
  placed directly in a `<foreignObject>`, which is laid out as HTML) and the computed `fill` of SVG text. A colour the browser writes in another notation, such as `oklch()`, `lab()` or
  `color(srgb …)`, is drawn on a canvas and reported as the `rgb(R, G, B)` it paints, or `rgba(…)` when
  it is not opaque. A paint that is not a colour, such as an SVG gradient, is reported unchanged, so it
  cannot match.
- `text-decoration-line` is not inherited: an ancestor's line, such as a link's default underline, is
  drawn through an inline child whose own computed value is `none`. So the observer reports the union of
  the lines of the parent element and of every ancestor whose decoration reaches the text. In HTML it
  stops at the first inline block, inline table, inline flex or grid box, `-webkit-inline-box`, float, or
  absolutely or fixed positioned box, which an outer decoration does not enter. No HTML ancestor
  decorates the text inside an `<svg>` or `<math>` placed in HTML, while every element between that
  outermost `<svg>` or `<math>` and the text does: the root itself, a nested `<svg>`, and HTML inside a
  `<foreignObject>`. So the observer stops at that outermost root. An element with `display: contents`
  adds no line, nor does a `blink` line, which is never drawn, or a line whose `text-decoration-color` is
  fully transparent, except in SVG, which draws its lines with the fill.

Python requires every value to match, in addition to a positive range fully contained in the final
viewport and each clipping ancestor. A missing observation is unmeasured; an observed mismatch or clipped
marker is a measured failure. This does not claim to inspect every character's font across the whole
document or to measure paint occlusion. A colour check reads the computed colour or fill, not the pixels:
a paint override such as `-webkit-text-fill-color`, a `::first-line` rule, opacity, `fill-opacity`, an SVG
`stroke` drawn around the glyphs, or a filter is outside it. A
decoration check names the lines, not their colour, style or thickness; a line drawn some other way, such
as a border, and lines a `::first-line` rule draws are outside it. The source-bound observer, browser
policy and artifact identities are unchanged. `tests/test-link-style-browser.mjs` checks these rules
against what Chrome paints; it needs a browser, so it runs locally, and CI replays its committed
observations (`tests/link-style-observations.json`), which are bound to the observer's source digest.

Version 1 `marker-dom-attribute` declares a unique `marker`, an `attribute` (a lower-case attribute name)
and `equals`: the exact value, or `null`. The independent browser observer records `attribute`, the value
of that attribute on the nearest element around each visible fragment of the marker that carries it
(`Element.closest`), read from the document the browser built after parsing the delivered HTML, or `null`
when no element around the fragment carries it. Python requires every fragment's value to equal `equals`,
so `null` means no element around the marker carries the attribute, and the marker to pass the readable
geometry policy. An empty attribute value is a value, not `null`. The element's tag does not matter. Unlike
`marker-attribute`, which reads the HTML file as written, this check sees what the browser's parser makes
of it: when a file nests one link inside another, the parser closes the outer link at the inner one, and
text after it is in no link. A file serialized from a browser's parsed document (as the Docxodus export's
is) already shows that, and the two checks agree on it; they differ for a file written from a document
built by API calls. A missing observation is unmeasured; a mismatch is a measured failure.

Version 1 `marker-block-width` declares a unique `marker`, a different unique `reference` marker and a
`tolerancePx` greater than 0 and at most 2. The observer records `blockWidth`, the content-box width
(border box less padding and borders) of the marker's nearest block, and `reference` with the reference
marker's match count and block width. Python requires both markers to be unique, the marker to pass
the readable-geometry policy, and the two widths to differ by no more than the tolerance. Missing or
inconsistent width facts are unmeasured; a narrower or wider block is a measured failure.

Version 1 `math-expression` declares one formula's `display` (`inline` or `block`) and ordered
`tree`, such as `["mfrac", ["mn", "27.5"], ["mn", "9"]]`. Its `marker` labels the observation;
the observer counts every `math` element and requires exactly one. The offline browser checks
MathML namespaces recursively and records structure, computed display, subtree visibility and a positive box.
Single-child `mrow` grouping is transparent; token strings and operand order are exact.
These source-default fractions require an absent `linethickness` attribute; a suppressed bar cannot pass.
Swapped fraction/root operands, flattened structures, unknown elements and duplicate formulas fail.
These are structural checks, not native typography or general paint-occlusion measurements.

An HTML profile may additionally declare nonempty, well-formed Unicode `additionalCss`.
The Docxodus adapter forwards it only for the HTML conversion; it never alters the PDF profile.
The full stylesheet is bound through the declared HTML profile and artifact identity. Export
versions that reject this option yield an unmeasured HTML result. For serializer regression
experiments, record explicitly when the baseline enables the API while retaining the unfixed
core serializer; do not attribute an unknown-option failure to CSS rendering.

PDF preparation also accepts `compare` with exactly two inputs and `consolidate` with a base followed
by reviewer inputs. The native adapter assigns omitted reviewer names as `Reviewer1`, `Reviewer2`, etc.
Both use the same source-bound operation build and immutable input checks as `build`.

The redline adapter also accepts `replace-text` with one source input and
`settings.paragraphRewrite = {"version":1,"paragraphIndex":0,"markdown":"..."}`.
It invokes public untracked `DocxSession.ReplaceText` and saves its actual output. A failed edit
is a measured operation failure; the adapter does not copy or synthesize control metadata.
The benchmark independently requires no pending revisions and the declared native control trees.

The `reference libreoffice` and `reference equivalent-controls` commands accept `--manifest`,
using the same complete input/rights/digest validation as `run --manifest`. The rendering workflow
keeps both complete tracks by default; `track=pdf` or `track=redline` selects one. Its optional
`cases` input is a JSON array of PDF case ids. The entire registry is validated before selection;
unknown, duplicate, empty and malformed selections are rejected. Selected cases retain their
full declarations and get a distinct diagnostic identity. Reference reuse still requires exact
suite, input, font/environment and calibration equivalence. No score threshold or conversion
deadline changes with a selection.

## Companion PDF completeness

A PDF-track case may declare `pdfCompanion: {profile, requiredTokens, pageSizePt}`. The runner invokes
the same production adapter again with that profile, writing `companion.pdf` and
`companion-production.json`. This uses the existing request protocol and verifies the
same renderer identity, source digest, actual report profile, runtime and output digest. It does not reuse the first PDF or infer
printed content from HTML.

Poppler extracts the companion through its CropBox. Each declared token (authored source text or an explicitly expected review label) must
appear exactly its authored number of times and have positive bounds wholly within
the page. The same PDF is rasterized at 96 DPI; each source-word rectangle must contain
dark foreground paint (every RGB channel below 160), so pale comment/highlight
backgrounds cannot substitute for the authored black/gray source text. This detects blank, invisible and
white- or yellow-covered text; it is a bounded paint-presence check, not OCR or glyph-shape matching.
`forbiddenTokens` optionally lists unique source tokens that must be absent, disjoint from
`requiredTokens`. This prevents hidden deletions or comments from passing as permitted extra
renderer labels. `exactInventory: true` also rejects any extra token; the hidden-comment control uses it. Every page must retain the declared paper geometry, which registry validation checks against every authored section. Extra renderer-generated author, date and navigation labels are allowed.
A refusal or missing/duplicated/off-page source word fails mandatory checks and makes
the case score zero. Conversion, missing-artifact, inspection and binding failures also fail these mandatory checks.
The declaration and inspector identity are bound into the measurement contract.

The primary PDF still supplies the visual comparison and its complete token inventory.
For the complete-comment cases that primary profile hides comments, while the companion
prints them in the margin (except the explicit hidden-profile control). This tests static
PDF completeness without claiming Word or LibreOffice comment-layout parity. Native
reference-engine calibrations omit the companion checks, as they omit delivered HTML
checks, and cannot attest candidate-specific print profiles.
