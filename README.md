# History of Countries

Makes narrated history videos with GitHub Actions. There are two kinds:

| Workflow | Makes | Pictures |
| --- | --- | --- |
| **Create a simple history video** (`video.yml`) | A documentary about a country, person, battle or company | Real photos and footage |
| **Create a doodle explainer** (`explainer.yml`) | An explainer about an idea or debate | Original hand-drawn style illustrations |

Both write an original script with Gemini, record narration, and give you an MP4 with a thumbnail, title, description and captions. Nothing is uploaded to YouTube for you.

## Before the first run

Add the Actions secret `gemini_api_key` (Settings → Secrets and variables → Actions). For footage downloads you can also add `YOUTUBE_COOKIES`.

## Make a documentary

1. Open **Actions → Create a simple history video → Run workflow**.
2. Fill in:
   - **title** and **brief**: what the video is about and where it should end.
   - **voice**: `auto` uses Orus (Gemini), with a reference voice as backup.
   - **minutes**: target length, 0.5–10.
   - **phase**: `full` for the whole video, `preview` for the first three scenes, `voice` for narration only.
   - **fact_check_strict**: tick to stop before narration if the script has a date or name that no source mentions (see below).
3. Download the **countries-video** artifact when it finishes. Upload `final.mp4`, use `thumbnail.jpg`, `title.txt` and `description.txt`, and add `captions.srt` as subtitles.

To continue or fix an earlier video, enter its run ID in **resume_run**:

- tick **refresh_footage** to look for new footage but keep the script and narration;
- tick **reuse_accepted_narration** to re-edit only the pictures (no new writing, narration or searches);
- leave both unticked to continue a stopped run from where it got to.

A full run can take several hours, and the free Gemini quota (about 20 requests a day for Gemini 3.6 Flash) can stop it partway. Everything finished is saved; run again with the same `resume_run` after the quota resets.

## Make a doodle explainer

Open **Actions → Create a doodle explainer → Run workflow**, enter a title, brief, length and voice, and download the **explainer-video** artifact. See [docs/doodle-explainer.md](docs/doodle-explainer.md).

## Advanced options: request files

Everything above can also be set in a JSON file under `production/requests/`, along with options that are not on the Run workflow form (for example `review_cut`, `youtube`, `visual_mode`, `preview_scene_count`, `footage_resume_run`, `source_windows_run`, `youtube_review_limit`). **Committing a changed request file to `main` starts a production run straight away and spends quota.** Doodle explainers work the same way with `production/explainers/`.

```json
{"title": "The History of Stalin", "brief": "From Georgia to the Kremlin...", "voice": "auto",
 "minutes": 8.75, "phase": "full", "resume_run": "", "fact_check_strict": false}
```

## What the pipeline checks

- **Fact check (dates and names).** After the script is written, and before any footage search or narration, every year (including BC/AD dates and decades) and every multi-word name (such as "Haile Selassie") is looked up in the stored research sources. The result is `fact-check.json`. Each item is *supported* (in a cited source), *in_other_source*, or *unsupported*. By default it only warns. With `fact_check_strict` the run stops instead, before spending narration quota. It does not check claims, only dates and names, so read the script before publishing.
- **Pictures that match the narration.** When the narration names someone or something and the planned picture shows it, the editor keeps that picture rather than swapping in moving footage that shows neither the name nor the event. Among similar footage, a clip that shows a spoken name wins.
- **Dates on screen.** The small date in the corner appears over photos chosen for the passage and over footage of the same event or subject. It is left off broad context footage from another time, so old or later film is not labelled with the wrong year.
- **Footage measures.** `sourcing.json` reports `source_video_fraction` (everything inside video files, including stills and title cards) and `reviewed_camera_footage_fraction` (only shots the source review classed as filmed camera footage).
- **Technical checks.** 1080p/30 fps H.264, stereo AAC at about −16 LUFS, no black gaps, complete narration.

## Known limits

- Footage is found on YouTube and in public archives. Licences are recorded when available but not screened; YouTube uploads of other people's footage can receive Content ID claims.
- Sources for the script are Wikipedia articles. Automated checks do not establish historical accuracy, picture identity or audience retention.
- The saved Ethiopia episode ("The Entire History of Ethiopia") still uses its hand-written story outline. Every other title, including other Ethiopian subjects, is researched and written the same general way.

## Repository layout

- `history_of_countries/`: the pipeline. `runner.py` runs a documentary, `doodle_runner.py` an explainer.
- `production/requests/`, `production/explainers/`: saved request files.
- `docs/HISTORY.md`: detailed design notes, measurements and links to earlier runs (the previous README).
- `docs/retired-workflows/`: diagnostic workflows no longer listed in Actions.
- `tests/`: run with `pip install -e '.[test]' && pytest -q`.
