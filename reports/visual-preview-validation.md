# Saved-narration visual preview validation

Completed 13 December 2026. This is a **76.33-second, 1080p review cut** of the first three accepted scenes, not a new full-length export.

[Download the final comparison package](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/49104955406/artifacts/16672319743). Open `review.mp4`; `before.mp4` contains the preceding cut.

## What changed

The final refinement made five replacement decisions across four original shot positions. Thirteen of the seventeen original shot positions kept their source asset and start point. All seventeen cut boundaries and frame counts were retained.

The first repair replaced a rendered-looking writing scene, an American Western painting used as geographic context, and a tiny portrait inside a full book page. Its own next review caught a rendered-looking replacement and the other rendered throne scene. The second repair replaced both with whole historical photographs. These choices came from generic model decisions against the saved library; no country, person, artist, source ID or scene order was added to production logic.

The completed final review assessed seventeen finished-shot midpoint frames and returned zero further notes. Direct inspection of all seventeen midpoint frames confirmed removal of the rendered scenes and American painting. **A midpoint review is not proof of historical identity, complete motion quality or viewer retention.** Broad contextual footage, some scenic passages and original archive marks remain.

## Controlled comparison

Every row below uses the same opening narration and the same 76.33-second span.

| Cut | Shot entries | Visual families | Source-video file time | Unique sources |
| --- | ---: | ---: | ---: | ---: |
| Original accepted opening | 18 | 18 | 87.20% | 12 |
| First visual preview | 20 | 16 | 66.29% | 13 |
| Second visual preview | 18 | 18 | 57.03% | 17 |
| Third visual preview | 17 | 15 | 62.62% | 14 |
| Targeted final preview | 17 | 14 | 57.55% | 13 |

Source-video time includes whatever appears inside a video file. It is not a measurement of authentic camera action. The final file percentage is lower than the original opening because some weaker video inserts were replaced with useful still anchors; no claim of increased footage quantity or measured retention is made.

## Audio and technical evidence

- Accepted script and all twenty-one narration recordings remained unchanged; no new writing, TTS, searches or source-clip inspections ran.
- The original encoded AAC soundtrack was copied through both repair renders. Its before/after packet hash is `SHA256=03dbe3cf606dcf1e2f594c73f78daf2f1a9c3398dca00f7246e1054ebd157b30`.
- The sampled listening assessment was reused because the encoded audio packets matched. No new listening request was spent on identical audio.
- H.264, 1920 × 1080, 30 fps; stereo AAC at 48 kHz; duration 76.333 seconds.
- Final loudness −16.05 LUFS, true peak −2.68 dBFS; no detected black intervals; technical checks passed.
- Whole source frames, subtle portrait side fill, date-only added text and no artificial image animation.

## Models and limits

The targeted run requested Gemini 3.6 Flash, which was temporarily unavailable. Gemini 3.5 Flash Lite completed three finished-frame reviews and two bounded repair-choice calls. Five successful responses reported 27,532 prompt tokens and 633 output tokens in total; these counts exclude failed provider attempts. Existing minimum 65-second spacing and free-model routing stayed in place. The optional preview repair has a twelve-minute budget and preserves its last complete output on interruption.

## Reusable implementation

- `reuse_accepted_narration` bypasses writing, source discovery and TTS for the same saved story.
- `refine_saved_preview` restores the finished preview and replaces only flagged current-cut shots.
- Source exposure is shared across excerpts; old-cut repeat references are not treated as current pixel evidence.
- Targeted repairs keep unaffected cuts and timings fixed, choose unused source windows and preserve encoded audio.
- Full-video finishing now uses the same targeted repair method, with its existing fifty-five-minute optional budget. The full-length video has not been rerendered in this validation.

All 459 tests passed before the live targeted preview. The final integration is checked again in CI. The package includes `preview-refinement.json`, `preview-picture-review.json`, `picture-only-audio.json`, `accepted-inputs.json`, `quality.json` and finished-shot contact sheets.
