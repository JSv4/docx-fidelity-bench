# The first of two equal words deleted (Docxodus #2037)

Runs of the whole editor diagnostic, `editor-ui-v8`, which adds one pair for
[JSv4/Docxodus#2037](https://github.com/JSv4/Docxodus/issues/2037) ([contract](../../editor/README.md)), on Docxodus `main`
`fa616acd` (before the fix) and `79fb073b` (with the unmerged fix,
[JSv4/Docxodus#2038](https://github.com/JSv4/Docxodus/pull/2038)), in Chromium 143.0.7499.4. No Word output was captured.

| Case | Kind | `fa616acd` (before) | `79fb073b` (fixed) |
| --- | --- | --- | --- |
| `delete-first-equal-word` | reproducer | fails: the bold word, which was the one deleted, is still there | passes |
| `delete-first-equal-word-control` | control | passes | passes |

The seventy-two earlier cases pass on both builds.

`Compose.py` drew the sheets and wrote `evidence.json` from the two run folders.
