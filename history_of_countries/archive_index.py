"""Locate likely passages in long newsreels; ASR guides review and proves no visual fact."""
from pathlib import Path
import os,time
from .core import PipelineError,key,read_json,save_json,probe,ffmpeg
from .footage_search import words,GENERIC,country

VERSION="archive-audio-guidance-v1"
MODEL=None

def select_windows(cues,scenes,title,total,maximum=3):
    focus=set().union(*(words(s.get("asset_search_term","")+" "+s.get("location","")) for s in scenes))
    focus-=GENERIC|{"ethiopia","highland","highlands","army","war","soldier","soldiers","troops","king","world","british","italian","italy","capital"}
    nation=words(country(title))
    candidates=[]
    for cue in cues:
        tokens=words(cue.get("text",""))
        score=4*len(tokens&focus)+5*len(tokens&nation)
        if score<4:continue
        try:start=max(0.,float(cue["start"])-12)
        except (ValueError,TypeError,KeyError):continue
        start=min(start,max(0.,total-60));end=min(total,start+60)
        if end-start<6:continue
        candidates.append((score,start,end))
    selected=[]
    for score,start,end in sorted(candidates,key=lambda row:(-row[0],row[1])):
        if any(start<b and end>a for a,b in selected):continue
        selected.append((start,end))
        if len(selected)==maximum:break
    return sorted(selected)

def prepare(info,scenes,title,directory):
    """Index original audio locally; Gemini must still inspect the actual images."""
    global MODEL
    source=Path(info["local_path"]);directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    total=float(info["duration"])
    if not 210<total<=3600:return info
    ident=key(VERSION,info["id"],info.get("download_url"),source.stat().st_size,total)
    cache=directory/(ident+".json")
    if cache.exists():record=read_json(cache)
    else:
        if not any(s.get("codec_type")=="audio" for s in probe(source)["streams"]):return info
        try:from faster_whisper import WhisperModel
        except ImportError:
            print("Archive audio indexing unavailable; install the alignment extra.",flush=True);return info
        if MODEL is None:
            MODEL=WhisperModel("base.en",device="cpu",compute_type="int8",cpu_threads=2,
                download_root=os.getenv("HF_HOME",str(directory/"models"))+"/whisper")
        audio=directory/(ident+".wav")
        vocabulary=", ".join(sorted(set().union(*(words(s.get("asset_search_term","")+" "+s.get("location","")) for s in scenes))))[:500]
        try:
            ffmpeg("-i",source,"-vn","-ar","16000","-ac","1","-c:a","pcm_s16le",audio,timeout=180)
            started=time.monotonic();cues=[];complete=True
            segments,_=MODEL.transcribe(str(audio),language="en",beam_size=3,vad_filter=True,
                condition_on_previous_text=False,initial_prompt="Names and places: "+vocabulary)
            for segment in segments:
                cues.append({"start":float(segment.start),"end":float(segment.end),"text":segment.text.strip()})
                if time.monotonic()-started>300:complete=False;break
            record={"source_id":info["id"],"scope":"ASR search hints only; visual and historical identification still require actual video review.",
                "complete":complete,"elapsed_seconds":round(time.monotonic()-started,1),"cues":cues}
            save_json(cache,record)
        finally:audio.unlink(missing_ok=True)
    windows=select_windows(record.get("cues",[]),scenes,title,total)
    hints=[cue for cue in record.get("cues",[]) if any(float(cue["start"])<b and float(cue["end"])>a for a,b in windows)]
    print("ARCHIVE_AUDIO_INDEX "+__import__("json").dumps({"source_id":info["id"],"complete":record.get("complete"),
        "cue_count":len(record.get("cues",[])),"guided_windows":windows,
        "transcript_hints":hints[:18]},ensure_ascii=False),flush=True)
    return {**info,"guided_windows":windows,"audio_guidance":hints[:35],"guidance_version":VERSION}
