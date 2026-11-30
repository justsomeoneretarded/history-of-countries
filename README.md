# History of Countries

The runner accepts a title, short brief and voice, then creates a documentary from narration, real images and useful footage.

Current footage policy: one generous source review; no licence screening, access preflight, exact-date or sentence-match gates, or second downloaded-clip inspection. Useful context stays eligible. When several clips can serve a passage, the editor ranks exact-event footage first, then the same people/subject, related context, and general scenery. Ranking never becomes an acceptance threshold. Coverage is reported without blocking completion at a fixed percentage. Download/decoding failures and actual GitHub/API resource limits still apply.

Searches are generated from each script, with many specific and broader subject variants. No country- or event-specific acceptance exceptions are used. Images remain whole, with subtle side fill when needed; narration and source audio remain separate.

# History of Countries

Give GitHub Actions a **title and short brief**, choose a Gemini voice, and download a complete history video with its YouTube thumbnail, title, description and subtitles.

The production style is **real historical images and footage, natural storytelling, clean cuts and minimal text**. Source images remain whole and keep their proportions. Widescreen sources are preferred; occasional portraits use subtle side fill. There are no character animations, animated maps, artificial image pans or zooms, branding overlays or chapter cards.

## Run a video

1. Add the repository Actions secret **gemini_api_key**.
2. Open **Actions → Create a simple history video → Run workflow**.
3. Enter the title and brief. Charon is the default narrator. Choose **auto** to compare actual Puck and Charon recordings for intelligibility, naturalness and delivery.
4. Download **countries-video** after a successful full run. A finished full export has **upload_ready: true** in delivery.json.

Use final.mp4, thumbnail.jpg, title.txt, description.txt and captions.srt for YouTube. The runner does not publish to YouTube.

The default target is 8.75 minutes; supported targets are 0.5–10 minutes. A preview contains the first three consecutive scenes and is explicitly marked as a preview. Choose **voice** for a complete, verified narration master (`narration.m4a`) without waiting for footage or rendering; it is labelled as audio, not a finished video.

## Story and voice

The five internal chapters are Hook, Roots, Catalyst, Turning Point and Aftermath. Narration starts inside a consequential event, follows decisions and consequences through the centuries, and pays off the opening at the end. The writer rejects repeated padding without forcing every paragraph into the same short-sentence pattern.

The refined Ethiopia production has a complete original director's draft in episodes/ethiopia-story.json. Gemini makes one bounded edit for spoken language; the chronology, scene IDs, source metadata and chapter intake limits remain fixed. Other subjects use the Gemini chapter writer and the same narration style.

Gemini 3.8 Flash TTS records complete chapters, with no more than 450 words in one intake. If its free daily quota is exhausted, an unrecorded chapter can use the verified free Gemini 3.8 Flash Lite TTS variant with the same prebuilt voice; accepted chapters remain intact. Transcript-assisted checks verify spoken completeness and split recordings only between words. The recording is never sped up or stretched to reach a target duration.

Chapter-level audio processing uses a 70 Hz high-pass, gentle presence EQ, light compression and measured normalization. Licensed instrumental music is ducked beneath speech, with silence for difficult passages. The final mix targets −16 LUFS and −1.5 dBTP. Opening, middle and ending excerpts from the actual final soundtrack receive an additional Gemini listening report when available.

## Pictures, editing and text

- The entire foreground image is contained in the output frame, preserving its edges and aspect ratio.
- Cuts follow phrase endings or pauses where possible, usually every 3–6 seconds.
- Consecutive excerpts advance through the original footage instead of replaying its opening. A short approved excerpt can finish with an approved still within the same spoken cue, preserving real playback speed and exact audio duration.
- The only regular overlay is a small, high-contrast date in a consistent corner.
- Subtitles are supplied separately as SRT; words do not flash over the picture.
- The ending holds briefly after the last line, with no padded credits or subscription screen.

Real media comes from identified Internet Archive newsreels, Wikimedia Commons, museum open-access collections and optional reusable YouTube clips. Every work retains its provenance and license. A modern view of a surviving place is distinguished from contemporary evidence of a historical event.

YouTube discovery requires an explicit Creative Commons attribution license plus matching subject and date. Optional source URLs can be supplied in the workflow. media-discovery.json reports what was actually selected; unavailable or unsuitable clips are not substituted with unrelated material.

## What creates each part

| Part | Tools and models |
| --- | --- |
| Research and chapter writing | Source extracts, Gemini 3.1 Flash Lite |
| Ethiopia spoken edit | Original director draft, Gemini 3.5 Flash Lite |
| Narration | Gemini 3.8 Flash TTS; free Flash Lite TTS quota recovery; selectable prebuilt voices |
| Voice comparison | Actual recordings, faster-whisper completeness checks, Gemini 3.5 Flash Lite listening |
| Media order | Gemini 3.1 Flash Lite using compact approved-media IDs and word-timed cues |
| Images and editing | Pillow, FFmpeg; no generated animation |
| Audio | FFmpeg mastering and ducking, licensed Scott Buckley instrumentals |
| Thumbnail and upload text | Authentic image composition, Pillow, Gemini 3.5 Flash Lite |
| Delivery checks | Full media decode, frame/audio timing, loudness, speech, framing and package limits |

Source components and their pinned revision are listed in REUSED_FROM.md.

## Free-tier operation and recovery

These are application guardrails, rather than universal provider quotas:

- Requests start at least 65 seconds apart, with bounded network retries.
- The input guard is approximately 40,000 tokens; media ordering allows 14,000 output tokens, including model reasoning.
- Accepted writing, voice takes, alignments and rendered clips are checkpointed.
- The main TTS model reported a 10-request daily free limit for this key on 27 November 2026. Quotas vary by model/project. Accepted work is preserved when quota stops generation.
- Optional editing or metadata requests can use the approved local material when unavailable.
- No paid model fallback is used.

To resume, provide the saved run ID and countries-checkpoint in the workflow. A History-of-X director-audio checkpoint can also be imported. To combine finished narration with newer research, also provide **footage_resume_run**: only media is merged from that footage-research artifact, preserving accepted writing, recordings and their ledger. Animation programs are omitted.

## Output and verification

A full export is 1920×1080 at 30 fps, H.264 video and AAC stereo audio. Delivery includes the MP4, thumbnail, title, description, captions, script, full credits and measured reports.

The test suite verifies transport and editing contracts, including footage-selection and sourcing failures. Tests encode and inspect actual media using synthetic fixtures. They verify transport and editing contracts, not human pronunciation or audience retention. Real productions also record speech-completeness measurements, actual voice comparisons and sampled listening observations.

The previous Ethiopia edition completed successfully on **27 November 2026**: **9:02, 1920×1080 at 30 fps, Charon narration**, and a 1,488-word original story. All **91 tests** and full output checks passed.

- [Download the previous 9:02 export and its upload files](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/46054314537/artifacts/15226312314).
- [Inspect the successful full production](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/46054314537).
- [Run another video](https://github.com/justsomeoneretarded/history-of-countries/actions/workflows/video.yml).

The export contains 126 phrase-aligned cuts, whole source images with no artificial camera motion, 45 image sources and one archive-video excerpt. No YouTube clip was selected. The final AAC soundtrack measured −16.05 LUFS and −2.56 dBTP, with no detected black gaps. The 74-character title, 4,870-character description and thumbnail passed upload-package limits.

Gemini listened to actual opening, middle and ending excerpts: naturalness 8/10, clarity 9/10, rhythm 8/10, with no overacting. It noted occasional mechanical cadence and minor room-tone variation. These are model observations on sampled audio, not a claim of perfect speech or audience retention. Measured reports are recorded in [VALIDATION.json](VALIDATION.json).

For local use:

    pip install -e '.[alignment]'
    export GEMINI_API_KEY='your key'
    history-countries --title "The Entire History of Japan" --brief "Explain how rulers, trade and political reforms changed who held power."

FFmpeg and DejaVu fonts are required. The Actions workflow installs its system dependencies.

## Deep footage discovery and story revision

YouTube research now plans scene-specific queries in fair rounds: up to 400 queries × 8 results (3,200 result slots, versus 15 previously). These are capacity limits, not a promise of 3,200 distinct usable videos. Flat search is followed by up to 600 metadata inspections, Gemini screening in batches of at most 100 source records for likely real camera sources, and up to 24 actual Gemini video reviews. Metadata screening does not certify footage; the model must inspect the actual video before any interval is accepted. Only explicit reusable rights are accepted. Modern filming/upload dates are distinguished from the historical subject; modern views of named surviving places and objects can illustrate earlier history.

Gemini declares whether each timestamp is an original source second or local review-input second; only an explicit input index permits offset conversion. Gemini inspects several source windows and selects exact 3–30-second intervals tied to quoted narration. Slideshows, unrelated scenery, branding and period mismatches are rejected. Direct YouTube video input has a downloaded-preview fallback. If FFmpeg range downloading fails, a native whole-source download can be cut locally, capped at 60 minutes, 800 MB and five minutes of download time; full source movies are removed from the checkpoint afterward. Every newly acquired excerpt then receives a second check using its actual local video. Wrong source timecodes, branding, static images, heavy filters and generated imagery are rejected before that clip enters the catalogue. Search results, metadata, video decisions and accepted excerpts are checkpointed. Hosted-runner extraction failures and quota exhaustion remain explicit in discovery reports.

Before narration, an optimistic supply check stops a full production when the acquired clips cannot possibly meet the footage requirement, saving TTS quota. It preserves writing and media with a `sourcing-preflight.json` report. The default full production requires at least 25% actual moving-footage time in the edited timeline when YouTube research is enabled. A film below that level remains a saved draft with `upload_ready: false`, a `needs_sourcing` status and an explanatory sourcing report. Repeated-image holds and excessive frame fill are reported separately. The previous 9:02 Ethiopia export does not meet this new footage standard.

The writing direction now establishes understandable stakes before unfamiliar names, builds sequences around consequential choices, varies sentence rhythm, and cuts repeated abstract summaries. The Ethiopia director draft has also been rewritten. Source evidence and the November 2022 endpoint remain part of the writing input; this adds no manual factual-approval stage.

Use **Rehearse story and deep footage research** in Actions to test writing and sourcing without spending TTS quota or rendering a final film. Its artifact contains the script, a candid model comparison for Ethiopia, discovery records, inspected excerpts and a contact sheet. It is a research rehearsal, not an upload-ready video.

Budget settings: `YOUTUBE_SEARCH_QUERIES`, `YOUTUBE_RESULTS_PER_QUERY`, `YOUTUBE_METADATA_LIMIT`, `YOUTUBE_REVIEW_LIMIT`, `YOUTUBE_MAX_CLIPS`, `YOUTUBE_SEARCH_SECONDS`, `YOUTUBE_TOTAL_SECONDS` and `FOOTAGE_MIN_FRACTION`. Search uses two workers; Gemini remains serial with the existing minimum 65-second pacing, model-specific ledger and free-tier guardrails. The full discovery stage has an 80-minute process budget; cached work makes retries cheaper. No paid provider or secret beyond `gemini_api_key` is required.

## Download route reused from Top10-Movies

Both production and research prepare Node 22, the bgutil proof-of-origin service, and an optional Cloudflare WARP SOCKS route. The public route that succeeds is reused for later metadata and downloads. SOCKS downloads use yt-dlp's native downloader and local FFmpeg cutting. WARP helpers are pinned and checksum checked. Optional `YOUTUBE_COOKIES` are read only into a private temporary file, outside checkpoints; no additional secret is required for the guest WARP route. Direct licensed archives remain available when neither public route works.

The [28 November 2026 fresh-download check](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/46177384089) loaded the private cookie session and acquired both tested 10-second YouTube excerpts through WARP. It discarded prior probe outputs before testing. One source advertises a 206 MB 720p stream, above the old 180 MiB cap. Native format selection, retries and the 800 MB cap now match Top10's approach. This verifies two real acquisitions, not universal availability. Sourcing and footage-coverage checks still determine whether an actual edit is ready. The text-call application guard allows up to 48 calls per model per Actions run. Imported request history still enforces pacing and remains auditable, but older runs do not consume the new run's work budget. This is separate from provider daily quotas: a Gemini daily-quota response stops generation with preserved checkpoints, and retries never switch to a paid model.

A new research attempt preserves hash-verified excerpts for the exact same script when the hosted runner cannot access YouTube. Access checks try up to three supplied or previously acquired sources. A single restricted video does not establish a runner-wide block. Actual-excerpt verification is still required for retained candidates.

Latest verification on **30 November 2026**: [191 tests passed](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/46411159847). This includes real AAC export, complete review-cut rendering, separate narration/footage checkpoint recovery, narration relevance, bounded download retries and 3:2 video previews.

The [resumed YouTube scan](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/46301901500) inspected **456 metadata records** from 531 unique candidates and retained prior work. The shortlisted new clips could not be downloaded, while the acquired Gondar and processed Aksum clips failed the actual-excerpt check. Download compatibility on two earlier sources does not establish universal access.

The [audio-guided archive run](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/46305011406) found the previously missed 1941 return-to-Ethiopia passage. Its five excerpts total 33 seconds before the newer narration-relevance check. Long newsreels can now use timed audio search hints or documented candidate windows, followed by Gemini inspection of the actual source. Audio hints and external shot indexes never establish a visual fact. Archive selection compares real dimensions across MP4, MPEG, WebM and other supported containers instead of assuming an MP4 is the best copy.

The **1,517-word revised Ethiopia narration is finished**: **9:07, Charon, Gemini 3.8 Flash TTS**, all 24 scenes verified, with no time stretching. The 48 kHz stereo AAC master measured −16.36 LUFS and −4.19 dBTP. Gemini's sampled listening assessment was naturalness 9/10, clarity 10/10 and rhythm 9/10, with no reported issues. Those are model observations, not measured retention or a guarantee of perfect pronunciation.

- [Download the new narration master and script](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/46304644250/artifacts/15327553531).
- [Inspect the narration production](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/46304644250).
- [Download the completed 9:08 review cut](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/46308519079/artifacts/15329745958).

The complete revised film finished successfully: **9:08, 1080p30, 57 images and six video excerpts**, with no unchanged-image holds beyond ten seconds. The actual edit contains 25.7 seconds of moving footage (4.7%), so it remains a **review cut**, with further sourcing in progress. The final mix measured −16.05 LUFS and −2.54 dBTP. Sampled Gemini assessment of that mixed soundtrack was 7/8/7 for naturalness/clarity/rhythm, with some mechanical cadence noted; the separate narration-only assessment above does not replace this mixed-track result. A production request with `review_cut: true` can export `review.mp4` despite insufficient footage; its delivery report remains `upload_ready: false`. The regular full runner retains its sourcing gate. [VALIDATION.json](VALIDATION.json) separates narration, footage research and the historical 9:02 baseline.


### Footage search order

Each scene gets many short searches for its actual subject: a ruler alone and aliases; a battle; country + army; famine with and without a year; and related events. The production budget is 400 queries, up to eight results each, with a bounded 24-source actual-video review pass. Gemini adds twelve subject variations per scene. General landscapes and daily-life footage occupy the final search slots and are a last resort.

The editor prefers exact subject/event footage, then related subject/event footage, then general context, then whole still images. Different-year footage can illustrate the same subject: an Ethiopian famine from another year can provide famine context. Inspection records its real source period and a concrete relationship to the spoken passage, while exact-event claims retain their stricter date checks. All accepted excerpts still receive an actual downloaded-clip visual inspection.

The previous [200 YouTube search terms](reports/ethiopia-search-terms-before-contextual-fallback.md) are preserved for comparison. Every research artifact includes `footage/search-terms.json` with the actual saved query plan and `search_tier` for the new searches.

Video downloads also include `search-terms.txt` grouped by scene and `search-terms.json` containing the saved plan alongside recorded provider search outcomes. A planned query is not reported as executed unless an outcome was recorded.

A failed YouTube player preflight no longer cancels public search. Metadata and downloads try the configured routes per candidate. If a known CC BY YouTube work cannot be downloaded, the runner can use an explicitly reusable public Internet Archive copy, retaining both source URLs and the archive copy's actual creator and license. Actual downloaded pixels still need verification. The source-origin report distinguishes discovery from transport through acquisition records.

Actual-excerpt review first watches the video and sampled frames without seeing the proposed subject or narration. A separate text pass compares that independent observation with the proposed shot and spoken idea. Obvious physical contradictions and overlapping source intervals are rejected. This permits broader relevance while keeping picture descriptions grounded in the acquired file.

A production that references an in-progress `footage_resume_run` waits for that research to finish before importing its artifact. Forced research resumes advance to unreviewed sources, keep a few promising acquisition retries, and retain negative review history even when the prior batch acquired no clips. Production reuses completed actual-excerpt reviews only for the same accepted script and hash-verified files.

Metadata retrieval has its own 900-second cap and also reserves part of the remaining YouTube budget for camera screening and actual-video inspection. A slow metadata phase therefore cannot consume the entire source-review window. Research jobs allow up to 180 minutes and complete-production jobs up to 240 minutes, including dependency waits, source checks and artifact uploads. These are application ceilings, not Google quota promises. Completed failure/timeout checkpoints can be imported and revalidated; cancelled research is not automatically continued.
