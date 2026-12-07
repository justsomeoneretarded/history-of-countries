# Generic footage-search validation: Stalin and Menelik II

The original Adwa export used source video for 38.047% of its running time. Search phrasing, duplicated query variants, picture plans that locked in still images, download-session handling and the final edit all contributed. The fixes apply to any title; there are no country, ruler, battle or famine query tables.

## What changed

Searches come from the current story's people, subjects, events and related activity. They are normally 2–5 words, at most seven. Genuine aliases and useful event/year searches remain available. Reordered queries and repeated media suffixes are deduplicated, shared queries retain their scene associations, and general scenery comes last. The current v3 policy removes redundant century-plus-year wording and adds date-free people/activity alternatives.

Picture-plan batching includes per-clip used/remaining-time fields before estimating request size. The prior estimate added these fields after batching, causing a real later Menelik request to exceed the configured input ceiling and fall back to local choices. A shared-catalogue regression reproduces the oversized case; the fix preserves all sources and lets Gemini plan each smaller passage batch.

Default resource budgets allow 400 distinct searches, 20 results each, 1,200 metadata records and 64 YouTube first-source reviews. These are workload ceilings, not eligibility gates. There is no licence or access preflight, exact sentence/date/name requirement, or second editorial inspection of downloaded clips. Close event relationships rank ahead of related subjects and scenery when alternatives exist; broader material stays available.

The normal compiler can use related footage beyond a planner's initial still-image choices. Source time advances without loops. Whole frames stay uncropped, still images have no artificial pans or zooms, and added on-screen text is limited to dates. The editor prefers a fuller useful moving shot over accidental subsecond remnants and tiny end-of-cue inserts, while retaining short recordings and deliberate director choices.

Each source has one first review of an acquired preview and timestamp grid, with individual visible shots and clip-relative timing. Accepted observations are reused. An optional review of midpoint frames from the finished film supplies comparative editing advice, without rescreening source eligibility. Its current v5 payload includes media type and distinguishes camera footage from a video showing paintings, CGI or generated illustrations. The review now judges visible form before accepting source descriptions, explicitly covers stylized cinematic recreations inside video files and uses more detailed frames. Pure differences in historical date or person are contextual advice, not appearance restrictions. Saved notes also apply to derived still images and survive checkpoint recovery.

## Actual research

| Measurement | Stalin | Menelik II broader research |
| --- | --- | --- |
| Research run | [47696206302](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47696206302) | [47743443624](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47743443624) |
| Actual query/result sets | 334 | 237: 157 cached, 80 new network searches |
| Result rows / distinct candidates | 6,588 / 3,981 | 4,605 / 2,527 |
| Metadata records | 1,200 | 1,200 |
| Retained YouTube excerpts | 65 | 202 |
| Retained direct-archive excerpts | 36 | 118 |
| Retained source seconds | 3,758.20 | 4,647.32 |

The exact terms are available in [Stalin's query list](stalin-actual-youtube-queries.txt) and [Menelik's query list](menelik-actual-youtube-queries.txt). They are evidence from these episodes, not templates copied into production. Menelik's complete broader-source run used v2; v3's subsequent period normalization and date-free alternatives passed generic tests. The final picture-only exports reuse these catalogues rather than claiming a new live v3 search or repeating source inspection.

The Stalin research started 54 first-source reviews and completed 23; 30 failures involved acquiring a preview. Broader Menelik research started 21 YouTube reviews and completed 19, including eight reused observations; one download and one transient provider failure remained. Sixteen direct-source reviews yielded its 118 archive clips. Search/resource budgets can still end before every candidate is attempted.

## Controlled edit comparison

[Inspection 47715259124](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47715259124) holds Stalin's saved sources, speech and picture orders constant. Preserving all planned pictures gave 76.403% source video. Normal footage-first compilation gave 89.895%, a 13.492-point gain before the ending hold. It isolates the compilation change, not narration or source discovery.

Higher source-video coverage alone did not make the first cuts good. Finished frames exposed modern presenters, unrelated aircraft, illustrated source sequences, conspicuous source text, repetitive travel footage and accidental tiny inserts. These led to the generic timing, visible-subject, media-form and saved-observation corrections above. No episode-specific source IDs or manual asset orders were added.

## Free-model and transport failures fixed

The provider reported a free Gemini 3.6 Flash allowance of 20 requests per day for this project. Waiting 65 seconds does not reset a daily allowance. Bulk queries, metadata, source review, picture planning and packaging therefore use Gemini 3.5 Flash Lite. Original writing and final listening/picture review prefer 3.6.

A completed [earlier Stalin export](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47750259479) had technically valid media but an unassessed final picture pass after repeated HTTP 503/504 responses. The gateway now supports free 3.5 fallback on provider quota exhaustion and bounded temporary failures, records the effective model and avoids repeatedly calling the failing preferred model in the same run. A new production retries the preferred model. Optional finished-film review uses one 120-second primary attempt before the supported backup. Local application budgets still defer work; paid models and narration voice changes are not introduced.

The download fix keeps both public and configured-cookie sessions available after either succeeds. The last working mode is tried first; failure still tries the alternative. A later direct success clears an outdated proxy preference. Node, yt-dlp, the proof-of-origin service, optional cookies and the WARP HTTP CONNECT route remain in use. Access varies between hosted runners; saved playable sources prevent unnecessary repeated downloads.

## Narration and verification

Both final comparisons preserve the accepted complete Orus / Gemini 3.8 Flash TTS narration, with no time stretching or new script fact-approval gate. Stalin contains 1,284 words and 482.27 seconds of speech; Menelik contains 1,264 words and 495.28 seconds. Menelik's accepted original script was generated with 3.1 Flash Lite because of an earlier environment override; the corrected future writer allocation does not retroactively rewrite it.

The [current CI](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47794712692) passes **363 tests**. These include query families and period relaxation, semantic deduplication, broad comparative reuse, finite source offsets, coherent cue endings, media-form review, contextual date advice, derived stills, checkpoint recovery, download-session fallbacks, provider-day quota tracking, per-run transient recovery and actual FFmpeg exports. Tests do not guarantee live quotas, every download or viewer retention.

## Completed intermediate cut and final repairs

[Menelik 47783843493](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47783843493) completed with all technical checks passing: 8:16.47, 82.140% source-video time, 267.867 YouTube seconds, 81 visual families and 131 timeline rows. Its 128 physical shots contain **no subsecond inserts**, compared with nine in the broader-source cut. Audio remains Orus at −16.04 LUFS / −2.75 dBTP, with no final black gaps or long unchanged-image holds.

All three automated finished-film review passes were assessed: 47, then 12, then 5 notes. The last two used free 3.5 after explicit 3.6 quota exhaustion. All 131 final-shot midpoint frames were also inspected directly. That inspection found illustrated sequences and a source swirl transition missed by the automated review. The final planner also recorded a local input-size failure and repaired 19 omitted passages with local choices. This is an intermediate export, not the recommended final Menelik cut.

The generic usage-aware batching fix addresses that actual size failure. The subsequent v5 review wording makes the allowance for historical still images distinct from video showing illustrated recreations, judges pixels before metadata and supplies more detailed finished frames.

As of 10:21 UTC on 7 December 2026, [Stalin's final saved-source job](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47792024573) is rendering and [Menelik's final repair](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47795294421) is queued behind it. Final measurements and download links will replace this status after completion. Neither repeats source research, source inspection or TTS.


Source-video percentages measure time occupied by source files, including stills, graphics or titles inside them. They are not a measure of camera motion, historical accuracy or retention. Midpoint frames and sampled listening do not establish every transition or pronunciation. Original archive corner marks and occasional broad historical context can remain. The runner does not publish to YouTube.
