# History of Countries — detailed notes and validation history

This was the project README until December 2026. It is kept for its measurements, run links and design notes. For how to use the project, see the [README](../README.md).

Create a simple history documentary from a title and a short brief using GitHub Actions. The output includes the finished MP4, thumbnail, title, description, captions and source records. Videos use real images and footage, natural narration, whole uncropped frames and minimal on-screen dates.

## Run a video

1. Add `gemini_api_key` to this repository's Actions secrets.
2. Optionally add `YOUTUBE_COOKIES` for the configured YouTube download session.
3. Open **Actions → Create a simple history video → Run workflow**.
4. Enter the title and brief, choose the duration and voice, then download the `countries-video` artifact when it finishes.

**auto** uses **Orus / Gemini 3.8 Flash TTS** by default and **Kit Laser / Chatterbox Original** as its fallback. You can also choose **Warguy**, **Kit Laser**, **Female**, Puck, Algieba, Iapetus, Orus, Charon, Kore, Fenrir, Aoede or **Gemini custom** explicitly. A named choice keeps that narrator; automatic substitution applies to auto. A full production exports `final.mp4`. An explicitly requested review exports `review.mp4` and remains marked as a review. The runner does not upload to YouTube.

[Open the title-and-brief runner](https://github.com/justsomeoneretarded/history-of-countries/actions/workflows/video.yml).

Titles can name a country, battle, person or company. When resuming, enable **refresh_footage** to retry sourcing while retaining the accepted script and voice.

The three Top10 reference recordings are copied exactly; [their source revision and file hashes](../assets/voices/imported-from-top10.json) are recorded. They use the same pinned **Chatterbox Original** CPU backend as Top10. Gemini options use **Gemini 3.8 Flash TTS**, including a persistent custom-designed narrator. All voices share mastering, transcript-completeness checks, captions and editing.

For auto, a failure or exhausted quota restarts the complete narration with the fallback. Partial takes remain cached, while the completed episode uses one voice and provider. The new route keeps the Gemini model fixed instead of switching individual chapters to Flash-Lite. The actual selected voice, provider, model and fallback reason are included in `narrator-selection.json`.

The comparison uses the same 132-word passage, matched volume and no background music. It includes all three reference voices, five Gemini stock voices and one designed Gemini voice. Comparative listening uses single lossless montages and repeats the final comparison in reversed order. An inconsistent preference is recorded as inconclusive; the tie policy favors Gemini for the user's preference and substantially faster generation. [The saved selection and evidence](../assets/voices/selection.json) describe the result. These are automated observations of the tested recordings, rather than a universal voice ranking.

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

Gemini 3.6 Flash is preferred for original writing and final listening. Finished-picture review uses the live-tested Gemini 3.1 Flash Lite route and can be overridden with `GEMINI_FRAME_REVIEW_MODEL`. Gemini 3.6 Flash is also preferred for bounded picture planning; its free model fallback remains available. Gemini 3.5 Flash Lite handles short search queries, metadata ranking, individual visible shots in the first source review and packaging. This allocation keeps bulk source work from consuming the smaller model-specific daily allowance. Narration uses Gemini 3.8 Flash TTS or the selected imported reference voice. The picture planner carries remaining clip time between batches. Its batch-size estimate includes per-clip usage fields before the request is formed. Short appearance roles and the latest observation replace duplicated review histories in the model prompt; the complete history stays in the audit files. This keeps large shared catalogues within the configured local prompt ceiling without dropping available sources. If a structured response fails, a still-valid earlier plan is retained and the failed batch can retry on resume. Existing accepted stories and narration remain cached. The voice is checked for missing speech before final mixing.

Audio mastering uses a high-pass filter, gentle EQ, light compression, measured normalization and music ducking. The final mix targets about −16 LUFS with controlled peaks. Sampled Gemini listening reports are observations, not a guarantee of perfect pronunciation or audience retention.

Each completed film includes a midpoint frame from every shot in numbered contact sheets. Gemini reviews those finished-film frames for visible presentation problems, and the runner can make up to two targeted picture-only refinements using the same sources. Only flagged cuts change; other timings, source windows and the accepted encoded soundtrack are retained. This is review of the assembled film, without another editorial inspection of downloaded source clips. Observations affect comparative ranking; every source remains available. Corrected visible subjects and appearance preferences also apply to derived stills. Successful review batches are cached, failed batches can retry, and final-pass observations survive later resumes. Reviews include each shot's media type and use more detailed frames. The prompt judges visible form before accepting a source description, and explicitly distinguishes illustrated or rendered sequences inside video files from actual camera footage. Pure differences in historical dates or named people do not become appearance restrictions. A frame sample does not establish motion quality or historical accuracy. Optional refinement stops internally after 55 minutes, before the 60-minute Actions step limit. Each candidate renders into a separate package and is published only after completion; interruptions preserve the previous complete export and explicitly mark review as deferred.

A CPU OpenCLIP ViT-B-32 comparison also checks the finished film's video-shot frames using the same described subject across photographic, painted and rendered prompts. It supplies comparative appearance advice alongside Gemini, including during service outages. Historical still-image assets are exempt, and no source is removed. Its relative score is not an AI-provenance test. A live calibrated check covered 117 frames and flagged 12 illustrated or rendered-looking frames; a first generic-prompt calibration that mislabeled real architecture was rejected. The production report records local coverage separately from Gemini's assessment.

Visual changes usually follow spoken phrases every 3–6 seconds. Images stay whole without artificial pans or zooms. Prefer widescreen sources; occasional portraits receive subtle side fill. On-screen text stays minimal. Full source credits belong in the accompanying files.

## Clear names and calendar references

The narration introduces people with a short role, links names or aliases once, then uses an established short reference. Formal royal names are retained for introductions, deliberate naming events and distinctions between rulers sharing a name. The rules derive from the current script; there is no table of fixes for a particular country or person.

Spoken wording and display text are separate. Calendar years are read naturally, royal numerals are spoken as ordinals, and captions retain canonical written forms. A spoken year or ordinal maps back to its complete written-token timing span. Date labels use compact calendar notation and consistent range dashes; the video keeps its minimal date overlay.

[Revise narration and date text](https://github.com/justsomeoneretarded/history-of-countries/actions/workflows/narration-text.yml) accepts a saved run ID, voice **keep** or another narrator, and optional editorial notes. There is no saved topic-specific repair request or automatic production trigger for this runner. The main [title-and-brief runner](https://github.com/justsomeoneretarded/history-of-countries/actions/workflows/video.yml) remains available for new films.

A narration revision retains every picture choice, shot order, source start and playable source-time window. Picture timing follows the new voice; narration is never time stretched. It does not search for footage, inspect source clips or change relevance ranking. The package includes before/after wording, exact spoken inputs and preservation checks. [Narration validation](../reports/narration-reference-validation.md) records the current results.

## GitHub Actions and API limits

Search defaults allow up to 400 distinct queries with 20 results each and 1,200 candidate metadata records. The planner requests short 2–5-word searches (at most seven words), genuine aliases and broader activity or event terms derived from the current script; it does not pad the list to 400 with repeated suffixes. Useful event-and-year searches stay available, redundant century-plus-year wording is removed, and date-free people/activity alternatives are added before scenery. Ambiguous names get a short identifying country, region or surname. For passages that predate camera recording, the queries seek later related people, activities and events rather than requiring the narrated year. Generic landscapes, city walks, driving tours and drone scenery are moved to the final search tier, including model suggestions accidentally filed as primary searches. People and activities precede general scenery. Candidate metadata comes from search results and saved records; the pipeline does not make hundreds of player-access checks. Gemini metadata ranking uses bounded batches, includes uploader identity, and fills unused review slots with broadly related candidates. A soft publisher-diversity preference spreads first reviews without banning repeat sources. Source review budgets allow up to 64 YouTube sources and 16 direct sources per full production when time and quota permit; each source can supply multiple useful intervals.

These are adjustable resource budgets, not footage-quality thresholds or promises of that many successful downloads. Search and download attempts, candidate decisions and actual acquired clips are checkpointed. Network failures, unavailable source files and provider quotas are recorded explicitly.

Gemini requests retain the existing minimum 65-second spacing and quota checkpoints. Optional source-review and picture-planning calls get one bounded 120-second attempt per available free route; normal writing and TTS retain their established retries. New unreviewed sources take priority over failed-source retries, and query-planner changes do not invalidate saved source observations. No paid fallback is used. A live provider response reported **20 requests per day for Gemini 3.6 Flash in this project**; this is an observed project/model limit, not a universal Gemini quota. When preferred 3.6 text/review work receives a provider-quota response or a temporary provider failure after bounded attempts, the gateway can use free Gemini 3.5 Flash Lite. Optional finished-film review allows one 120-second attempt per supported free route. A temporary 3.5 outage can also use the older free Gemini 3.1 Flash Lite route; this recovery was verified against all three sections of an actual completed MP4. Explicit daily stops for bulk/legacy models and local run budgets remain in place. A temporary-failure circuit avoids repeating a failing preferred model throughout that run, then retries it in the next production. It records actual model routing, remembers explicit daily exhaustion until the next Pacific provider day, and keeps accepted primary-model caches usable. Local application budgets still defer work; this text fallback does not change narration voices or providers. If available free models are exhausted, completed work remains checkpointed.

Downloads use Node, yt-dlp, the configured proof-of-origin service, optional cookies and Cloudflare WARP through an HTTP CONNECT proxy. This route supports FFmpeg's selected-range downloads. Live transport checks exercise the production excerpt function. If a YouTube download fails, an available public Archive copy may be tried. Original and acquired source URLs remain recorded. Large transfers retain byte/time ceilings to keep hosted runners bounded. Temporary credentials stay outside exported artifacts.

YouTube access still varies between hosted runners. A successful transport test does not guarantee access on every production runner; retained playable source windows avoid repeating a transfer that already succeeded.

Public searches run without private cookies. Each source download starts in a fresh process with its own session copy. Both public and configured-session downloads remain available: the last working mode is tried first, and its failure still tries the alternative. A later direct success also replaces an outdated proxy preference. The [live search-to-download test](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47063472575) acquired 65- and 210-second source windows after public search. This verifies transport plumbing; Gemini source review and the finished edit remain separate stages.

Relevant environment settings include `YOUTUBE_SEARCH_QUERIES`, `YOUTUBE_RESULTS_PER_QUERY`, `YOUTUBE_METADATA_LIMIT`, `YOUTUBE_REVIEW_LIMIT`, `YOUTUBE_MAX_CLIPS`, `YOUTUBE_SEARCH_SECONDS`, `YOUTUBE_TOTAL_SECONDS` and `OPEN_FOOTAGE_REVIEW_LIMIT`. YouTube discovery allows 120 minutes, research jobs up to 180 minutes and full production jobs up to 360 minutes. The main production step allows 270 minutes, finished-picture refinement up to 60 minutes, and the remaining job time covers setup and uploads. `sourcing.json` reports a 70% editorial footage target as information, never an eligibility or export gate.

## Verification and completed productions

The [pipeline CI](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/49088220524) passed **431 tests**. Checks cover topic-derived query families, broad comparative sourcing, real FFmpeg exports, whole-frame editing, finite source time, coherent short cuts, repeat balancing, saved appearance observations, download-session fallbacks, free-model routing, usage-aware and compact picture prompts, bounded optional work, and preservation of the last complete export if a refinement is interrupted.

The [Stalin and Menelik validation report](../reports/stalin-validation.md) records actual searches, source acquisition, comparisons, model failures and final export checks. [Machine-readable results](../reports/generic-validation.json) retain the measured scope.

| Topic | Duration | Source-video time | Download |
| --- | --- | --- | --- |
| Menelik II | 9:02 | 84.220% — 456.3 seconds | [Video, thumbnail and upload files](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/49087360427/artifacts/16665952701) |
| Stalin | 8:03 | 90.099% — 435.6 seconds | [Video, thumbnail and upload files](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47802484779/artifacts/16057532682) |

The latest Menelik export contains the revised complete Orus / Gemini 3.8 Flash TTS narration; Stalin retains its accepted narration. Neither uses time stretching. Source-video time includes stills, titles or graphics inside source files; it does not establish continuous camera motion, historical accuracy or viewer retention. The films keep complete frames, use discreet dates and contain no added image pans or animation. Original source corner marks and occasional broad historical context can remain.

The earlier [8:14 Adwa export](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47403822556/artifacts/15879610738) used 38.047% source-video time. That is a different topic and source pool, rather than an isolated comparison with these later films. A controlled Stalin compiler test held its script, narration, source library and picture orders constant: normal footage-first compilation gave 89.895% source-video time versus 76.403% with every planned still choice preserved, before the ending hold.

[Stalin's 334 actual query terms](../reports/stalin-actual-youtube-queries.txt) and [Menelik's 237 actual query/result sets](../reports/menelik-actual-youtube-queries.txt) are available for inspection. The final edits reuse those source libraries and their first reviews. Menelik's research used the v2 query policy; later v3 date-free and period-normalisation changes passed generic tests without claiming another live research run.

Menelik's [latest production](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/49087360427) completed successfully: 9:02, 1,325 words, the same 133 picture entries and original source windows, and audio at −16.05 LUFS / −2.75 dBTP. Its identity links and year bridges were revised, with formal “Menelik II” references reduced from 24 to two compared with the earlier language pass. All 133 shot midpoints and the retained thumbnail were inspected for text presentation. The sampled AAC review scored 7/10 naturalness, 8/10 clarity and 7/10 rhythm and still noted some mechanical phrasing. [The narration report](../reports/narration-reference-validation.md) distinguishes those observations from the preservation and technical checks.

Stalin's complete MP4 and technical reports passed at −16.05 LUFS / −2.69 dBTP, with 119 physical shots, 51 visual families and no subsecond inserts or detected black gaps. All 123 timeline midpoint frames and its thumbnail were inspected. The old production job nevertheless ended in failure when optional final review exceeded its 60-minute cap after rendering. The internal deadline and transactional export fix now protect later runs. Its sampled AAC review noted a slightly theatrical cadence; a later independent picture review was unassessed because free models were unavailable.

In the earlier visual-only Menelik comparison, general Gemini picture review was unassessed in both passes. The later narration-only revision preserves that picture edit and does not run another relevance or source review. The local appearance comparison did run: 111 video frames and 10 notes before the picture revision, then 115 frames and zero notes. Zero local notes is not a clean Gemini review or proof that all footage is photographic. Direct inspection still found some photorealistic rendered-looking source scenes, original archive marks and occasional broad contextual footage. All sources remain usable; the observations only affect comparative selection.

## Latest visual comparison

[Download the 76-second comparison preview](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/49104955406/artifacts/16672319743), then open `review.mp4`. The final two repair passes removed the rendered-looking inserts, an unrelated painting and a tiny book-page portrait while preserving the original soundtrack. The seventeen-shot midpoint review returned zero further notes; contextual footage and original archive marks remain. This is a short review cut. See [the measured comparison](../reports/visual-preview-validation.md) for all four completed preview runs, source-file coverage and the audio-packet check.

## Saved-narration visual previews

Use the main runner with the saved run ID, the same title, brief, duration and narrator, `phase: "preview"`, and `reuse_accepted_narration: true`. The first three accepted scenes are exported at 1080p. A production-request JSON can choose a different `preview_scene_count`; it can also set `visual_mode: "story_first"` to keep meaningful image anchors, vary repeated stills and avoid tiny filler tails when full useful alternatives exist. `visual_mode: "planned"` preserves exact model choices for deliberate edits. All sources stay available.

This explicit picture-only path bypasses writing, source discovery and TTS. It checks that the saved word timings belong to the accepted script, every narration recording exists, and the saved media bytes are intact. Missing or changed inputs stop the edit instead of silently starting fresh provider work. `accepted-inputs.json` records script and audio hashes before and after the export.

For a targeted correction of an already rendered preview, set `refine_saved_preview: true` and keep the same saved inputs. The runner restores that finished cut, reviews its assembled frames, and replaces only flagged shots from the saved library. Good cuts, timings and source windows remain fixed. The repair planner sees visible subjects, creators, source context and known appearance preferences; every source stays eligible. Museum artwork titles do not establish geographic identity. At most two repair passes run under a 12-minute optional budget, and interrupted candidates preserve the last complete preview.

Picture-only repairs copy the original encoded AAC soundtrack. `picture-only-audio.json` verifies matching audio-packet hashes, and the prior listening assessment is retained only when those packets match. No new TTS or repeated listening request is needed for identical audio.

The preview package contains `review.mp4` (when `review_cut: true`), a matching `before.mp4`, finished-shot contact sheets, and `preview-comparison.json`. Gemini's appearance notes describe the assembled preview, without another source-clip screening. Source-file coverage and source counts are editing diagnostics, not proof of real camera motion, factual identity or audience retention.

Story-first planning uses short per-scene batches with the story title and summary, a source-diverse shortlist and brief visible-subject selection notes. Query tags cannot outweigh the described visible subject in this shortlist. The compiler preserves useful planned footage; a variety preference cannot swap it for a weaker short insert. Old-cut shot references are removed from appearance prompts, repeat-only advice does not turn camera footage into a source graphic, and observed appearance notes from each finished preview survive later resumes.

The planner groups excerpts from the same original source and shares their exposure history between batches. A soft shortlist preference lets alternatives from other sources compete; it imposes no source-use cap and removes no usable media.

## Editorial drafts and comparison previews

An original director draft can be saved as `episodes/<name>-story.json` and selected with `editorial_draft` in a production request. Gemini performs one bounded spoken edit. Five chapters stay within the narration intake, with concrete incidents and a definite ending.

For an editorial rewrite, `retain_reviewed_media: true` keeps existing local pictures and first source observations; it does not inspect downloaded clips again. `refresh_footage: true` and `broaden_sources: true` request additional YouTube and archive research. Useful broader footage remains available and is ranked against closer alternatives.

A request can use `phase: "preview"`, `preview_scene_count: 6` and `preview_full_research: true` to research the complete story before rendering its opening. Resume that checkpoint with `phase: "full"` to reuse the accepted writing, narration and source observations. The picture planner tracks still-image and footage use across batches, and the sourcing report records actual repeated-image exposure. Variety is a preference among useful alternatives.


A failed picture-plan response retries its output format and retains completed batches. `reuse_catalogue: true` supports a render-only retry using the saved media catalogue. Optional `scene_asset_orders` maps scene IDs to selected library IDs for explicit director edits. Exhausted clips prefer the edit’s chosen pictures, while broader source alternatives remain available. Compact upload descriptions retain their complete introduction.

## Earlier productions

The test workflow checks source selection, broad acceptance, comparative ranking, checkpoint reuse, real FFmpeg composition, audio mixing and complete exports using synthetic transport fixtures. These tests do not certify live Gemini quotas, universal download access or viewer retention.

Earlier Ethiopia productions and measurements are recorded in [VALIDATION.json](../VALIDATION.json). They were produced under previous policies and do not measure the new selection behavior.

- [Accepted 9:07 Ethiopia narration and script](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/46304644250/artifacts/15327553531): 1,517 words, Charon, Gemini 3.8 Flash TTS; all 24 scenes passed speech-completeness checks.
- [Latest 9:08 review under the previous strict policy](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/46412636044/artifacts/15378735170): 29.5 seconds of moving footage. It remains an explicitly marked review.
- [Previous actual search terms](../reports/ethiopia-search-terms-before-contextual-fallback.md). New production artifacts include the current query plan and search outcomes.

## Doodle explainer videos

A separate **[Create a doodle explainer](https://github.com/justsomeoneretarded/history-of-countries/actions/workflows/explainer.yml)** workflow accepts a title, brief, runtime and narrator. Gemini writes the explanation and plans original ink drawings; a CPU renderer animates characters, diagrams and arrows at 1080p/30 fps. It uses the existing Gemini secret and voice selection, with no YouTube downloading or video-generation credits. Download the **explainer-video** artifact for the MP4, thumbnail, captions and upload text. See [inputs, checkpoints and verification](doodle-explainer.md).
