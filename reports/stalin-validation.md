# Generic search validation: Stalin and Menelik II

The first complete Stalin test succeeded technically, but the first cut needs appearance refinement. Its footage percentage alone does not establish that the pictures are good.

## Verified first-cut results

- Production: [47696206302](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47696206302), commit `b7ae00c2f89238b8a196b09dfdc1e0fc7326b269`.
- 8:03.47, 1,284 words, 21 scenes and 123 cuts. Orus / Gemini 3.8 Flash TTS throughout; no time stretching.
- 89.672% source video, including 306.4 seconds from YouTube, with footage in every scene. 66 visual families and no unchanged image hold over ten seconds.
- 1080p/30 fps H.264, AAC stereo; no detected black gaps; −16.05 LUFS and −2.69 dBTP.
- Actual final AAC samples: Gemini assessed naturalness 8/10, clarity 9/10 and rhythm 8/10. These are sampled automated observations.
- 334 actual short searches, 6,588 result rows, 3,981 distinct candidates and 1,200 metadata records. 54 first-source reviews started and 23 completed; 30 failures were preview acquisition failures, not licence/date/claim rejection.
- 65 YouTube excerpts plus 36 direct-source excerpts; 3,758.2 seconds retained. No second editorial inspection of downloaded excerpts.
- The saved YouTube discovery checkpoint records 116.46 minutes; its whole-process time budget then ended unfinished work. Direct-source discovery recorded 25.52 minutes. The full first job took about three hours.

[Every actual YouTube query](stalin-actual-youtube-queries.txt) is recorded. Queries come from the episode's subjects, aliases, events and broader related activity; production rules contain no topic-specific query table.

## Controlled comparison

[Inspection 47715259124](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47715259124) holds the same saved catalogue, speech and picture orders constant. Preserving every planned picture choice gave 76.403% source video; normal footage-first compilation gave 89.895%, a gain of 13.492 percentage points before the short ending hold. This comparison changes only compilation, not the source library or narration.

## Appearance problems caught in the finished film

All 123 finished-shot midpoint frames and the thumbnail were reviewed. Some source descriptions summarize mixed intervals too broadly. The resulting edit includes documentary presenters, source graphics, ambient props and unrelated inserts. These first-cut pictures are not presented as the final recommended edit.

Commit `02ec6e9336a5380515182876c2eb3712237066d2` adds generic appearance preferences and a bounded review of the finished film. It revises picture choices using retained sources and accepted narration, without new source screening, source discovery, TTS, script fact-review or topic-specific clip orders. Source first-pass timing now requests individual visible shots and uses Gemini 3.6 Flash; queries and metadata triage retain Flash Lite. Future original writing and picture planning use Gemini 3.6 Flash. Existing accepted stories remain cached.

The first appearance implementation passed 340 tests. The additional fixes below pass **346 tests** in [47724191976](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47724191976).

## Live validation

- Stalin refinement: [47717367178](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47717367178), reusing the accepted story, Orus audio and saved source library.
- A fresh Menelik II production is queued separately with a short brief, no inherited clips, no explicit query terms and no fixed scene orders. It tests the new first-pass source timing and Gemini 3.6 writing.
- Final refined measurements, frame observations and download links will be added after completion. Source-video targets remain informational and never reject otherwise useful footage.

## First cleanup and remaining corrections

[Cleanup 47717367178](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47717367178) retained the exact 482.27-second narration and source library. The 8:03.47 export has 81.060% source video, 238.933 seconds from YouTube, footage in every scene, no long unchanged images, image foreground fill 0.878, and unchanged −16.05 LUFS / −2.69 dBTP audio. Technical checks passed.

Finished-film review produced 32, then 18, then 12 appearance notes. The last review had one transient provider failure. The cleanup exposed two editing bugs: a flagged video could return through its derived still, and a weak first image anchor could override clearer alternatives. A partial review also needed retriable per-batch caching.

Those generic issues are fixed in commit `dd154670bc65d9d2aa7e3f236acc64ffa65ef383`. Corrected visible labels now drive planning, source-family preferences cover derived images, clean anchors take priority, failed review batches can retry, and the final pass's observations are retained for a later render. No media are deleted or made ineligible. A further Stalin render is queued using the saved observations, sources and accepted speech; it does not add manual clip orders or repeat source inspection.


## Free-tier limit found in live validation

The fresh [Menelik II run](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47717826185) produced an 8:16.48 full export: 1,264 words, Orus / Gemini 3.8 Flash TTS, 153.13 words/minute without stretching, 140 cuts, 53 visual families, 82.422% source-video time and 409.2 seconds from YouTube. Technical checks passed at −16.04 LUFS / −2.75 dBTP, with no black gaps. It searched 211 actual terms, returned 4,086 rows and 2,299 distinct candidates, inspected 1,200 metadata records and acquired 77 excerpts.

Those numbers do **not** establish picture quality. Reviewing all 140 finished-shot midpoint frames found excessive travel/driving footage, narrow museum phone footage, a repeated contemporary portrait and source subtitles. The picture and listening reviews were explicitly unassessed after a provider-quota response. This first Menelik cut is not the recommended final edit.

The provider reported Gemini 3.6 Flash's free allowance as 20 requests per day for this project. A 65-second wait cannot reset a daily quota. Bulk source work had consumed that allowance before the film's final review. The Actions environment also overrode the intended writer default, so this accepted Menelik story was generated with 3.1 Flash Lite; later configuration changes do not retroactively change its narration.

The [following Stalin export](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47728056775) also completed technically, with 81.881% source-video time and 274.467 YouTube seconds, but its final review was unassessed for the same daily-limit reason. A recovery allowlist had additionally omitted finished-film review files. The generic recovery fix is covered by modern-pointer and legacy-checkpoint tests.

## Corrections and final validation in progress

[CI 47742899014](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47742899014) passes **355 tests**. The corrections reserve 3.6 for writing and final review, put bulk source work and picture planning on 3.5 Flash Lite, and allow free 3.5 text/review fallback after a 3.6 provider-quota response. Explicit daily exhaustion is remembered until the next Pacific provider day. Local budgets, accepted caches and narration selection are preserved; no paid model is used.

Query generation now asks for broader camera-recorded activity and associated events across years, and separates general scenery from primary and related queries. A generic recovery rule also moves obvious landscape/tour/drone terms to the final search tier. Queries remain topic-derived; there are no fixed country, ruler, war or famine query tables.

- [Stalin saved-source refinement 47743217592](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47743217592) restores the earlier film's final observations and accepted narration.
- [Menelik broader-source validation 47743443624](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47743443624) retains accepted speech and existing source observations, then adds new research with the corrected generic query policy. It has no manual search strings, source IDs, clip orders or topic-specific rules.


## Completed free-quota fallback validation

[Stalin 47743217592](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47743217592) completed successfully. Its 8:03.47 full film retains the exact Orus narration and all source observations. Source-video coverage is 82.701%, with 250.067 seconds from YouTube, 57 visual families and 125 cuts. Technical and sampled AAC checks passed, with −16.05 LUFS / −2.69 dBTP and no black gaps or long unchanged images.

All three finished-film review passes completed. Appearance notes decreased from 16 to 9 to 3; the latter two passes used Gemini 3.5 Flash Lite after provider-quota fallback. Seven fallback-routing log entries were recorded. All 125 final-shot midpoint frames and the thumbnail were inspected: the conspicuous modern presenter and recurring aircraft insert are gone. Some original archive watermarks remain.

The three final notes identify source text or graphics. These are saved as comparative preferences and are applied on a subsequent picture-only cleanup using the same accepted story and sources. The generic finished-film prompt also explicitly calls out central publisher text covering the subject, while allowing small archival corner marks. No publisher name, source ID, country or event is coded into that rule.

The final saved-source cleanup is [47750259479](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47750259479), queued after Menelik. Its generic central-overlay prompt revision passes the same 355 tests in [47749228500](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47749228500). It adds no source discovery, new narration or topic-specific clip rules.

Finished-film timing analysis also found three 0.3–0.5-second remnants of previously used Stalin clips. The normal compiler now prefers a fuller useful moving alternative in that situation. Whole short recordings, remnants without a fuller moving alternative and deliberate director choices remain usable. [CI 47750259465](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47750259465) passes **358 tests**. The queued final cleanup uses this generic timing preference as well as the saved appearance notes.
