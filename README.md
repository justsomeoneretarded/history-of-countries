# History of Countries

Create a simple history documentary from a title and a short brief using GitHub Actions. The output includes the finished MP4, thumbnail, title, description, captions and source records. Videos use real images and footage, natural narration, whole uncropped frames and minimal on-screen dates.

## Run a video

1. Add `gemini_api_key` to this repository's Actions secrets.
2. Optionally add `YOUTUBE_COOKIES` for the configured YouTube download session.
3. Open **Actions → Create a simple history video → Run workflow**.
4. Enter the title and brief, choose the duration and voice, then download the `countries-video` artifact when it finishes.

**auto** uses **Orus / Gemini 3.8 Flash TTS** by default and **Kit Laser / Chatterbox Original** as its fallback. You can also choose **Warguy**, **Kit Laser**, **Female**, Puck, Algieba, Iapetus, Orus, Charon, Kore, Fenrir, Aoede or **Gemini custom** explicitly. A named choice keeps that narrator; automatic substitution applies to auto. A full production exports `final.mp4`. An explicitly requested review exports `review.mp4` and remains marked as a review. The runner does not upload to YouTube.

[Open the title-and-brief runner](https://github.com/justsomeoneretarded/history-of-countries/actions/workflows/video.yml).

Titles can name a country, battle, person or company. When resuming, enable **refresh_footage** to retry sourcing while retaining the accepted script and voice.

The three Top10 reference recordings are copied exactly; [their source revision and file hashes](assets/voices/imported-from-top10.json) are recorded. They use the same pinned **Chatterbox Original** CPU backend as Top10. Gemini options use **Gemini 3.8 Flash TTS**, including a persistent custom-designed narrator. All voices share mastering, transcript-completeness checks, captions and editing.

For auto, a failure or exhausted quota restarts the complete narration with the fallback. Partial takes remain cached, while the completed episode uses one voice and provider. The new route keeps the Gemini model fixed instead of switching individual chapters to Flash-Lite. The actual selected voice, provider, model and fallback reason are included in `narrator-selection.json`.

The comparison uses the same 132-word passage, matched volume and no background music. It includes all three reference voices, five Gemini stock voices and one designed Gemini voice. Comparative listening uses single lossless montages and repeats the final comparison in reversed order. An inconsistent preference is recorded as inconclusive; the tie policy favors Gemini for the user's preference and substantially faster generation. [The saved selection and evidence](assets/voices/selection.json) describe the result. These are automated observations of the tested recordings, rather than a universal voice ranking.

The saved [nine-voice comparison recordings](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47333487326/artifacts/15840978225) include every candidate. The stronger Gemini 3.6 Flash listening review preferred Orus over Kit Laser in both playback orders. Orus scored 9.02/10 and Kit Laser 8.60/10 in their provider-group comparisons; these are automated listening observations for the matched sample.

Reference-voice generation is CPU intensive: the benchmark took roughly 11–15 minutes for each 43–46 second custom sample on two threads. Full productions can take substantially longer than Gemini. The workflow uses the runner's available CPU capacity and allows up to six hours including research, narration, editing and uploads.

Writing uses measured narrator pace to estimate the word budget. Changing voice while resuming an unchanged title, brief and requested length preserves the accepted script budget and media. A changed narrator or fallback can change the approximate runtime; the complete script is retained and any deviation is recorded.

Saved checkpoints can be resumed without regenerating accepted narration. A newer footage-research run can be combined with a prior narration checkpoint. Acquired raw source windows can also be imported from a prior run; those bytes still receive their first source review. An existing accepted review is reused when resuming its checkpoint.

## Generous footage selection

- Search broadly using many short queries generated from the actual title and script. Specific subjects, genuine name variants and related context come before general scenery.
- Do not filter searches or candidates by licence. Preserve available source and credit metadata without certifying it.
- Do not run access/player preflights. Try the selected download directly through the configured routes.
- Use **one source-video review** to locate useful intervals. Relevance can be to the overall passage or chapter; exact sentences, dates, named events, people and locations are not eligibility requirements.
- Do not perform a second editorial inspection of downloaded clips. Downloading, decoding, valid frame ranges and checkpoint integrity still have to work.
- Use flexible excerpt lengths, including short recordings and longer useful intervals. Approximate time endpoints are clipped to the viewable source instead of automatically discarding the interval.
- Report moving-footage coverage without blocking production at a minimum percentage.

These rules work for any country or topic. There are no fixed famine, war, ruler or country-specific acceptance exceptions. Existing source catalogues are leads, not eligibility rules.

## Rank usable alternatives

When several clips can illustrate a passage, rank their relationship in this order:

1. The specific event.
2. The same people or subject.
3. Related context.
4. General scenery.

Ranking is comparative: a lower-ranked useful clip remains available. Motion alone does not outrank useful content: prefer a related historical picture over an unrelated presenter, fictional scene, conspiracy graphic or source-only title card. Prefer clean related alternatives to conspicuous stock previews when available; broad footage remains usable. Gemini chooses pictures and footage for each passage. In the normal footage-first mode, the editor keeps brief image anchors, then uses available reviewed or otherwise related footage ahead of repeated stills. Deliberate director overrides and planned visual mode can preserve exact picture choices. Source frames advance without looping; finite clips give way to other footage and then whole images.

Shorter playable previews remain useful when a search-duration estimate is too long. The actual viewed and acquired frame ranges are recorded. Footage coverage measures time occupied by source video files, including any stills or titles inside them.

The source review records a relationship and relevance score. The edit records each selected shot's relevance rank in its storyboard evidence. Broad context can be useful even when its source date differs from the narration; source metadata is retained for reference.

## Writing, sound and editing

The story uses five internal chapters: Hook, Roots, Catalyst, Turning Point and Aftermath. It opens with understandable stakes, follows decisions and consequences, varies sentence rhythm, uses restrained original wit and earns its ending. There is no manual script fact-approval stage.

Gemini 3.6 Flash is preferred for original writing and final listening. Finished-picture review uses the live-tested Gemini 3.1 Flash Lite route and can be overridden with `GEMINI_FRAME_REVIEW_MODEL`. Gemini 3.5 Flash Lite handles short search queries, metadata ranking, individual visible shots in the first source review, bounded picture planning and packaging. This allocation keeps bulk source work from consuming the smaller model-specific daily allowance. Narration uses Gemini 3.8 Flash TTS or the selected imported reference voice. The picture planner carries remaining clip time between batches. Its batch-size estimate includes per-clip usage fields before the request is formed, preventing large shared catalogues from exceeding the configured local prompt ceiling. If a structured response fails, a still-valid earlier plan is retained and the failed batch can retry on resume. Existing accepted stories and narration remain cached. The voice is checked for missing speech before final mixing.

Audio mastering uses a high-pass filter, gentle EQ, light compression, measured normalization and music ducking. The final mix targets about −16 LUFS with controlled peaks. Sampled Gemini listening reports are observations, not a guarantee of perfect pronunciation or audience retention.

Each completed film includes a midpoint frame from every shot in numbered contact sheets. Gemini reviews those finished-film frames for visible presentation problems, and the runner can make up to two picture-only refinements using the same sources and accepted narration. This is review of the assembled film, without another editorial inspection of downloaded source clips. Observations affect comparative ranking; every source remains available. Corrected visible subjects and appearance preferences also apply to derived stills. Successful review batches are cached, failed batches can retry, and final-pass observations survive later resumes. Reviews include each shot's media type and use more detailed frames. The prompt judges visible form before accepting a source description, and explicitly distinguishes illustrated or rendered sequences inside video files from actual camera footage. Pure differences in historical dates or named people do not become appearance restrictions. A frame sample does not establish motion quality or historical accuracy. Optional refinement stops internally after 55 minutes, before the 60-minute Actions step limit. Each candidate renders into a separate package and is published only after completion; interruptions preserve the previous complete export and explicitly mark review as deferred.

Visual changes usually follow spoken phrases every 3–6 seconds. Images stay whole without artificial pans or zooms. Prefer widescreen sources; occasional portraits receive subtle side fill. On-screen text stays minimal. Full source credits belong in the accompanying files.

## GitHub Actions and API limits

Search defaults allow up to 400 distinct queries with 20 results each and 1,200 candidate metadata records. The planner requests short 2–5-word searches (at most seven words), genuine aliases and broader activity or event terms derived from the current script; it does not pad the list to 400 with repeated suffixes. Useful event-and-year searches stay available, redundant century-plus-year wording is removed, and date-free people/activity alternatives are added before scenery. Ambiguous names get a short identifying country, region or surname. For passages that predate camera recording, the queries seek later related people, activities and events rather than requiring the narrated year. Generic landscapes, city walks, driving tours and drone scenery are moved to the final search tier, including model suggestions accidentally filed as primary searches. People and activities precede general scenery. Candidate metadata comes from search results and saved records; the pipeline does not make hundreds of player-access checks. Gemini metadata ranking uses bounded batches, includes uploader identity, and fills unused review slots with broadly related candidates. A soft publisher-diversity preference spreads first reviews without banning repeat sources. Source review budgets allow up to 64 YouTube sources and 16 direct sources per full production when time and quota permit; each source can supply multiple useful intervals.

These are adjustable resource budgets, not footage-quality thresholds or promises of that many successful downloads. Search and download attempts, candidate decisions and actual acquired clips are checkpointed. Network failures, unavailable source files and provider quotas are recorded explicitly.

Gemini requests retain the existing minimum 65-second spacing and quota checkpoints. Optional source-review calls get one bounded 120-second attempt before trying another route or source; normal writing and TTS retain their established retries. New unreviewed sources take priority over failed-source retries, and query-planner changes do not invalidate saved source observations. No paid fallback is used. A live provider response reported **20 requests per day for Gemini 3.6 Flash in this project**; this is an observed project/model limit, not a universal Gemini quota. When preferred 3.6 text/review work receives a provider-quota response or a temporary provider failure after bounded attempts, the gateway can use free Gemini 3.5 Flash Lite. Optional finished-film review allows one 120-second attempt per supported free route. A temporary 3.5 outage can also use the older free Gemini 3.1 Flash Lite route; this recovery was verified against all three sections of an actual completed MP4. Explicit daily stops for bulk/legacy models and local run budgets remain in place. A temporary-failure circuit avoids repeating a failing preferred model throughout that run, then retries it in the next production. It records actual model routing, remembers explicit daily exhaustion until the next Pacific provider day, and keeps accepted primary-model caches usable. Local application budgets still defer work; this text fallback does not change narration voices or providers. If available free models are exhausted, completed work remains checkpointed.

Downloads use Node, yt-dlp, the configured proof-of-origin service, optional cookies and Cloudflare WARP through an HTTP CONNECT proxy. This route supports FFmpeg's selected-range downloads. Live transport checks exercise the production excerpt function. If a YouTube download fails, an available public Archive copy may be tried. Original and acquired source URLs remain recorded. Large transfers retain byte/time ceilings to keep hosted runners bounded. Temporary credentials stay outside exported artifacts.

YouTube access still varies between hosted runners. A successful transport test does not guarantee access on every production runner; retained playable source windows avoid repeating a transfer that already succeeded.

Public searches run without private cookies. Each source download starts in a fresh process with its own session copy. Both public and configured-session downloads remain available: the last working mode is tried first, and its failure still tries the alternative. A later direct success also replaces an outdated proxy preference. The [live search-to-download test](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47063472575) acquired 65- and 210-second source windows after public search. This verifies transport plumbing; Gemini source review and the finished edit remain separate stages.

Relevant environment settings include `YOUTUBE_SEARCH_QUERIES`, `YOUTUBE_RESULTS_PER_QUERY`, `YOUTUBE_METADATA_LIMIT`, `YOUTUBE_REVIEW_LIMIT`, `YOUTUBE_MAX_CLIPS`, `YOUTUBE_SEARCH_SECONDS`, `YOUTUBE_TOTAL_SECONDS` and `OPEN_FOOTAGE_REVIEW_LIMIT`. YouTube discovery allows 120 minutes, research jobs up to 180 minutes and full production jobs up to 360 minutes. The main production step allows 270 minutes, finished-picture refinement up to 60 minutes, and the remaining job time covers setup and uploads. `sourcing.json` reports a 70% editorial footage target as information, never an eligibility or export gate.

## Verification and completed productions

The [pipeline CI run](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47842471998) passed **372 tests**. Coverage includes concise query families and semantic deduplication, broad footage reuse and comparative ranking, finite non-looping source time, corrected visible labels, derived-still appearance preferences, clean picture anchors, retriable finished-film review batches, saved observations through actual checkpoint recovery, public/configured-session download fallbacks, provider-day quota fallback, temporary-outage fallback with a per-run circuit, visible-media-form review, context-only date advice and cache reuse without bypassing local run budgets. Editing tests also cover using a coherent available moving shot instead of an accidental subsecond remainder or tiny end-of-cue insert, while retaining short recordings, fallbacks and deliberate director choices. Tests also cover balancing repeated planned setups among related alternatives, older free-model outage recovery, the internal review deadline and transactional export preservation. Existing checks include complete FFmpeg exports, narration fallback and whole-frame editing.

The [Stalin and Menelik validation report](reports/stalin-validation.md) records the actual search terms, controlled comparison, completed intermediate cuts, provider failures and remaining production status. Measurements distinguish source-video time from visible camera motion.

| Topic | Full video | Source video time | Download |
| --- | --- | --- | --- |
| Bill Ackman | 8:00 | 36.2% | [Video, thumbnail and upload files](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/46933065920/artifacts/15636627415) |
| Battle of Adwa | 8:14 | 38.0%; 188.1 seconds | [Video, thumbnail and upload files](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47403822556/artifacts/15879610738) |

The new Adwa film uses a 1,211-word original story and Orus / Gemini 3.8 Flash TTS throughout. Its opening follows the separated Italian night march, the middle explains the treaty, coalition and supply decisions, and the ending returns to the invasion's failed premise. The accepted narration runs at 147.4 words per minute without time stretching.

The completed export passed 1080p/30 fps H.264/AAC, speech-completeness and timing checks, with no detected black gaps and final audio at -16.05 LUFS / -2.65 dBTP. All 117 shot midpoint frames and the thumbnail were reviewed. The final mix's actual opening, middle and ending AAC excerpts were assessed by Gemini: 8/10 naturalness, 9/10 clarity and 8/10 rhythm. These are sampled automated observations.

The [production comparison](reports/adwa-refinement-comparison.md) records the baseline, short comparison preview, rejected drafts and final measurements. The preview's high footage share included distracting stock overlays. A later malformed planning response discarded earlier scene choices and produced a repetitive fallback edit. The repaired planner retains completed choices and retries the response format; the final editorial pass replaces observed weak inserts using the saved source library and an explicit scene-by-scene picture order.

The film preserves complete source frames, uses discreet dates and includes no artificial image pans or animation. Some archival material has a narrow aspect ratio and needs side fill. Footage percentage measures source-video time, rather than motion within every source frame or audience retention.

The deeper research acquired 58 YouTube excerpts versus eight in the baseline, plus more original archive material. Sources remain broadly usable: closer subject relationships rank ahead of general context when alternatives exist. No licence screening, exact-date or sentence-match eligibility gate, or second inspection of downloaded source clips was added. Finished-film review informs this particular edit.

Bill's earlier full export retains Charon narration and its existing visual limitations. Both topics use the same title-and-brief runner. [VALIDATION.json](VALIDATION.json) records the evidence and scope. Artifacts include the actual search plan, recorded outcomes, sourcing report, captions, thumbnail, title and description. The runner does not upload to YouTube.

## Editorial drafts and comparison previews

An original director draft can be saved as `episodes/<name>-story.json` and selected with `editorial_draft` in a production request. Gemini performs one bounded spoken edit. Five chapters stay within the narration intake, with concrete incidents and a definite ending.

For an editorial rewrite, `retain_reviewed_media: true` keeps existing local pictures and first source observations; it does not inspect downloaded clips again. `refresh_footage: true` and `broaden_sources: true` request additional YouTube and archive research. Useful broader footage remains available and is ranked against closer alternatives.

A request can use `phase: "preview"`, `preview_scene_count: 6` and `preview_full_research: true` to research the complete story before rendering its opening. Resume that checkpoint with `phase: "full"` to reuse the accepted writing, narration and source observations. The picture planner tracks still-image and footage use across batches, and the sourcing report records actual repeated-image exposure. Variety is a preference among useful alternatives.


A failed picture-plan response retries its output format and retains completed batches. `reuse_catalogue: true` supports a render-only retry with the same verified media ordering. Optional `scene_asset_orders` maps scene IDs to selected library IDs for explicit director edits. Exhausted clips prefer the edit’s chosen pictures, while broader source alternatives remain available. Compact upload descriptions retain their complete introduction.

## Earlier productions

The test workflow checks source selection, broad acceptance, comparative ranking, checkpoint reuse, real FFmpeg composition, audio mixing and complete exports using synthetic transport fixtures. These tests do not certify live Gemini quotas, universal download access or viewer retention.

Earlier Ethiopia productions and measurements are recorded in [VALIDATION.json](VALIDATION.json). They were produced under previous policies and do not measure the new selection behavior.

- [Accepted 9:07 Ethiopia narration and script](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/46304644250/artifacts/15327553531): 1,517 words, Charon, Gemini 3.8 Flash TTS; all 24 scenes passed speech-completeness checks.
- [Latest 9:08 review under the previous strict policy](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/46412636044/artifacts/15378735170): 29.5 seconds of moving footage. It remains an explicitly marked review.
- [Previous actual search terms](reports/ethiopia-search-terms-before-contextual-fallback.md). New production artifacts include the current query plan and search outcomes.
