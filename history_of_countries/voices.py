"""Selectable Gemini narrators and the three imported Top10 reference voices."""
from pathlib import Path
import hashlib
import json
from .core import ROOT, PipelineError

GEMINI_VOICES = ("Puck", "Charon", "Kore", "Fenrir", "Orus", "Aoede", "Algieba", "Iapetus")
CUSTOM_VOICES = {"Warguy": "warguy.ogg", "Kit Laser": "kit-laser.ogg", "Female": "female.ogg"}
ALL_VOICES = ("auto", *CUSTOM_VOICES, *GEMINI_VOICES, "Gemini custom")
STYLE = ("Tell this history to one interested listener in a calm, clear, conversational voice. "
         "Connect thoughts across punctuation; pause briefly at a genuine change of idea. "
         "Understate irony and vary sentence rhythm naturally. Avoid clipped phrases, exaggerated pauses, "
         "trailer gravitas and a roll-call delivery of names or dates. Read only the supplied narration.")
POLICY_PATH = ROOT / "assets" / "voices" / "selection.json"
DESIGNED_PATH = ROOT / "assets" / "voices" / "gemini-designed.json"

def canonical_voice(value):
    if not isinstance(value, str):
        raise PipelineError("Choose a narrator from the voice menu")
    token = " ".join(value.strip().replace("-", " ").replace("_", " ").split()).casefold()
    aliases = {name.casefold(): name for name in ALL_VOICES}
    aliases.update({"kitlaser": "Kit Laser", "war guy": "Warguy", "recommended": "auto",
                    "gemini designed": "Gemini custom"})
    if token not in aliases:
        raise PipelineError("Choose a supported narrator from the voice menu")
    return aliases[token]

def policy(path=None):
    data = json.loads(Path(path or POLICY_PATH).read_text())
    names = [canonical_voice(data["primary"]), canonical_voice(data["fallback"])]
    if "auto" in names or names[0] == names[1]:
        raise PipelineError("Narration policy requires two distinct concrete voices")
    return {**data, "primary": names[0], "fallback": names[1]}

def spec(name, *, designed=None):
    name = canonical_voice(name)
    if name == "auto":
        raise PipelineError("Resolve automatic narration before synthesis")
    if name in CUSTOM_VOICES:
        path = ROOT / "assets" / "voices" / CUSTOM_VOICES[name]
        if not path.is_file():
            raise PipelineError("Missing imported voice reference: " + name)
        return {"name": name, "provider": "Chatterbox", "model": "chatterbox-original",
                "reference": str(path), "reference_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "implementation": "5de7a54aa4e5e2baadb0182dde554908b48b85c2", "takes": 2}
    if name == "Gemini custom":
        data = designed or (json.loads(DESIGNED_PATH.read_text()) if DESIGNED_PATH.exists() else {})
        ident = data.get("id", "")
        import re
        if not re.fullmatch(r"voice_[A-Za-z0-9_-]{1,160}", ident):
            raise PipelineError("The designed Gemini voice has not been saved for this project")
        return {"name": name, "provider": "Gemini", "model": "gemini-3.8-flash-tts",
                "voice": ident, "style": data.get("style", STYLE)}
    return {"name": name, "provider": "Gemini", "model": "gemini-3.8-flash-tts",
            "voice": name, "style": STYLE}

def choices(requested):
    requested = canonical_voice(requested)
    if requested != "auto":
        return [requested]
    data = policy()
    return [data["primary"], data["fallback"]]

def needs_custom(requested):
    return any(name in CUSTOM_VOICES for name in choices(requested))

def target_word_rate(requested, *, selection=None):
    """Budget writing from measured speech, without speeding up the recording."""
    requested = canonical_voice(requested)
    data = selection if selection is not None else policy()
    rates = {row["name"]: float(row["words_per_minute"]) for row in data.get("ranking", [])
             if isinstance(row, dict) and isinstance(row.get("words_per_minute"), (int, float))
             and 100 <= row["words_per_minute"] <= 240}
    production=data.get("production_word_rates",{})
    for name,row in (production if isinstance(production,dict) else {}).items():
        rate=row.get("words_per_minute") if isinstance(row,dict) else None
        if isinstance(rate,(int,float)) and 100<=rate<=240:rates[name]=float(rate)
    names = ([data["primary"], data["fallback"]] if requested == "auto" else [requested])
    rate = rates.get(names[0], 160.)
    if requested == "auto" and all(name in rates for name in names):
        slow, fast = sorted(rates[name] for name in names)
        if fast / slow <= 1.22:
            rate = (slow * fast) ** .5
    # Keep five bounded TTS chapters within the existing ten-minute intake.
    return round(max(100., min(180., rate)))
