"""Reference integrity, provider routing and atomic episode fallback contracts."""
from pathlib import Path
from types import SimpleNamespace
import hashlib
import json
import sys
import pytest
from history_of_countries import voices, narration
from history_of_countries.core import ROOT, PipelineError, duration, ffmpeg, save_json
from history_of_countries.gemini import QuotaDeferred
from history_of_countries.media_api import MediaAPI
from scripts.voice_benchmark import clean_scores, finalists

@pytest.mark.parametrize("raw,expected", [
    ("warguy", "Warguy"), ("war guy", "Warguy"), ("kit-laser", "Kit Laser"),
    ("Kit Laser", "Kit Laser"), ("female", "Female"), ("algieba", "Algieba"),
    ("auto", "auto")])
def test_narrator_names_are_canonical_and_selectable(raw, expected):
    assert voices.canonical_voice(raw) == expected

@pytest.mark.parametrize("bad", ["../../key", "", None, 17, "voice_not-a-menu-option"])
def test_unknown_voice_input_is_rejected(bad):
    with pytest.raises(PipelineError):
        voices.canonical_voice(bad)

def test_all_three_references_are_exact_copies_and_playable():
    manifest = json.loads((ROOT / "assets/voices/imported-from-top10.json").read_text())
    assert len(manifest["references"]) == 3
    for record in manifest["references"]:
        path = ROOT / record["path"]
        data = path.read_bytes()
        actual = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        assert actual == record["git_blob_sha"]
        assert len(data) == record["bytes"] and data.startswith(b"OggS")
        assert 5 <= duration(path) <= 30

def test_reference_identity_and_lazy_backend_selection():
    settings = [voices.spec(name) for name in voices.CUSTOM_VOICES]
    assert len({item["reference_sha256"] for item in settings}) == 3
    assert all(item["provider"] == "Chatterbox" for item in settings)
    assert voices.needs_custom("Kit Laser")
    assert not voices.needs_custom("Algieba")
    assert narration.ReferenceNarrator(settings[0], Path("unused")).speaker is None

def test_gemini_adapter_locks_model_and_restores_short_style(tmp_path, monkeypatch):
    monkeypatch.setenv("GEMINI_SPEECH_STYLE", "previous style")
    calls = []
    class API:
        def speech(self, *args, **kwargs):
            import os
            calls.append((args, kwargs, os.environ["GEMINI_SPEECH_STYLE"]))
            return {"provider": "Gemini"}
    settings = voices.spec("Algieba")
    narration.GeminiNarrator(API(), settings).speech("A sentence.", "Algieba", tmp_path/"sample.wav")
    assert calls[0][1] == {"attempt": 0, "model": "gemini-3.8-flash-tts", "allow_fallback": False}
    assert calls[0][2] == voices.STYLE
    import os
    assert os.environ["GEMINI_SPEECH_STYLE"] == "previous style"

def test_locked_gemini_does_not_silently_change_model_on_quota(tmp_path, monkeypatch):
    api = MediaAPI.__new__(MediaAPI)
    calls = []
    def request(model, *args):
        calls.append(model)
        raise QuotaDeferred("Free quota")
    api.request = request
    with pytest.raises(QuotaDeferred):
        api.speech("A complete sentence.", "Algieba", tmp_path/"sample.wav", allow_fallback=False)
    assert calls == ["gemini-3.8-flash-tts"]

def test_auto_restarts_all_chapters_with_one_fallback_and_reuses_the_completed_result(tmp_path, monkeypatch):
    monkeypatch.setattr(voices, "choices", lambda requested: ["Charon", "Warguy"])
    closed, calls = [], []
    def make_adapter(api, settings, directory):
        return SimpleNamespace(name=settings["name"], close=lambda: closed.append(settings["name"]))
    monkeypatch.setattr(narration, "adapter", make_adapter)
    def synth(speaker, script, name, directory):
        calls.append(name)
        if name == "Charon":
            (directory/"accepted-first-chapter.wav").write_bytes(b"primary checkpoint")
            raise QuotaDeferred("Quota after a partial chapter")
        rows = []
        for ident in range(1, 6):
            path = directory/f"scene-{ident}.wav"
            path.write_bytes(b"fallback fixture")
            rows.append({"scene_id": ident, "audio": path.name, "verification": {"accepted": True},
                         "provider": "Chatterbox", "model": "chatterbox-original"})
        return {"voice": name, "provider": "Chatterbox", "models_used": ["chatterbox-original"],
                "fingerprint": "fallback-complete", "scenes": rows}
    monkeypatch.setattr(narration.gemini_speech, "produce", synth)
    result = narration.produce(None, {"scenes": []}, "auto", tmp_path)
    assert calls == ["Charon", "Warguy"] and closed == ["Charon", "Warguy"]
    assert result["selection"]["fallback_used"] is True
    assert len(result["scenes"]) == 5 and result["provider"] == "Chatterbox"
    assert all((tmp_path/row["audio"]).is_file() for row in result["scenes"])
    assert len(list(tmp_path.rglob("accepted-first-chapter.wav"))) == 1
    assert narration.produce(None, {"scenes": []}, "auto", tmp_path) == result
    assert calls == ["Charon", "Warguy"]

def test_explicit_voice_is_respected_without_automatic_substitution(tmp_path, monkeypatch):
    class Speaker:
        def close(self): pass
    monkeypatch.setattr(narration, "adapter", lambda *args: Speaker())
    calls = []
    def synth(*args):
        calls.append(args[2])
        raise PipelineError("Unusable generation")
    monkeypatch.setattr(narration.gemini_speech, "produce", synth)
    with pytest.raises(PipelineError):
        narration.produce(None, {"scenes": []}, "Kit Laser", tmp_path)
    assert calls == ["Kit Laser"]

def test_shared_chapter_editor_preserves_the_actual_provider(tmp_path, monkeypatch):
    from history_of_countries import gemini_speech
    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=lambda *a, **k: object()))
    words = [{"word": "One", "start": .05, "end": .25},
             {"word": "clear", "start": .3, "end": .65},
             {"word": "sentence.", "start": .7, "end": 1.1}]
    monkeypatch.setattr(gemini_speech, "transcript",
        lambda *a: ([{"start": 0., "end": 1.2, "text": "One clear sentence."}], words))
    class Backend:
        cache_identity = {"provider": "Chatterbox", "reference_sha256": "a"}
        def speech(self, text, voice, path, attempt=0):
            ffmpeg("-f", "lavfi", "-i", "sine=frequency=280:sample_rate=24000",
                   "-t", "1.2", "-c:a", "pcm_s16le", path)
            return {"provider": "Chatterbox", "model": "chatterbox-original"}
    script = {"scenes": [{"scene_id": 1, "chapter": "Hook", "narration": "One clear sentence."}]}
    result = gemini_speech.produce(Backend(), script, "Warguy", tmp_path)
    assert result["provider"] == "Chatterbox" and result["models_used"] == ["chatterbox-original"]
    assert result["scenes"][0]["verification"]["accepted"]
    assert duration(tmp_path/result["scenes"][0]["audio"]) == pytest.approx(1.2, abs=.02)

def test_invalid_listening_scores_are_not_invented_and_numeric_encodings_are_normalized():
    assert clean_scores({"naturalness": 8., "clarity": "9", "rhythm": 7, "overacted": False})["clarity"] == 9
    with pytest.raises(PipelineError):
        clean_scores({"naturalness": "excellent", "clarity": 9, "rhythm": 7, "overacted": False})

def test_final_comparison_uses_the_best_complete_candidate_from_each_provider():
    def row(name, provider, value, accepted=True):
        return {"name": name, "provider": provider, "words_per_minute": 170,
                "verification": {"accepted": accepted}, "listening": {
                    "naturalness": value, "clarity": value, "rhythm": value, "overacted": False}}
    pair = finalists([row("Puck", "Gemini", 8), row("Algieba", "Gemini", 9),
                      row("Warguy", "Chatterbox", 7), row("Female", "Chatterbox", 10, False)])
    assert [item["name"] for item in pair] == ["Warguy", "Algieba"]

def test_missing_reference_configuration_can_use_the_other_complete_provider(tmp_path, monkeypatch):
    monkeypatch.setattr(voices, "choices", lambda requested: ["Gemini custom", "Charon"])
    original = voices.spec
    def settings(name):
        if name == "Gemini custom":
            raise PipelineError("Designed voice is unavailable")
        return original(name)
    monkeypatch.setattr(voices, "spec", settings)
    monkeypatch.setattr(narration, "adapter",
        lambda *a: SimpleNamespace(close=lambda: None))
    def synth(speaker, script, name, directory):
        path = directory/"complete.wav"
        path.write_bytes(b"complete fallback fixture")
        return {"voice": name, "provider": "Gemini", "models_used": ["gemini-3.8-flash-tts"],
                "scenes": [{"audio": path.name, "verification": {"accepted": True}}]}
    monkeypatch.setattr(narration.gemini_speech, "produce", synth)
    result = narration.produce(None, {"scenes": []}, "auto", tmp_path)
    assert result["voice"] == "Charon" and result["selection"]["fallback_used"]
    assert "unavailable" in result["selection"]["attempts"][0]["error"]

def test_missing_optional_backend_import_triggers_whole_episode_fallback(tmp_path, monkeypatch):
    monkeypatch.setattr(voices, "choices", lambda requested: ["Warguy", "Charon"])
    calls = []
    monkeypatch.setattr(narration, "adapter", lambda api, settings, directory:
        SimpleNamespace(name=settings["name"], close=lambda: None))
    def synth(speaker, script, name, directory):
        calls.append(name)
        if name == "Warguy":
            raise ImportError("Optional TTS backend could not initialize")
        path = directory/"complete.wav"
        path.write_bytes(b"complete fallback fixture")
        return {"voice": name, "provider": "Gemini", "models_used": ["gemini-3.8-flash-tts"],
                "scenes": [{"audio": path.name, "verification": {"accepted": True}}]}
    monkeypatch.setattr(narration.gemini_speech, "produce", synth)
    result = narration.produce(None, {"scenes": []}, "auto", tmp_path)
    assert calls == ["Warguy", "Charon"]
    assert result["selection"]["fallback_used"] is True

def test_script_budget_uses_measured_voice_rate_without_stretching_audio():
    data = {"primary": "Gemini custom", "fallback": "Warguy",
            "ranking": [{"name": "Gemini custom", "words_per_minute": 153.3},
                        {"name": "Warguy", "words_per_minute": 172.6}]}
    assert voices.target_word_rate("Gemini custom", selection=data) == 153
    assert voices.target_word_rate("Warguy", selection=data) == 173
    assert voices.target_word_rate("auto", selection=data) == 163

def test_script_budget_remains_within_bounded_chapter_intake():
    data = {"primary": "Warguy", "fallback": "Puck",
            "ranking": [{"name": "Warguy", "words_per_minute": 230}]}
    assert voices.target_word_rate("Warguy", selection=data) == 180

def test_invalid_score_retry_makes_a_new_request_instead_of_reusing_a_bad_cache(tmp_path, monkeypatch):
    from scripts.voice_benchmark import assess_audio
    from history_of_countries import director_script
    attempts = []
    def review(api, audio, measured):
        attempts.append(measured["format_attempt"])
        if len(attempts) == 1:
            return {"type": "object", "properties": {"naturalness": {"type": "integer"}}}
        return {"naturalness": 8, "clarity": 9, "rhythm": 8, "overacted": False}
    monkeypatch.setattr(director_script, "audio_review", review)
    result = assess_audio(None, "unused.wav", 1, 160, tmp_path)
    assert attempts == [0, 1]
    assert result["naturalness"] == 8
    assert (tmp_path/"invalid-listening-0.json").exists()

@pytest.mark.parametrize("changed_brief", [False, True])
def test_changing_only_voice_preserves_the_accepted_script_budget_on_resume(tmp_path, monkeypatch, changed_brief):
    from scripts import request
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("RESUME_ARTIFACT", "countries-checkpoint")
    settings = {"title": "An existing documentary", "brief": "A complete story.", "minutes": 8.75}
    save_json("work/restore/request.json", settings)
    save_json("work/restore/script.json", {"title": settings["title"],
                                         "script_target_words_per_minute": 160, "scenes": []})
    incoming = {**settings, "voice": "Female", "editorial_draft": None}
    if changed_brief: incoming["brief"] = "A different story."
    save_json("work/input.json", incoming)
    request.restore()
    actual = json.loads(Path("work/input.json").read_text())
    assert actual["voice"] == "Female"
    if changed_brief:
        assert "script_target_wpm" not in actual and not actual.get("retained_script_for_narrator")
    else:
        assert actual["script_target_wpm"] == 160
        assert actual["retained_script_for_narrator"] is True

def test_saved_automatic_pair_is_available_to_a_fresh_runner():
    data = voices.policy()
    settings = [voices.spec(data["primary"]), voices.spec(data["fallback"])]
    assert {row["provider"] for row in settings} == {"Gemini", "Chatterbox"}
    assert data["primary"] != data["fallback"]
