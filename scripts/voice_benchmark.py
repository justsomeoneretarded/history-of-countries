"""Generate matched real narration and compare anonymous recordings, without music."""
from __future__ import annotations
import argparse
import base64
import json
import os
import random
import shutil
import time
from pathlib import Path
from history_of_countries.core import ROOT, PipelineError, key, duration, save_json, read_json, ffmpeg
from history_of_countries import voices, narration
from history_of_countries.media_api import MediaAPI
from history_of_countries.narration_audio import master
from history_of_countries.speech import transcript
from history_of_countries.speech_verify import speech_check

GEMINI_CANDIDATES = ("Puck", "Algieba", "Iapetus", "Orus", "Charon")
DESIGN = ("An adult male storyteller with a warm, clear middle register and a neutral American accent. "
          "Conversational and alert, with subtle dry amusement, varied intonation and unforced pauses.")
REQUEST = ROOT / "production/voice-tests/latest.json"

def folder(root, name):
    return Path(root) / name.casefold().replace(" ", "-")

def source():
    data = read_json(REQUEST)
    text = data["text"]
    if not isinstance(text, str) or not 80 <= len(text.split()) <= 220:
        raise PipelineError("Use one matched 80–220 word benchmark passage")
    return text

def generate(name, root, api, recognizer, *, designed=None):
    destination = folder(root, name)
    destination.mkdir(parents=True, exist_ok=True)
    text = source()
    settings = voices.spec(name, designed=designed)
    signature = key("matched-real-voice-v1", text, {k: v for k, v in settings.items() if k != "reference"})
    record = destination / "candidate.json"
    if record.exists() and (destination / "sample.wav").exists():
        previous = read_json(record)
        if previous.get("fingerprint") == signature and previous.get("verification", {}).get("accepted"):
            return previous
    speaker = narration.adapter(api, settings, destination / "synthesis")
    try:
        raw = destination / "raw.wav"
        started = time.monotonic()
        metadata = speaker.speech(text, name, raw)
        elapsed = time.monotonic() - started
        measured, treatment = master(raw, destination / "mastering")
        shutil.copy2(measured, destination / "sample.wav")
        cues, words = transcript(measured, recognizer, "Menelik, Taytu, Adwa")
        verification = speech_check(text, cues)
        if not verification["accepted"]:
            from faster_whisper import WhisperModel
            secondary = WhisperModel("small.en", device="cpu", compute_type="int8", cpu_threads=2,
                download_root=os.getenv("HF_HOME", "work/models") + "/whisper")
            cues, words = transcript(measured, secondary, "Menelik, Taytu, Adwa")
            verification = {**speech_check(text, cues), "recognizer": "small.en"}
            del secondary
        seconds = duration(measured)
        data = {"name": name, "fingerprint": signature, "status": "generated", "text": text,
                "settings": settings, "provider": metadata["provider"], "model": metadata["model"],
                "seconds": seconds, "words": len(text.split()), "words_per_minute": len(text.split()) * 60 / seconds,
                "generation_seconds": round(elapsed, 2), "verification": verification, "mastering": treatment,
                "transcript": cues, "audio": str((destination / "sample.wav").resolve())}
        save_json(record, data)
        print("VOICE_CANDIDATE " + json.dumps({k: data[k] for k in (
            "name", "provider", "model", "seconds", "words_per_minute", "generation_seconds", "verification")}), flush=True)
        return data
    finally:
        speaker.close()

def recognizer():
    from faster_whisper import WhisperModel
    return WhisperModel("base.en", device="cpu", compute_type="int8", cpu_threads=2,
        download_root=os.getenv("HF_HOME", "work/models") + "/whisper")

def generate_gemini(root, api):
    listener = recognizer()
    for name in GEMINI_CANDIDATES:
        try:
            generate(name, root, api, listener)
        except (PipelineError, ValueError, OSError) as exc:
            destination = folder(root, name)
            save_json(destination / "unavailable.json", {"name": name, "error": str(exc)})
            print("VOICE_UNAVAILABLE " + name + ": " + str(exc), flush=True)
    try:
        design = api.design_voice(DESIGN, root)
        generate("Gemini custom", root, api, listener, designed=design)
    except (PipelineError, ValueError, OSError) as exc:
        save_json(Path(root) / "gemini-custom/unavailable.json", {"name": "Gemini custom", "error": str(exc)})
        print("DESIGNED_VOICE_UNAVAILABLE " + str(exc), flush=True)

def clean_scores(raw):
    result = dict(raw)
    for name in ("naturalness", "clarity", "rhythm"):
        value = result.get(name)
        if isinstance(value, str) and value.strip().isdigit():
            value = int(value)
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        if type(value) is not int or not 1 <= value <= 10:
            raise PipelineError("Invalid listening score: " + name)
        result[name] = value
    if type(result.get("overacted")) is not bool:
        raise PipelineError("Listening result omitted performance assessment")
    return result

def score(candidate):
    heard = candidate["listening"]
    pace_penalty = max(0., 135-candidate["words_per_minute"], candidate["words_per_minute"]-195) / 20
    return (3*heard["naturalness"] + 2*heard["rhythm"] + 2*heard["clarity"]
            - (5 if heard["overacted"] else 0) - pace_penalty)

def finalists(candidates):
    usable = [c for c in candidates if c.get("verification", {}).get("accepted") is True and c.get("listening")]
    winners = {}
    for provider in ("Chatterbox", "Gemini"):
        group = [c for c in usable if c["provider"] == provider]
        if not group:
            raise PipelineError("No assessed, complete speech from " + provider + "; do not activate a guessed winner")
        winners[provider] = max(group, key=lambda c: (score(c), c["name"]))
    return [winners["Chatterbox"], winners["Gemini"]]

def compare_pair(api, pair, reverse=False):
    ordered = list(reversed(pair)) if reverse else list(pair)
    schema = {"type": "object", "required": ["winner", "reason", "a", "b"], "properties": {
        "winner": {"type": "string", "enum": ["A", "B"]}, "reason": {"type": "string"},
        "a": {"type": "object", "required": ["naturalness", "clarity", "rhythm", "overacted"],
              "properties": {"naturalness": {"type": "integer"}, "clarity": {"type": "integer"},
                             "rhythm": {"type": "integer"}, "overacted": {"type": "boolean"}}},
        "b": {"type": "object", "required": ["naturalness", "clarity", "rhythm", "overacted"],
              "properties": {"naturalness": {"type": "integer"}, "clarity": {"type": "integer"},
                             "rhythm": {"type": "integer"}, "overacted": {"type": "boolean"}}}}}
    parts = [{"text": "Compare two anonymous recordings of the SAME documentary passage. "
        "Choose the better narrator for a conversational, compelling history film: natural phrasing and human-sounding "
        "prosody, clear intelligibility, unforced pauses, dry wit without acting too hard. Both have identical mastering. "
        "Do not infer identity or provider; do not prefer a gender or accent for its own sake. "
        "Do not review historical facts. Scores are integers 1–10. Describe concrete audible differences. "
        "First attachment is A, second is B. Return JSON."}]
    for label, row in zip(("A", "B"), ordered):
        path = Path(row["audio"])
        parts.extend([{"text": "Recording " + label},
                      {"inlineData": {"mimeType": "audio/wav",
                                      "data": base64.b64encode(path.read_bytes()).decode()}}])
    body = {"contents": [{"role": "user", "parts": parts}], "generationConfig": {
        "temperature": .15, "maxOutputTokens": 4000, "responseMimeType": "application/json",
        "responseJsonSchema": schema, "thinkingConfig": {"thinkingLevel": "LOW"}}}
    model = os.getenv("GEMINI_AUDIO_REVIEW_MODEL", "gemini-3.5-flash-lite")
    response = api.request(model, "models/" + model + ":generateContent", body, "text")
    result = json.loads("".join(p.get("text", "") for p in response["candidates"][0]["content"]["parts"]
                               if not p.get("thought")))
    if result.get("winner") not in ("A", "B"):
        raise PipelineError("Pair comparison omitted the winner")
    result["a"], result["b"] = clean_scores(result["a"]), clean_scores(result["b"])
    return {**result, "order": [row["name"] for row in ordered],
            "selected": ordered[0 if result["winner"] == "A" else 1]["name"]}

def assess_audio(api, audio, number, rate, destination):
    from history_of_countries.director_script import audio_review
    destination = Path(destination)
    start = len(list(destination.glob("invalid-listening-*.json")))
    for attempt in range(start, start + 2):
        raw = audio_review(api, audio, {
            "sample": "Anonymous " + str(number), "words_per_minute": rate,
            "format_attempt": attempt,
            "required_format": "Return actual numeric scores and a boolean overacted value, not a JSON schema.",
            "purpose": "Natural conversational history narration, no music. Judge audible qualities; "
                       "do not infer speaker identity, provider, gender preference or historical accuracy."})
        try:
            return clean_scores(raw)
        except (PipelineError, ValueError, KeyError):
            save_json(destination / ("invalid-listening-" + str(attempt) + ".json"), raw)
            print("VOICE_REVIEW_INVALID " + json.dumps(raw), flush=True)
            if attempt == start + 1:
                raise

def review(root, api):
    # This small score schema is reliable in native structured mode. Use REST
    # directly so an older installed SDK cannot rewrite multimodal fields.
    os.environ["GEMINI_SCHEMA_MODE"] = "native"
    api.use_sdk = False
    root = Path(root)
    candidates = []
    for path in sorted(root.glob("*/candidate.json")):
        data = read_json(path)
        # Artifact extraction changes paths; inspect the actual downloaded bytes.
        data["audio"] = str((path.parent / "sample.wav").resolve())
        if not Path(data["audio"]).is_file():
            continue
        candidates.append(data)
    random.Random(20261204).shuffle(candidates)
    assessed = []
    for index, data in enumerate(candidates, 1):
        if not data["verification"]["accepted"]:
            data["assessment_status"] = "incomplete_speech_excluded"
            continue
        review_path = folder(root, data["name"]) / "listening.json"
        if review_path.exists():
            heard = clean_scores(read_json(review_path))
        else:
            heard = assess_audio(api, data["audio"], index, data["words_per_minute"], review_path.parent)
            save_json(review_path, heard)
        data["listening"] = heard
        data["score"] = score(data)
        assessed.append(data)
        save_json(root / "assessment-progress.json", {"candidates": assessed})
        print("VOICE_ASSESSED " + json.dumps({"name": data["name"], "scores": heard, "score": data["score"]}), flush=True)
    pair = finalists(assessed)
    comparisons = []
    for reverse in (False, True):
        path = root / ("pair-reversed.json" if reverse else "pair-forward.json")
        result = read_json(path) if path.exists() else compare_pair(api, pair, reverse)
        save_json(path, result)
        comparisons.append(result)
    def final_points(candidate):
        votes = sum(row["selected"] == candidate["name"] for row in comparisons)
        combined = 0.
        for row in comparisons:
            side = "a" if row["order"][0] == candidate["name"] else "b"
            combined += score({**candidate, "listening": row[side]})
        return votes, combined, score(candidate), candidate["provider"] == "Gemini"
    primary, fallback = sorted(pair, key=final_points, reverse=True)
    selection = {"version": 1, "status": "measured", "primary": primary["name"], "fallback": fallback["name"],
                 "benchmark_run": os.getenv("GITHUB_RUN_ID", ""), "text_fingerprint": key(source()),
                 "method": "Matched real audio, shared mastering, speech completeness, anonymous listening, "
                           "then two blinded provider-finalist comparisons with reversed order.",
                 "ranking": [{"name": c["name"], "provider": c["provider"], "score": score(c),
                              "words_per_minute": c["words_per_minute"], "listening": c["listening"]}
                             for c in sorted(assessed, key=score, reverse=True)],
                 "finalist_comparisons": comparisons,
                 "scope": "Best of the tested candidates according to measured checks and Gemini listening; "
                          "not a human preference vote or a universal best-voice claim."}
    designed = root / "gemini-designed.json"
    if designed.exists():
        selection["designed_voice"] = read_json(designed)
        print("VOICE_DESIGNED_CONFIG " + json.dumps(selection["designed_voice"]), flush=True)
    save_json(root / "selection.json", selection)
    save_json(root / "comparison.json", {"selection": selection, "candidates": candidates})
    print("VOICE_SELECTION " + json.dumps(selection), flush=True)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("custom", "gemini", "review"))
    parser.add_argument("--voice", default=os.getenv("BENCHMARK_VOICE", "Warguy"))
    parser.add_argument("--output", type=Path, default=ROOT / "output/voice-comparison")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if args.stage == "custom":
        generate(voices.canonical_voice(args.voice), args.output, None, recognizer())
    else:
        api = MediaAPI(ROOT / "work/voice-benchmark/gemini")
        if args.stage == "gemini": generate_gemini(args.output, api)
        else: review(args.output, api)

if __name__ == "__main__":
    main()
