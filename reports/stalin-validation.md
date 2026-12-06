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
- Source discovery consumed 116.46 minutes on YouTube and 25.52 minutes for direct sources. The full first job took about three hours.

[Every actual YouTube query](stalin-actual-youtube-queries.txt) is recorded. Queries come from the episode's subjects, aliases, events and broader related activity; production rules contain no topic-specific query table.

## Controlled comparison

[Inspection 47715259124](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47715259124) holds the same saved catalogue, speech and picture orders constant. Preserving every planned picture choice gave 76.403% source video; normal footage-first compilation gave 89.895%, a gain of 13.492 percentage points before the short ending hold. This comparison changes only compilation, not the source library or narration.

## Appearance problems caught in the finished film

All 123 finished-shot midpoint frames and the thumbnail were reviewed. Some source descriptions summarize mixed intervals too broadly. The resulting edit includes documentary presenters, source graphics, ambient props and unrelated inserts. These first-cut pictures are not presented as the final recommended edit.

Commit `02ec6e9336a5380515182876c2eb3712237066d2` adds generic appearance preferences and a bounded review of the finished film. It revises picture choices using retained sources and accepted narration, without new source screening, source discovery, TTS, script fact-review or topic-specific clip orders. Source first-pass timing now requests individual visible shots and uses Gemini 3.6 Flash; queries and metadata triage retain Flash Lite. Future original writing and picture planning use Gemini 3.6 Flash. Existing accepted stories remain cached.

The new checks pass **340 tests** in [47717008125](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47717008125).

## Live validation

- Stalin refinement: [47717367178](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47717367178), reusing the accepted story, Orus audio and saved source library.
- A fresh Menelik II production is queued separately with a short brief, no inherited clips, no explicit query terms and no fixed scene orders. It tests the new first-pass source timing and Gemini 3.6 writing.
- Final refined measurements, frame observations and download links will be added after completion. Source-video targets remain informational and never reject otherwise useful footage.
