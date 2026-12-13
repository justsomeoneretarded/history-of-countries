# Narration and date-text validation

The [completed video and upload package](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/49087360427/artifacts/16665952701) is **9:02** (541.833 seconds). [Production 49087360427](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/49087360427) completed successfully with 1,325 written words, Gemini 3.6 Flash editing and a complete Orus / Gemini 3.8 Flash TTS narration.

This revision addresses how people and time are introduced and spoken. Footage relevance is outside its scope.

## Spoken and written references

People are introduced with an established role, aliases or royal names are linked, and later references use an unambiguous shorter name. Regnal numerals remain where the source deliberately uses a formal name or where different rulers share a name. The consistency pass does not append a full royal title to every mention.

The source-guided cleanup restores short references already used in the accepted story. It retains the first formal introduction and original naming events, protects distinctions such as Henry IV versus Henry V, excludes non-person numerals, and preserves letter surnames such as Malcolm X. The opening gets a calendar bridge only when an explicit scene year is already supplied and no year is spoken.

| Written | Prepared speech |
| --- | --- |
| Menelik II, formal introduction | Menelik the Second |
| Menelik, later reference | Menelik |
| Yohannes IV, formal introduction | Yohannes the Fourth |
| in 1905 | in nineteen oh five |
| March 1896 | March eighteen ninety six |

Caption timing maps expanded speech back to the written tokens. A single written year or numeral covers its complete spoken span. Names keep their canonical spelling. Date labels use compact calendar notation, consistent range dashes and era markers. The video retains its minimal date overlay; no name cards or channel branding were added.

Gemini voice direction now asks for connected conversational phrasing, brief pauses at changes of thought, restrained irony and no clipped or roll-call delivery. The accepted narrator remains Orus.

## Picture preservation

The exported audit confirms all **133 picture choices in the same order**, unchanged source starts and unchanged playable video intervals. The source catalogue and its first observations remain unchanged. New searches: **0**. New source inspections: **0**. The accepted thumbnail is unchanged. All 133 final-shot midpoint frames were inspected for date-label formatting, with no relevance revision.

The same source-time windows follow the revised speech through playback timing. Still-image holds can change duration while the complete image stays static. Narration is never time stretched. The accepted thumbnail is retained, and chapter timestamps and captions follow the new narration.

The audit distinguishes a still-image hold from a playable video interval. It checks source starts and video spans without treating a longer still hold as a different excerpt. No footage search, source inspection or relevance ranking runs.

## Tests and real output

[Current CI](https://github.com/justsomeoneretarded/history-of-countries/actions/runs/49088220524) passed **431 tests in 73.25 seconds**. The production also ran all 431 tests before provider calls. The latest cleanup removes the saved episode-specific repair request and its automatic push trigger; the runner takes explicit workflow inputs.

Regressions cover calendar years, month/year references, ranges, decades, quantities, ordinal names, ambiguous ruler names, letter surnames, caption timing, stale emphasis metadata, bounded speech requests, cached edits, source-window preservation and actual FFmpeg exports.

An earlier live edit exposed stale emphasis phrases after wording changed; those entries now follow the new narration without changing scene IDs or source bindings. Cosmetic contraction-only edits receive one bounded repair rather than being accepted as a substantive reference fix.

The completed December 8 pass linked the identities but repeated “Menelik II” 24 times and “Emperor Yohannes IV” three times. Its sampled AAC review noted clipped/artificial pauses. It remained an intermediate comparison. The later consistency pass and voice direction address those observed issues.

The later script uses “Menelik II” **twice rather than 24 times**, preserving the first identity link and the royal-name change. “Emperor Yohannes IV” appears once rather than three times. Later passages use the established short names. The successful Gemini 3.6 response already followed this convention; the consistency pass supplied a safeguard and did not need to shorten this particular response.

The final MP4 passed 1920×1080 / 30 fps H.264 video, stereo AAC audio, transcript-completeness and timing checks. No final black intervals were detected. Audio measured **−16.05 LUFS / −2.75 dBTP**. Minimum chapter speech coverage was 96.41%, with minimum precision 96.09%.

The actual opening, middle and ending AAC samples were assessed: **7/10 naturalness, 8/10 clarity and 7/10 rhythm**, with no overacting. The review still noted slightly mechanical phrasing between some sentences. These sampled ratings equal the earlier pass; they do not establish an overall voice-quality improvement. The demonstrated change is clearer identity/time wording and fewer repeated formal names.

A written chapter whose prepared speech exceeds the existing 450-word request budget is split into bounded requests with the same narrator, then verified as a complete chapter. No words are dropped and no voice changes mid-chapter. Live generation here covers Orus; shared preparation for the imported reference voices is covered by transport tests, not a fresh voice benchmark.

## Runner and evidence

Use [Revise narration and date text](https://github.com/justsomeoneretarded/history-of-countries/actions/workflows/narration-text.yml) with a saved full-video run and voice **keep**, or choose another narrator. Optional editorial notes identify confusing references. The runner has no saved topic-specific request and runs only from explicit workflow inputs. An optional completed-picture run supports recovery from an interrupted language edit.

The video package contains the finished MP4, thumbnail, title, description, captions, before/after narration, prepared spoken inputs and preservation checks:

- `reference-edit.json`: wording changes, actual editor model and reference-consistency changes.
- `spoken-reference-inputs.json`: written text, prepared speech and displayed date labels.
- `text-only-edit-checks.json`: picture order, source starts, video windows and unchanged source observations.

Sampled listening and transcript checks do not establish every pronunciation or audience retention. This work does not add a script fact-approval stage or certify historical claims.
