# Doodle explainer workflow

Open **Actions → Create a doodle explainer → Run workflow**. Supply a title and a short brief, choose a voice, and set the target length between 0.5 and 10 minutes. Phrase captions and a quiet original instrumental bed are optional. The existing simple-documentary runner remains separate.

The workflow uses the existing Actions secret **gemini_api_key**. It requires no YouTube cookies, footage downloads, image-generation subscription, video-generation credits or GPU.

## Production

1. Gemini writes an original five-part explanation: Hook, Roots, Catalyst, Turning Point, Aftermath. The chapter names are internal. Definitions, comparisons and examples follow the subject supplied at runtime.
2. The existing narrator system records bounded chapters, checks spoken completeness, aligns written names and dates, and masters the voice. Automatic narration uses the repository's measured winner and whole-episode fallback. All three Top10 reference voices remain selectable.
3. Gemini plans drawings for roughly 3–6-second beats using actual narration timing. It chooses people, objects, sparse labels, relationships and layouts. Custom drawings are restricted numeric vector-path data, never executable SVG or code.
4. A CPU renderer builds original antialiased ink illustrations. Character joints, eyes, gestures, book pages, clock hands and arrows animate independently. Strokes and positions remain stable between frames. There is no artificial camera shake.
5. FFmpeg encodes 1080p, 30 fps H.264 video and stereo 48 kHz AAC audio, with fast-start MP4 metadata. Music is locally synthesized, quiet and ducked under speech. The final soundtrack targets −16 LUFS.
6. The package includes final.mp4, thumbnail.jpg, title.txt, description.txt, script.txt, captions.srt, storyboard.json, technical quality evidence and contact sheets. Video frames contain no added branding or source references.

Text planning uses the existing free-model routing and shared minimum 65-second pacing. Narration uses the existing Gemini TTS policy. The renderer does not call a video-generation API. Actual quotas and provider availability still govern completion.

## Recovery

Select an earlier **explainer** run ID in resume_run. The explainer-checkpoint artifact contains accepted writing, provider caches, narration and completed shot renders. Matching work is reused; an interrupted shot is never published as complete. A narrator change reuses the story but records new speech. A changed subject or brief receives a new writing fingerprint.

A push changing exactly one JSON file under production/explainers also starts this workflow. Requests use:

    {
      "title": "A subject or question",
      "brief": "The audience, explanation, distinctions and ending to cover.",
      "minutes": 8.75,
      "voice": "auto",
      "captions": "phrases",
      "music": true,
      "resume_run": ""
    }

Names, beliefs, countries, events and assets are not embedded into the engine. Reusable drawing primitives and layouts form a visual vocabulary; Gemini chooses the composition from each script.

## Verification limits

Offline tests cover visible drawings, independent motion with a stable frame, complete timeline coverage, caption spelling, safe input handling, resume behavior, actual MP4 encoding and audio mastering. Technical success does not establish historical accuracy, audience retention or a human preference for every illustration. The provided reference guided the broad hand-drawn genre; its characters, jokes and branding are not reused.

## Under-length chapter recovery

The writer measures actual words and reports the exact failed check. A short chapter receives additions placed between its saved passages, with the measured shortfall and a per-passage budget supplied to Gemini. Existing text is retained. Each useful addition is checkpointed immediately, so a later quota stop does not lose it. Failed correction candidates and their diagnostics are saved separately. Long passages can be divided without changing spoken words. The original writing fingerprint remains valid, so existing outlines and accepted chapters survive this correction.

The regression suite includes the actual failed 126-word chapter against its 303-word target. It checks expansion without rewriting, resume without new calls, retained partial additions after a provider stop, and explicit failure counts.

## SVG recovery and production stages

Custom drawing data supports standard numeric SVG commands, including T/S shorthand curves, H/V segments, and elliptical arcs. The renderer never evaluates SVG scripts or external references. The regression suite includes the exact valid shorthand curve that previously stopped a live diagram batch.

Diagram correction preserves accepted beats and sends only failed beats back to Gemini. Diagnostics identify the beat and underlying parser error. A final bounded repair can choose built-in drawing components for a difficult custom sketch. Successful script, narration, and prior diagram batches remain cached.

Actions now shows separate writing, narration, illustration planning, and rendering steps. Each step reuses completed work. The final technical report is included in the artifact and printed in the job log; a queued or running job is not a completed production check.
