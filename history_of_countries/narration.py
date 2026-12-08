"""One selected narrator per complete episode, with atomic whole-episode fallback."""
from pathlib import Path
import json
import os
import shutil
import time
from .core import PipelineError, key, read_json, save_json, ffmpeg
from . import voices, gemini_speech

class GeminiNarrator:
    def __init__(self, api, settings):
        self.api, self.settings = api, settings
        self.cache_identity = settings
    def speech(self, text, voice, output, attempt=0):
        previous = os.environ.get("GEMINI_SPEECH_STYLE")
        os.environ["GEMINI_SPEECH_STYLE"] = self.settings["style"]
        try:
            return self.api.speech(text, self.settings["voice"], output, attempt=attempt,
                                   model=self.settings["model"], allow_fallback=False)
        finally:
            if previous is None: os.environ.pop("GEMINI_SPEECH_STYLE", None)
            else: os.environ["GEMINI_SPEECH_STYLE"] = previous
    def close(self):
        pass

class ReferenceNarrator:
    def __init__(self, settings, directory):
        self.settings = settings
        self.cache_identity = {k: v for k, v in settings.items() if k != "reference"}
        self.directory = Path(directory)
        self.speaker = None
    def speech(self, text, voice, output, attempt=0):
        if self.speaker is None:
            from .custom_narrator import Narrator
            # Pin one tested backend for all three references, as in Top10.
            os.environ["TTS_MODEL"] = "original"
            os.environ["VOICE_TAKES"] = str(self.settings["takes"])
            self.speaker = Narrator(Path(self.settings["reference"]), self.directory / "phrases")
        audio = self.speaker.speak(text, attempt_offset=attempt * 101, force=bool(attempt))
        ffmpeg("-i", audio, "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", output)
        return {"provider": "Chatterbox", "model": "chatterbox-original",
                "voice": voice, "reference_sha256": self.settings["reference_sha256"]}
    def close(self):
        if self.speaker is not None:
            self.speaker.close()
            self.speaker = None

def adapter(api, settings, directory):
    return (ReferenceNarrator(settings, directory) if settings["provider"] == "Chatterbox"
            else GeminiNarrator(api, settings))

def produce(api, script, requested, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    requested = voices.canonical_voice(requested)
    names = voices.choices(requested)
    settings = []
    for name in names:
        try:
            settings.append(voices.spec(name))
        except (PipelineError, OSError, ValueError) as exc:
            settings.append({"name": name, "unavailable": str(exc)})
    routing = key("episode-narrator-v2-spoken-reference-projection", script, requested,
                  [{k: v for k, v in item.items() if k != "reference"} for item in settings])
    index = directory / "speech.json"
    if index.exists():
        previous = read_json(index)
        if (previous.get("routing_fingerprint") == routing
                and all((directory / row["audio"]).is_file() for row in previous["scenes"])):
            return previous
    attempts = []
    for number, item in enumerate(settings):
        takes = directory / "takes" / key(item["name"], item.get("reference_sha256"), item.get("voice"))
        takes.mkdir(parents=True, exist_ok=True)
        speaker = None
        try:
            if item.get("unavailable"):
                raise PipelineError(item["unavailable"])
            speaker = adapter(api, item, takes)
            result = gemini_speech.produce(speaker, script, item["name"], takes)
            if any(row.get("verification", {}).get("accepted") is not True for row in result["scenes"]):
                raise PipelineError("Narrator returned incomplete speech")
            result = {**result, "requested_voice": requested, "routing_fingerprint": routing,
                      "scenes": [{**row, "audio": str((takes / row["audio"]).relative_to(directory))}
                                 for row in result["scenes"]],
                      "selection": {"primary": names[0], "fallback": names[1] if len(names) > 1 else None,
                                    "fallback_used": number > 0, "attempts": attempts,
                                    "policy": "One voice and provider for the entire accepted episode"}}
            save_json(index, result)
            print("NARRATOR_SELECTED " + json.dumps({"requested": requested, "voice": result["voice"],
                  "provider": result["provider"], "models": result["models_used"],
                  "fallback_used": number > 0}), flush=True)
            return result
        except (PipelineError, OSError, RuntimeError, ValueError, ImportError) as exc:
            attempts.append({"voice": item["name"], "error": str(exc), "exception": type(exc).__name__})
            save_json(directory / "voice-attempts.json", {"attempts": attempts})
            if number + 1 == len(settings):
                raise
            print("Primary narration could not complete. Restarting the entire episode with "
                  + names[number + 1] + "; accepted partial takes remain cached.", flush=True)
        finally:
            if speaker is not None:
                speaker.close()
    raise PipelineError("No complete narration was produced")
