# Enter over a word selected within a paragraph (Docxodus #2004)

Runs of the whole editor diagnostic, `editor-ui-v7`, which adds one pair for
[JSv4/Docxodus#2004](https://github.com/JSv4/Docxodus/issues/2004) ([contract](../../editor/README.md)), on Docxodus `main`
`eb32fa82` (before the fix) and `87fdf024` (with the unmerged fix,
[JSv4/Docxodus#2036](https://github.com/JSv4/Docxodus/pull/2036)), in Chromium 143.0.7499.4. No Word output was captured. The fixed build
is stacked on the fix for #2033, which does not touch the editor.

| Case | Kind | `eb32fa82` (before) | `87fdf024` (fixed) |
| --- | --- | --- | --- |
| `enter-over-word` | reproducer | fails: the paragraph splits, and `X` comes before the word, which is still there | passes |
| `enter-over-word-control` | control | passes | passes |

The seventy earlier cases pass on both builds.

`Compose.py` drew the sheets and wrote `evidence.json` from the two run folders.
