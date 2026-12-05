# Checker audit (blind, 24 views)

Sample: 24 views from the pilot model designs (`results/design_pilot`), seed 7, 12 the checker flagged for a
layout/runtime problem and 12 it passed. Screenshots were labelled by eye from contact sheets that showed only a
view number, before the checker's verdict was revealed. Labels are in `labels.json`.

Raw agreement on "is there a problem in this view": 17 of 24 (6 both flag, 11 both pass, 6 checker only, 1 me only).

Adjudicating the 7 disagreements against the stored evidence:

| View | Checker said | Me | Verdict |
|---|---|---|---|
| 5, 6, 10 | low-contrast (4.34-4.44:1; one 2.56:1), text 10.5px | fine | Checker right by its stated rule (WCAG AA 4.5:1, 11px floor); not visible at review scale. Most margins are tiny. |
| 12, 14 | broken-value-shown, script-error | fine | Checker right: the page prints literal `\n` text and throws on load. I missed it on the phone shot. |
| 23 | script-error | fine | Checker right; the error is real but invisible (the table still renders). Runtime rule, not a visual one. |
| 1 (part) | text-cut-off on `caption.sr-only` | n/a | **Checker wrong**: a screen-reader-only caption is clipped on purpose. Fixed by skipping visually-hidden elements. |
| 21 | nothing | amount and date columns hidden | **Checker missed it**: the table scrolls sideways inside its own box, so the page doesn't scroll and no text is clipped, but the money columns are off screen on tablet until you swipe. Not covered by any rule yet. |

Environment finding: the grader machine had no CJK font, so Chinese and Japanese names rendered as boxes (views 7, 19).
Box glyphs are full-width like real CJK glyphs, so widths are close, but results are re-graded after installing
`fonts-noto-cjk`.

So, per rule: one false-alarm pattern (screen-reader-only text) and one blind spot (columns hidden behind an inner
scroll). Small sample, one labeller; this is a spot check, not a validated accuracy figure.
