# Adwa production refinement — 4 December 2026

The final film uses an original 1,211-word story, Orus / Gemini 3.8 Flash TTS, complete source frames, discreet dates and real images and footage. It runs **8:14**. There is no artificial image motion or manual script-approval gate.

| Export | Length | Source-video seconds | Source-video share | Editorial result |
| --- | --- | ---: | ---: | --- |
| [Baseline](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47291616757) | 7:52 | 133.1 | 28.2% | Playable; recurring artwork, maps and memorials; Charon |
| [Opening comparison](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47345693211) | 2:32 | 92.6 | 60.8% | Rejected as final: large stock overlays and an overused short tank excerpt |
| [First full rewrite](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47372858579) | 8:14 | 70.9 | 14.4% | Rejected: malformed batch 11 discarded ten completed model batches and triggered a repetitive local edit |
| [Recovered model plan](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47388733449) | 8:14 | 294.2 | 59.5% | Rejected: more motion but distracting source overlays and weak inserts remained |
| [Overlay cleanup](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47392593842) | 8:14 | 225.0 | 45.5% | Rejected: exhausted-clip fallback injected unused keyword matches, including pottery and a modern party logo |
| [First directed cut](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47397309981) | 8:14 | 192.1 | 38.9% | Reviewed: overscheduled 4.5-second legacy clip created adjacent fallback duplicates; assignments corrected in final polish |
| [Final polished film](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47401412195) | 8:14 | 188.1 | 38.0% | Accepted: all 117 shot midpoints reviewed; oversized preview marks and stray fallback graphics removed |

The final [download](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47403822556/artifacts/15879610738) contains `final.mp4`, the thumbnail, title, description, captions, source records and production reports.

## What changed

The story opens inside the separated night march, then explains the disputed treaty, arms, political coalition, Amba Alagi, the water pressure at Mekelle and both armies' supply problems. It returns to the march and battle, then follows prisoners, the fall of Crispi and the peace settlement. Its ending pays off the opening conflict: “Italy had wanted Ethiopia to ask permission. After Adwa, Italy had to ask for peace.”

The accepted script has 111 Hook words, 293 Roots words, 305 Catalyst words, 294 Turning Point words and 208 Aftermath words. Orus narrates all 493.09 seconds at 147.4 words per minute, without time stretching or mixed providers. The same accepted voice master was reused for the picture refinements.

Research expanded to 400 YouTube queries, 1,030 unique candidates and 58 acquired YouTube excerpts, compared with eight in the baseline. Expanded direct archive searches considered 52 candidates and completed 11 additional first source reviews. The saved research contains 167 deduplicated excerpts totaling 4,055 seconds; the media catalogue also retains two older Commons video entries. These are supply figures, rather than the amount used in the film.

The final film contains 117 edited shots and 47 distinct selected asset IDs. Its most-used still occupies 21.0 seconds, compared with 34.8 seconds in the baseline. Broader military and political footage provides illustrative context. Some archival sources require side fill and retain small original newsreel marks.

A malformed response now receives a bounded native structured-output retry. Completed planning batches persist across failures and resumes. A render-only retry can reuse the exact byte-verified media catalogue in its original order, avoiding repeated sourcing and preserving cached model choices.

When a short video runs out, edits preserving a picture plan prefer already-chosen pictures over unused keyword matches. A deliberately selected source graphic retains its still-frame option. The final cue budget has no overscheduled video assets; the 4.5-second legacy clip is not assigned repeatedly. Broader library alternatives remain available. An optional `scene_asset_orders` mapping permits explicit director choices; the final Adwa edit uses this control across all 24 scenes.

## Verification

[CI](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47403822564) passed **325 tests**, including actual FFmpeg composition and export, broad source acceptance, ranking, complete narration fallback, response recovery, interrupted-plan reuse and the exhausted-clip picture regressions. The production run also passed its pre-provider test suite.

The final file is 1920×1080, 30 fps H.264 / AAC. Speech completeness and timing checks pass, no black intervals were detected, and final audio measures -16.05 LUFS / -2.65 dBTP. All 117 actual exported shot midpoint frames and the thumbnail were reviewed. Gemini assessed the actual encoded opening, middle and ending soundtrack excerpts: 8/10 naturalness, 9/10 clarity and 8/10 rhythm.

The audio observations are sampled automated assessments. The opening preview covers a shorter, different script segment than the full films. Footage share measures source-video exposure and does not establish continuous movement, viewer retention or audience preference. Still-image foreground fill averages 64.5%, compared with 72.6% in the baseline. The complete portraits and historical pages require side fill; native widescreen image supply remains a limitation.

Download transport code was unchanged in this refinement. No licence screening, exact-year/place/person/sentence eligibility gate, second editorial inspection of downloaded source clips, paid fallback or YouTube publication was introduced.

The delivered bundle restores the complete Gemini-written description introduction, prefixes the script’s opening hook and clarifies the chapter labels. Its encoded video and audio are unchanged from the reviewed render. Video SHA-256: `102dd0547f7c251fb6ef6c5e4fb159ea501c0acd959a8f7e1682109abea197d8`.
