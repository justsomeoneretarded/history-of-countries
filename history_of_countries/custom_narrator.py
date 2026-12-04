"""Top10's working CPU Chatterbox Original reference-conditioned narrator.

Ported from movie_pipeline/voice.py at Top10-Movies commit
621ca34381a0c83db2a82e4c81e5b1767a7a6ff0. Only generic synthesis,
phrase grouping, complete-take scoring and pauses are retained.
The shared history pipeline applies mastering to both providers.
"""
from __future__ import annotations
import gc
import os
import re
from pathlib import Path
from .core import PipelineError, duration, ffmpeg, key

REVEAL_LEAD = 0.18
VOICE_CHAIN = "adelay={lead}:all=1,apad=pad_dur=0.26"

def spoken_form(text):
    return " ".join(text.split())

DEFAULT_TTS_MODEL = "original"
TTS_MODELS = ("original",)
# A single original model/reference voices every delivery. CFG stays positive:
# the pinned upstream original inference requires its conditioned/unconditioned batch.
ORIGINAL_DELIVERY = {
    "normal": (0.50, 0.50, 0.80),
    "calm": (0.40, 0.55, 0.75),
    "hype": (0.65, 0.45, 0.80),
    "dramatic": (0.60, 0.45, 0.80),
}
ORIGINAL_PHRASE_WORDS = 45  # upstream caps each generation at ~40 seconds of speech


def selected_tts_model() -> str:
    """One canonical selection for synthesis, warm-up, checkpoints and reporting."""
    name = os.getenv("TTS_MODEL", DEFAULT_TTS_MODEL).strip().casefold()
    if name not in TTS_MODELS:
        raise PipelineError("The imported reference voices use the tested Chatterbox original model.")
    return name


def generation_settings(model: str, delivery: str, expression: bool = True) -> dict:
    if model != "original":
        return {}
    values = ORIGINAL_DELIVERY.get(delivery if expression else "normal", ORIGINAL_DELIVERY["normal"])
    return dict(zip(("exaggeration", "cfg_weight", "temperature"), values))



def sentences(text: str) -> list[str]:
    parts = [part.strip() for part in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'“‘])", text) if part.strip()]
    merged = []
    for part in parts:
        # Very short fragments ('Number 3: Sinners.') stay separate only when they are reveals.
        if merged and len(part.split()) < 3 and not re.match(r"Number\s+\w+", part):
            merged[-1] += " " + part
        else:
            merged.append(part)
    return merged or [text]


def _bounded_thoughts(text: str, maximum: int = 90) -> list[str]:
    """Bound exceptional TTS input without dropping words or editing the script."""
    if len(text.split()) <= maximum:
        return [text]
    clauses = re.split(r"(?<=[,;:—])\s+", text)
    chunks: list[str] = []
    for clause in clauses:
        words = clause.split()
        while words:
            if chunks and len(chunks[-1].split()) + len(words) <= maximum:
                chunks[-1] += " " + " ".join(words)
                break
            if len(words) <= maximum:
                chunks.append(" ".join(words))
                break
            chunks.append(" ".join(words[:maximum]))
            words = words[maximum:]
    return chunks


def phrases(parts: list[str], reveal: bool = False, limit: int = 45, *, maximum: int = 90) -> list[str]:
    """Group complete thoughts; bound unusually long sentences for TTS transport."""
    grouped: list[str] = []
    for part in (chunk for text in parts for chunk in _bounded_thoughts(text, maximum=maximum)):
        last = grouped[-1] if grouped else None
        if (last is not None and len(re.findall(r"[.!?]", last)) < 3 and len(last.split()) + len(part.split()) <= limit):
            grouped[-1] = f"{last} {part}"
        else:
            grouped.append(part)
    return grouped


def thought_pause(previous, following, rate: int, text: str, delivery: str = "normal") -> float:
    """Add only the breath room missing between two complete model phrases."""
    import numpy as np

    if rate <= 0 or not len(previous) or not len(following):
        return 0.0

    def margins(samples):
        signal = np.asarray(samples)
        loud = np.flatnonzero(np.abs(signal) > max(1e-4, float(np.max(np.abs(signal)))*.02))
        return (len(signal)/rate, len(signal)/rate) if not loud.size else (loud[0]/rate, (len(signal)-1-loud[-1])/rate)

    existing = margins(previous)[1] + margins(following)[0]
    word_seconds = len(previous)/rate/max(1, len(text.split()))
    preference = {"calm": 1.15, "dramatic": 1.1, "hype": .9}.get(delivery, 1.0)
    desired = min(.28, max(.10, word_seconds*.55*preference))
    return max(0.0, desired-existing)


def take_score(samples, rate: int, words: int) -> float:
    """Higher is better: natural speed, no long dead air inside, lively (not flat) energy."""
    import numpy as np
    if samples.size < rate * 0.3:
        return float("-inf")
    frame = max(1, rate // 50)
    usable = samples[: samples.size // frame * frame].reshape(-1, frame)
    energy = 20 * np.log10(np.sqrt((usable ** 2).mean(axis=1)) + 1e-6)
    voiced = energy > energy.max() - 35
    first, last = (np.argmax(voiced), len(voiced) - np.argmax(voiced[::-1])) if voiced.any() else (0, len(voiced))
    inside = ~voiced[first:last]
    longest, run = 0, 0
    for silent in inside:
        run = run + 1 if silent else 0
        longest = max(longest, run)
    seconds = (last - first) / 50
    wpm = words * 60 / max(0.3, seconds)
    liveliness = float(np.std(energy[first:last][voiced[first:last]])) if voiced[first:last].any() else 0.0
    # Prefer clean, complete speech; do not reward forced excitement or one exact speaking rate.
    pace_cost = max(0, 90-wpm, wpm-230) / 70
    clipping_cost = float(np.mean(np.abs(samples) >= .99)) * 40
    return -pace_cost - clipping_cost - max(0, longest / 50 - 0.9) * 3 + min(liveliness, 5) / 10


class Narrator:
    def __init__(self, reference: Path, cache: Path):
        import torch
        self.model_name = selected_tts_model()
        torch.set_num_threads(int(os.getenv("TTS_THREADS", str(os.cpu_count() or 2))))
        if self.model_name == "original":
            from chatterbox.tts import ChatterboxTTS
            self.model = ChatterboxTTS.from_pretrained(device="cpu")
        else:
            from chatterbox.tts_turbo import ChatterboxTurboTTS
            self.model = ChatterboxTurboTTS.from_pretrained(device="cpu", nano=self.model_name == "nano")
        # Original conditioning uses the same reference at every delivery. Never
        # select a separate "-dark" recording or load another model for one line.
        with torch.inference_mode():
            if self.model_name == "original":
                self.model.prepare_conditionals(str(reference), exaggeration=.5)
            else:
                self.model.prepare_conditionals(str(reference))
        self.reference = reference
        self.reference_hash = key(reference.read_bytes().hex())
        self.cache = cache
        self.cache.mkdir(parents=True, exist_ok=True)
        self.emotion_enabled = (self.model_name == "original"
            and os.getenv("VOICE_EMOTION", "true").strip().lower() == "true")
        self.takes = max(1, min(3, int(os.getenv("VOICE_TAKES", "2"))))
        self.deliveries: dict[str, str] = {}

    def _generate(self, text: str, delivery: str, seed: int):
        import torch
        torch.manual_seed(seed)
        settings = generation_settings(self.model_name, delivery, self.emotion_enabled)
        with torch.inference_mode():
            wave = self.model.generate(text, **settings)
            return wave.squeeze().detach().cpu().numpy(), self.model.sr

    @staticmethod
    def _trim(samples, rate: int):
        import numpy as np
        loud = np.flatnonzero(np.abs(samples) > max(1e-4, float(np.abs(samples).max()) * 0.02))
        if not loud.size:
            return samples[:0]
        margin = int(rate * 0.04)
        return samples[max(0, loud[0] - margin): min(samples.size, loud[-1] + margin)]

    def speak(self, text: str, attempt_offset: int = 0, *, force: bool = False, delivery: str | None = None) -> Path:
        import numpy as np
        import soundfile as sf
        if delivery:
            self.deliveries[text] = delivery
        delivery = delivery or self.deliveries.get(text, "normal")
        settings = generation_settings(self.model_name, delivery, self.emotion_enabled)
        maximum = ORIGINAL_PHRASE_WORDS if self.model_name == "original" else 90
        baseline = key("voice-v8-original-consistent", spoken_form(text), self.reference_hash,
                       self.model_name, delivery, settings, maximum, self.takes)
        token = key("voice-retry-v1", baseline, attempt_offset) if force else baseline
        output = self.cache / f"{token}.wav"
        suffix = 0
        if not force and output.exists() and duration(output) > 0.5:
            return output
        if force:
            # A later use of the same text must not overwrite already-verified
            # audio or captions belonging to another paragraph.
            while output.exists() or output.with_suffix(".captions.json").exists():
                suffix += 1
                output = self.cache / f"{token}-{suffix}.wav"
        reveal = bool(re.match(r"\s*Number\s+\w+\s*:", text))
        for attempt in range(3):
            pieces, rate = [], None
            previous_text = ""
            seed_base = int(baseline[:8], 16) + attempt * 7919 + attempt_offset + suffix * 1009
            try:
                # Sentences are voiced in natural phrases of up to three sentences, so intonation flows
                # across a full stop instead of resetting on every sentence.
                for index, sentence in enumerate(phrases(sentences(spoken_form(text)), reveal, maximum=maximum)):
                    best, best_score = None, float("-inf")
                    # Keep complete takes and the same selected model through bounded retries.
                    for take in range(self.takes):
                        samples, rate = self._generate(sentence, delivery, seed_base + index * 131 + take * 17)
                        if not np.isfinite(samples).all() or not samples.size or np.max(np.abs(samples)) < 1e-5:
                            continue
                        samples = self._trim(samples.astype(np.float32), rate)
                        score = take_score(samples, rate, len(sentence.split()))
                        if score > best_score:
                            best, best_score = samples, score
                    if best is None:
                        raise ValueError("silent take")
                    if pieces:
                        gap = thought_pause(pieces[-1], best, rate, previous_text, delivery)
                        if gap:
                            pieces.append(np.zeros(round(rate*gap), dtype=np.float32))
                    pieces.append(best)
                    previous_text = sentence
            except (ValueError, RuntimeError) as exc:
                print(f"Voice attempt {attempt+1}: unusable take ({type(exc).__name__}); retrying.", flush=True)
                continue
            samples = np.concatenate(pieces) if len(pieces) > 1 else pieces[0]
            raw = output.with_suffix(".raw.wav")
            sf.write(raw, samples, rate, subtype="PCM_24")
            # Keep the first/last phonemes clear of encoder and edit boundaries; a reveal gets a
            # short silence first so the rank lands. Padding adds real silence, never trims speech.
            lead = int((REVEAL_LEAD if reveal else 0.16) * 1000)
            ffmpeg("-i", raw, "-af", VOICE_CHAIN.format(lead=lead), "-ar", "48000", "-ac", "1", output)
            # Keep the unprocessed take for matched diagnostics; cleanup removes these copies.
            try:
                import shutil
                shutil.copyfile(raw, output.with_suffix(".dry.wav"))
            except OSError:
                pass
            raw.unlink(missing_ok=True)
            seconds = duration(output)
            # Rate is diagnostic only. Actual missing/repeated speech is checked by transcription.
            if 0.15 <= seconds <= max(30, len(text.split())*2+10):
                wpm = len(text.split()) * 60 / seconds
                print(f"Voice generated ({self.model_name}, {delivery}): "
                      f"{len(text.split())} words, {seconds:.1f}s, {wpm:.0f} words/min; transcript verification follows.", flush=True)
                return output
            print(f"Voice attempt {attempt+1}: unusable audio duration {seconds:.1f}s; retrying.", flush=True)
            output.unlink(missing_ok=True)
        raise PipelineError("Voice generation returned empty, silent, invalid, or runaway audio after three attempts. Speaking speed alone does not cause this failure.")

    def close(self):
        del self.model
        gc.collect()


