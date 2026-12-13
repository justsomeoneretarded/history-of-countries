# Generic footage-search validation: Stalin and Menelik II

The latest Menelik narration/date-text export is [9:02 with the original picture sequence retained](narration-reference-validation.md). The measurements below document the earlier visual-search comparison; its 8:16 cut remains the baseline for those source/edit comparisons.

The title-and-brief runner accepts countries, battles, people and companies. The search and editing fixes are generic: there are no ruler, country, famine or battle query tables, hand-picked episode source IDs, or manual asset orders in these validation runs.

## Visual-comparison exports

| Topic | Duration | Source-video time | Download |
| --- | --- | --- | --- |
| Menelik II | 8:16 | 84.155% — 417.8 seconds | [Video, thumbnail and upload files](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47850899892/artifacts/16080059181) |
| Stalin | 8:03 | 90.099% — 435.6 seconds | [Video, thumbnail and upload files](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47802484779/artifacts/16057532682) |

Both exports passed the encoded-media checks at 1920×1080, 30 fps, H.264 video and stereo AAC audio. Complete source frames are preserved; added text is limited to dates. No image animation, artificial pans or zooms, or narration time stretching is used. A 1.2-second ending hold is intentional.

Menelik's [production](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47850899892) completed successfully. All 133 shot midpoint frames and its thumbnail were inspected. The final export has 131 physical shots, 82 visual families, no subsecond physical inserts or detected final black gaps, and audio at −16.04 LUFS / −2.75 dBTP. Its sampled AAC report scored 8/10 naturalness, 9/10 clarity and 8/10 rhythm, with no listed issues. These are sampled automated observations.

Stalin's complete MP4 and technical reports passed at −16.05 LUFS / −2.69 dBTP, with 119 physical shots, 51 visual families and no subsecond inserts or detected black gaps. All 123 timeline midpoint frames and its thumbnail were inspected. The old production job nevertheless ended in failure when optional final review exceeded its 60-minute cap after rendering. The internal deadline and transactional export fix now protect later runs. Its sampled AAC review noted a slightly theatrical cadence; a later independent picture review was unassessed because free models were unavailable.

Menelik's general Gemini picture review was also unassessed in both passes. The local appearance comparison did run: 111 video frames and 10 notes before the picture revision, then 115 frames and zero notes. Zero local notes is not a clean Gemini review or proof that all footage is photographic. Direct inspection still found some photorealistic rendered-looking source scenes, original archive marks and occasional broad contextual footage. All sources remain usable; the observations only affect comparative selection.

## Actual searches and source acquisition

| Measurement | Stalin | Menelik II broader research |
| --- | --- | --- |
| Research run | [47696206302](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47696206302) | [47743443624](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47743443624) |
| Query/result sets | 334 | 237: 157 cached and 80 new network searches |
| Result rows / unique candidates | 6,588 / 3,981 | 4,605 / 2,527 |
| Candidate metadata records | 1,200 | 1,200 |
| Retained YouTube excerpts | 65 | 202 |
| Retained direct-archive excerpts | 36 | 118 |
| Retained source seconds | 3,758.20 | 4,647.32 |

The exact queries are in [Stalin's query list](stalin-actual-youtube-queries.txt) and [Menelik's query list](menelik-actual-youtube-queries.txt). Examples actually searched include “Soviet collective farm”, “Leon Trotsky speech”, “Stalin funeral procession”, “Menelik II”, “Empress Taytu Betul”, “Treaty of Wuchale”, “Battle of Adwa” and “Ethiopian army encampment”. These terms came from each story; they are not hardcoded production templates.

The planner requests many short, findable searches, usually 2–5 words and never more than seven. It retains genuine aliases and useful event/year combinations, deduplicates reordered or suffix-only variants, and shares relevant queries across scenes. Ambiguous names receive a short identifying subject or place. Related people, activities and events precede landscape or travel footage. For periods before camera recording, later related footage remains useful. Current v3 rules remove redundant century/year wording and add date-free activity variants.

Menelik's acquired library used v2. Later v3 query changes passed generic tests; these final saved-source renders do not claim another live v3 research run. Stalin's first-source review started 54 candidates and completed 23; 30 failures involved preview acquisition. Broader Menelik research started 21 YouTube reviews and completed 19, including eight cached observations. One preview download and one temporary provider failure remained. Sixteen direct-source reviews supplied the 118 archive excerpts.

Resource defaults allow up to 400 distinct queries, 20 results per query, 1,200 metadata records, 64 YouTube first-source reviews and 16 direct-source reviews. These are workload ceilings rather than promises of successful downloads or quality thresholds.

## Broad acceptance and comparative editing

There is no licence filtering, access preflight, exact sentence/date/person/place eligibility requirement, or second editorial inspection of downloaded source clips. Each source receives its first editorial review from an actual acquired preview and timestamp grid. Successful observations are reused across resumes. Files must still download, decode and have playable time ranges.

When alternatives exist, the specific event ranks above the same subject, related context and general scenery. Lower-ranked clips remain usable. The normal footage-first compiler can use related footage beyond an initial still-image plan, keeps source time advancing without loops, and balances repeated setups among comparable alternatives. Historical pictures remain available when they explain the passage better than unrelated moving material.

A [controlled Stalin compilation test](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47715259124) kept the story, speech, source library and picture orders fixed. Preserving every planned picture gave 76.403% source-video time; normal footage-first compilation gave 89.895%, a 13.492 percentage-point increase before the ending hold. That test isolates compilation, rather than source discovery or narration.

The later Stalin repetition comparison used the same accepted story, audio and library. The most repeated mourning-room setup fell from 60.000 seconds over 15 cuts to 26.767 seconds over nine. Two Yalta photographs fell from 33.467 seconds over nine cuts to 12.600 seconds over three. Source-video time rose from 82.722% to 90.099%, and visual families from 45 to 51. Later appearance preferences also changed, so this is not an isolated single-variable experiment or an audience-retention measurement.

The compiler now prefers a coherent available shot to a tiny used-up remainder or accidental end-of-cue insert. Whole short recordings and deliberate picture choices remain valid. Both selected exports contain no subsecond physical inserts.

## Finished-film appearance review

Midpoint frames from every assembled shot are reviewed as editing advice. This does not rescreen source eligibility or approve script facts. Visible presenters, source graphics, conspicuous overlays, repetition and illustrated sequences can reduce a candidate's comparative preference. Pure date/person disagreements do not become eligibility rules. Saved preferences propagate to derived stills and survive checkpoint recovery.

Gemini review alone missed some painted or rendered sequences inside source video files. The current review therefore also uses CPU OpenCLIP ViT-B-32 with photographic, painted and rendered prompts matched to the same described subject. Historical still-image assets are exempt. No clip is deleted or rejected, and a relative style score is not an assertion of AI provenance.

The first generic-label calibration was rejected because it also flagged real castle/drone footage. The [content-matched live diagnostic](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47847231555) covered 117 video-shot frames and flagged 12. All 12 flagged frames were inspected: they showed illustrated/rendered-looking scenes and one black transition. The earlier architectural false positives were removed. The diagnostic did not prove provenance or establish perfect classification.

In the final Menelik run, the local check supplied new preferences for seven assets and prompted one saved-source rerender. Those seven assets occupied 59.767 seconds over 15 cuts in the preceding completed checkpoint; the final edit uses none of them. The episode kept the same story, complete narration and source library. This measures exposure to those known assets only, not removal of all rendered material. Manual inspection still found photorealistic rendered-looking inserts missed by the classifier. No new source review or asset ban was introduced.

## Free Gemini limits, failures and safe recovery

A live provider response reported 20 daily requests for Gemini 3.6 Flash in this project. A 65-second pause does not reset a daily allowance. Preferred writing and listening use 3.6; bulk queries, metadata, source review, picture planning and packaging use 3.5 Flash Lite. Finished-frame review defaults to the live-tested 3.1 Flash Lite route. Narration stays on Gemini 3.8 Flash TTS for these accepted episodes.

The gateway records actual free-model routing. Preferred 3.6 can fall back on explicit provider quota exhaustion or bounded temporary failures; temporary 3.5 outages can use 3.1. Explicit daily stops for bulk models and local run budgets remain in place. Failed preferred routes are remembered for the current run and retried by a new production. Accepted caches stay usable. No paid model or chapter-by-chapter voice switching is introduced.

An [existing-MP4 review](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47805947352) assessed all three video/audio sections: first with 3.5, then twice with 3.1 after 3.5 returned HTTP 503. Later calls also encountered 503/504 outages. Failed or partial review is marked unassessed, even if it returns zero notes; service recovery is not universal availability.

Optional source review, picture planning and finished-film review use bounded 120-second attempts per available route. Picture prompt sizing includes dynamic clip-use fields and compacts duplicate review histories without discarding available sources. Full audit histories remain saved. Completed batches survive resume.

Optional refinement has a 55-minute internal budget before its 60-minute Actions step cap. Candidate packages render privately and replace the public output only after completion. Timeout or provider deferral preserves the last complete film and explicitly reports the unassessed review. Regression tests cover interruption, atomic publication and SDK wrappers that catch ordinary exceptions.

Downloads retain public and configured-cookie sessions, Node, yt-dlp, proof-of-origin support and WARP through HTTP CONNECT. A success does not disable the other session; failure still tries it. A later direct success clears a stale proxy preference. Saved source windows avoid repeating completed transfers. YouTube access still varies between hosted runners.

## Narration, tests and limits of the evidence

Both films use the complete accepted Orus narration, mastered near −16 LUFS. Stalin has 1,284 words and 482.27 seconds of speech; Menelik has 1,264 words and 495.28 seconds. Menelik's accepted original script used 3.1 Flash Lite because of an earlier workflow override. The corrected future writer allocation does not retroactively change that comparison story.

The visual comparison's [CI](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47857971290) passed **378 tests in 47.22 seconds**. Coverage includes generic queries and aliases, broad comparative sourcing, finite source offsets, repeat balancing, cue endings, whole-frame FFmpeg exports, transcript completeness, provider fallback, download-session recovery, checkpoint reuse, compact usage-aware planning, local appearance advice and safe deadline handling.

Source-video percentages count source files, including paintings, still photographs, titles and graphics inside them. They do not certify continuous motion, historical accuracy or retention. Midpoint sheets and sampled AAC listening do not establish every transition or pronunciation. Original archive watermarks, broad contextual inserts and occasional repeated setups remain possible. No manual script fact-approval stage was added. The runner produces upload files but does not publish to YouTube.
