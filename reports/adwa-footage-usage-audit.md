# Why Adwa still uses only 38% source video

Audited the actual 8:14 render in [run 47401412195](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/47401412195), its saved source/search reports, the original research logs and the current code. This audit adds reports only.

**The largest cause was the final editing configuration I chose.** It explicitly assigned 73 of 117 cues to still images and 44 to video. The renderer preserves those choices, including when other related footage remains available. Source acquisition also fell short of the breadth implied by the headline search count.

Audited code snapshot: `71e31894f3ed542a59794e54b4b52a903ee0686d`.

## Actual exposure

| Measure | Actual result |
| --- | ---: |
| Finished film | 494.3 seconds |
| All source-video exposure | 188.1 seconds / 38.0% |
| Still-image exposure, including ending hold | 306.2 seconds / 62.0% |
| YouTube footage within the finished film | 74.1 seconds / 15.0% |
| Selected video excerpts | 16 |
| Selected YouTube excerpts | 8, from 3 source videos |
| Planned cues assigned to images / video | 73 / 44 |

The 38% figure combines YouTube, Internet Archive and Commons video. It measures edited exposure to video-file assets, not continuous pixel motion.

## 1. The final cut was locked to a still-heavy plan

The production request contains `scene_asset_orders` for all 24 scenes. [The director override helper](https://github.com/justsomeoneretarded/history-of-countries/blob/main/history_of_countries/runner.py#L112) compiles them with `respect_choices=True`. [The renderer](https://github.com/justsomeoneretarded/history-of-countries/blob/main/history_of_countries/planning.py#L346) preserves planned stills; its automatic motion-preference branch requires `not respect_choices`. Its preferred moving pool also comes from clips already selected in the plan.

Consequently, `visual_mode: footage_first` does not automatically replace those 73 image assignments with broader related footage. Changing queries or refreshing downloads while retaining all 24 overrides will preserve a still-heavy edit unless the picture plan is regenerated.

The Article 17 and treaty-rejection passages have **42.2 seconds with no video**. The final 27.1-second passage uses only 5.2 seconds of video. These are editing assignments, rather than proof that broader contextual footage was unavailable.

The selected 16 video excerpts contain 322.2 seconds in total. The edit uses 188.1 seconds and leaves 134.1 seconds unused within those same files. Some of the remainder continues the same camera setup, so consuming every second would not automatically improve variety.

Previously accepted, unused candidates also include a 14-second military-convoy excerpt and a 20-second troops-in-trucks excerpt. They are examples of broader material omitted from the fixed plan, based on retained observations; no second clip inspection was performed for this audit.

## 2. Many searches fed a much smaller source-review process

| Acquisition stage | Recorded count |
| --- | ---: |
| YouTube queries attempted | 400 |
| Results requested per query | 8 |
| Search-result rows returned | 3,094 |
| Distinct candidate videos | 1,030 |
| Candidate metadata processed | 600 |
| Sources shortlisted for video review | 24 |
| Source reviews started / completed | 20 / 16 |
| Previously reviewed sources retained | 2 |
| Retained YouTube excerpts | 58, from 18 sources |
| Retained YouTube duration | 1,355.2 seconds |

Two-thirds of the result rows repeated a video already encountered. The production request explicitly set `youtube_review_limit: 24`, although the library default is 64. The live run also set `YOUTUBE_MAX_CLIPS=128`; with 58 retained clips, that clip-count ceiling was not reached.

The research budget was 4,800 seconds (80 minutes). The outer process allows another 120 seconds and actually returned `whole_discovery_deadline`. Three source inspections failed with `TransientAPIUnavailable`; their log messages say Gemini was unavailable after three attempts. With 20 starts, 16 completions and three recorded failures, one started review remained incomplete when the process was stopped.

The timeout includes searches, metadata triage, Gemini pacing, downloads and retries. Increasing only the number of query strings cannot bypass the 24-source selection and elapsed-time limits. [Limits](https://github.com/justsomeoneretarded/history-of-countries/blob/main/history_of_countries/footage_search.py#L21); [deadline wrapper](https://github.com/justsomeoneretarded/history-of-countries/blob/main/history_of_countries/youtube.py#L567).

## 3. The acquired YouTube material was concentrated in one uploader

| Uploader | Retained clips | Available seconds | Final selected seconds |
| --- | ---: | ---: | ---: |
| CriticalPast | 39 | 936.8 | 0.0 |
| British Movietone | 7 | 94.4 | 45.7 |
| Archival footage service | 3 | 179.0 | 0.0 |
| PublicDomainFootage | 1 | 19.0 | 0.0 |
| YouTube uploader | 8 | 126.0 | 28.4 |

CriticalPast supplied **39 of 58 YouTube excerpts and 69.1% of their duration**. The final edit uses none of them after the appearance cleanup. The saved creator note prioritizes alternatives to conspicuous central stock-preview marks. This was an editing preference, not a licence rejection.

The acquisition ranking gives titles containing `stock footage`, `raw footage` or `newsreel` a +22 source-priority bonus. The Gemini metadata-triage payload passes ID, title, a short description, duration and scene IDs, but omits uploader/channel. There is no publisher-diversity control in that shortlist. This helps explain how many searches still produced a concentrated library. [Ranking](https://github.com/justsomeoneretarded/history-of-countries/blob/main/history_of_countries/footage_search.py#L248); [triage](https://github.com/justsomeoneretarded/history-of-countries/blob/main/history_of_countries/footage_triage.py).

After removing the weak preview footage, I substituted too many stills and kept re-editing the retained library. The final request has `refresh_footage: false`, `broaden_sources: false` and `reuse_catalogue: true`. Later passes did not run a fresh YouTube replacement search.

The 4,055-second combined research total also includes source intertitles, filmed illustrations, community programmes, unrelated interviews and fiction excerpts. It should not have been presented as an equally useful supply of camera footage.

## 4. Query quantity concealed important gaps

All 400 query strings are distinct, but many are suffix/prefix variants of the same long seed. Under a simple audit rule, 210 match the first recorded query for their beat unchanged, with a suffix, or with `Battle of Adwa` prefixed. Seven contain immediate repeated tokens such as `footage footage` or `archive archive`.

At least 50 queries contain image-oriented markers such as photograph, portrait, document, painting or map. These can lead to illustrated explainers and still-image programmes when the objective is camera footage.

**There were zero searches containing Adowa, Adoua, Adua, Abyssinia, Abyssinian, Abissinia, Ucciali or Taitu.** No query explicitly sought the related 1935/1936 campaign. Some aliases are recognized by the metadata-ranking normalizer, but that did not put them into the executed search list.

Examples below are exact executed searches. The right column proposes query families to test; those suggestions were not executed during this audit.

| Exact query used | Shorter, more varied related searches to test |
| --- | --- |
| `Italian army night march mountains Adwa Eritrea old military column` | `Italian army Ethiopia`; `Italian soldiers marching`; `Abyssinian troops`; `Adua battaglia` |
| `Battle of Adwa Italian army night march mountains Adwa Eritrea old military column` | `Adowa battle`; `Abyssinia army`; `Italian invasion Ethiopia 1935` |
| `Treaty Wuchale Article 17 Amharic Italian document Ethiopia raw footage` | `Treaty of Wuchale`; `Ucciali treaty`; `Ethiopian diplomacy`; `diplomatic delegation newsreel` |
| `Ethiopian military supply pack mules grain market army camp archive archive` | `army pack mules`; `Italian army supplies`; `Ethiopian army camp`; `Ethiopia grain market` |
| `Francesco Crispi resignation Italy newspaper parliament Adwa defeat` | `Francesco Crispi`; `Italian parliament newsreel`; `Rome demonstrations`; `Italy political crisis` |
| `1896 battle infantry footage` | `Ethiopian infantry`; `Italian troops Ethiopia`; `Eritrean askari`; `Abyssinian war footage` |

These examples express the requested broader-subject strategy for this episode. They are not proposed hardcoded exceptions for Ethiopia or Adwa.

[All 400 actual YouTube queries, one per line](adwa-actual-youtube-queries.txt) · [Full recorded query ledger, with results and primary beat IDs](adwa-actual-search-queries.json).

## 5. Archive, Commons and image-search issues

The retained search history records 149 zero-result Archive searches out of 189, and 196 zero-result Commons-video searches out of 202. These totals include older searches and subsequent expansion.

An early executed Archive query required every word: `mediatype:movies AND "rugged" AND "Ethiopian" AND "mountain" AND "landscape" AND "night"`. It returned zero. Later code shortened queries, but recorded fragments such as `"Betul Ras"`, `"Baratieri Italian"` and `"fort Ethiopia"` were still poor search concepts. In contrast, the recorded `mediatype:movies AND "Ethiopian army"` query returned 24 candidates.

The image-search path also executed `Ethiopian logo`, `Rome logo` and `Baratieri logo`. `Ethiopian logo` returned five images and `Baratieri logo` returned two. [The code appends `logo` to repeated capitalized tokens](https://github.com/justsomeoneretarded/history-of-countries/blob/main/history_of_countries/media.py#L157), without establishing that the subject is a brand. This polluted the fallback-image pool and contributed to the unwanted graphics seen in earlier drafts.

## Other relevant limits and safeguards

Long-source inspection uses at most three 60-second windows, with chapter/guided windows when available. Missing duration metadata defaults to 210 seconds. Those are additional code-level coverage limits; the retained final reports do not quantify how many useful later moments they missed.

The source-review prompt is already generous: it does not require exact dates, named-person identification, literal sentence anchors, licence checks or a confidence threshold. The actual second-excerpt check is disabled. No selected-excerpt download failure is recorded in this research pass; the explicit failures point to Gemini source inspection and the overall deadline.

The `authentication_blocked_candidates` counter is assigned zero in the public-metadata path, so that field is not an independent authentication test.

The completion report has `coverage_is_informational: true` and a 25% informational threshold. Codec, timing and speech checks passing therefore did not establish a footage-dominant edit.

## Correction priorities

1. Regenerate the still-heavy picture plan after refreshing source supply; keep only deliberate short image anchors instead of locking every scene.
2. Preserve many queries per beat, but use genuinely different short subject/action/event families, historical aliases and original-language terms. Separate image requests from footage requests.
3. Pass uploader metadata into triage and rank publisher/camera variety, so acquisition does not depend mainly on one stock-preview channel.
4. Resume first-source research across the available candidate pool as free-tier quotas permit. Preserve pacing and checkpoints while allowing more independent sources to be reviewed.
5. Use broader related footage before falling back to a still, with an editorial footage target rather than a new hard eligibility gate.

## Per-beat final usage

Query counts below use the primary recorded beat ID; a shared query can support additional beats. Exposure is measured from the actual final timeline.

| Beat | Topic | Queries recorded | Video seconds | Passage seconds | Video share |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | Night march | 21 | 10.3 | 22.1 | 46.7% |
| 2 | Stakes and treaty | 17 | 5.2 | 19.0 | 27.1% |
| 3 | Italian ambitions | 17 | 4.3 | 18.1 | 23.6% |
| 4 | Signing Wuchale | 17 | 8.0 | 19.6 | 40.9% |
| 5 | Article 17 | 17 | 0.0 | 21.4 | 0.0% |
| 6 | Rejecting the treaty | 17 | 0.0 | 20.8 | 0.0% |
| 7 | Rifles and artillery | 17 | 13.6 | 18.0 | 75.9% |
| 8 | Coalition and Taytu | 17 | 7.4 | 20.1 | 36.6% |
| 9 | Italian advance | 17 | 14.3 | 24.1 | 59.3% |
| 10 | Amba Alagi | 17 | 11.4 | 21.5 | 53.0% |
| 11 | Mekelle and water | 17 | 5.1 | 19.4 | 26.2% |
| 12 | Food and logistics | 17 | 16.8 | 20.8 | 81.1% |
| 13 | Pressure from Rome | 17 | 8.3 | 19.9 | 41.9% |
| 14 | Terrain and the plan | 17 | 3.7 | 20.6 | 18.1% |
| 15 | Separated brigades | 17 | 10.8 | 18.5 | 58.2% |
| 16 | Albertone's brigade | 17 | 9.7 | 20.4 | 47.4% |
| 17 | Coalition in battle | 16 | 5.0 | 19.4 | 25.9% |
| 18 | Reserve and communications | 16 | 5.7 | 20.0 | 28.3% |
| 19 | Retreat | 16 | 13.4 | 20.3 | 66.3% |
| 20 | Defeat | 16 | 8.9 | 20.3 | 43.8% |
| 21 | Prisoners and aftermath | 15 | 12.7 | 22.6 | 56.3% |
| 22 | Crispi's fall | 15 | 3.6 | 19.2 | 18.9% |
| 23 | Peace settlement | 15 | 4.6 | 21.1 | 22.0% |
| 24 | Legacy | 15 | 5.2 | 27.1 | 19.2% |

Source files: the completed-render job's `output/countries/media-discovery.json`, `sourcing.json`, `timeline.json`, storyboard and the saved production request. Query/result counts describe recorded searches, not guaranteed useful footage. No source clips were reinspected and no production settings were changed by this audit.
