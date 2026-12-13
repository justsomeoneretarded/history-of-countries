"""Reuse a saved story and its verified narration for a picture-only edit."""
from pathlib import Path
import hashlib, math
from .core import PipelineError, key, normalized, read_json

def load(request,work):
    work=Path(work)
    try:
        settings=read_json(work/"request.json")
        script=read_json(work/"script.json")
        speech=read_json(work/"speech/speech.json")
    except (OSError,ValueError) as exc:
        raise PipelineError("Picture-only editing needs a complete saved story and narration") from exc
    if any(request.get(k)!=settings.get(k) for k in ("title","brief","minutes")) or script.get("title")!=request.get("title"):
        raise PipelineError("Picture-only editing requires the same saved title, brief and duration")
    if request["voice"] not in {speech.get("voice"),speech.get("requested_voice")}:
        raise PipelineError("Picture-only editing keeps the saved narrator; select its voice or saved request")
    scenes=script.get("scenes",[]);spoken=speech.get("scenes",[])
    if not scenes or [str(s["scene_id"]) for s in scenes]!=[str(s["scene_id"]) for s in spoken]:
        raise PipelineError("Saved narration does not cover this story in order")
    root=(work/"speech").resolve();audio=[]
    for scene,row in zip(scenes,spoken):
        seconds=row.get("duration")
        if (row.get("verification",{}).get("accepted") is not True or type(seconds) not in (int,float)
            or not math.isfinite(seconds) or seconds<=0):
            raise PipelineError("Picture-only editing requires complete verified narration")
        words=" ".join(word.get("word",word.get("text","")) for word in row.get("words",[]))
        if normalized(words)!=normalized(scene["narration"]):
            raise PipelineError("Saved speech timings belong to different narration text")
        path=(root/row["audio"]).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise PipelineError("A saved narration recording is missing or outside its directory")
        with path.open("rb") as stream:digest=hashlib.file_digest(stream,"sha256").hexdigest()
        audio.append({"scene_id":row["scene_id"],"audio":row["audio"],"sha256":digest,"duration":seconds})
    report={"script_fingerprint":key(script),"speech_fingerprint":key(speech),"audio_files":audio,
        "voice":speech["voice"],"new_writing_calls":0,"new_tts_calls":0,"new_source_searches":0,"new_source_inspections":0,
        "scope":"Accepted script, complete narration recordings and saved source library; only the picture edit changes"}
    return script,speech,report

def verify(request,work,before):
    _,_,after=load(request,work)
    if after!=before:raise PipelineError("A picture-only edit changed its accepted writing or narration")
    return {**after,"script_unchanged":True,"narration_files_unchanged":True}
