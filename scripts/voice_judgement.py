"""Comparative listening from one lossless audio montage, with order consistency checks."""
from __future__ import annotations
import base64
import json
import math
import os
import random
from pathlib import Path
from history_of_countries.core import PipelineError, duration, ffmpeg, key, read_json, save_json
from history_of_countries.media_api import MediaAPI

def weighted(row):
    return .4*row["naturalness"] + .3*row["rhythm"] + .2*row["clarity"] + .1*row["fit"]

def validate(raw, labels):
    rows=raw.get("assessments")
    if not isinstance(rows,list) or len(rows)!=len(labels):
        raise PipelineError("Listening comparison omitted a recording")
    found={}
    for row in rows:
        label=row.get("label")
        if label not in labels or label in found:
            raise PipelineError("Listening comparison invented or duplicated a recording")
        for field in ("naturalness","rhythm","clarity","fit"):
            value=row.get(field)
            if type(value) not in (int,float) or not math.isfinite(value) or not 0<=value<=10:
                raise PipelineError("Listening comparison returned a nonnumeric score")
        found[label]=row
    if raw.get("preferred") not in [*labels,"tie"]:
        raise PipelineError("Listening comparison omitted its preference")
    return found

def group_review(api, candidates, directory, name):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    result_path=directory/(name+".json")
    signature=key("comparative-listening-v2",[(c["name"],c["fingerprint"]) for c in candidates])
    if result_path.exists():
        previous=read_json(result_path)
        if previous.get("fingerprint")==signature:return previous
    silence=directory/"silence.wav"
    if not silence.exists():
        ffmpeg("-f","lavfi","-i","anullsrc=r=24000:cl=mono","-t","2","-c:a","pcm_s16le",silence)
    parts=[];timeline=[];position=0.
    for index,candidate in enumerate(candidates):
        path=Path(candidate["audio"])
        seconds=duration(path)
        timeline.append({"label":chr(65+index),"start_seconds":round(position,3),
            "end_seconds":round(position+seconds,3),"measured_words_per_minute":candidate["words_per_minute"]})
        parts.append(path);position+=seconds
        if index+1<len(candidates):parts.append(silence);position+=2
    listing=directory/(name+".concat.txt")
    listing.write_text("\n".join("file '"+str(p.resolve()).replace("'","'\\''")+"'" for p in parts))
    audio=directory/(name+".flac")
    ffmpeg("-f","concat","-safe","0","-i",listing,"-c:a","flac","-compression_level","8",audio)
    if audio.stat().st_size>13_000_000:raise PipelineError("Comparison audio exceeds bounded inline input")
    labels=[row["label"] for row in timeline]
    schema={"type":"object","required":["assessments","preferred","reason"],"properties":{
      "preferred":{"type":"string","enum":[*labels,"tie"]},"reason":{"type":"string"},
      "assessments":{"type":"array","items":{"type":"object",
        "required":["label","naturalness","rhythm","clarity","fit","observations"],
        "properties":{"label":{"type":"string","enum":labels},
          "naturalness":{"type":"number"},"rhythm":{"type":"number"},"clarity":{"type":"number"},
          "fit":{"type":"number"},"observations":{"type":"array","items":{"type":"string"}}}}}}}
    instruction=("Listen to ALL recordings in this SINGLE audio file. It repeats exactly the same historical "
      "narration with different anonymous voices; two seconds of silence separate them. The time ranges below "
      "identify each recording. Compare natural conversational phrasing, human-sounding prosody, clear words, "
      "unforced pauses and suitability for a brisk, lightly witty history documentary. Do not review facts or "
      "identify people/providers. Do not prefer a gender or the first/last position for its own sake. "
      "Use discriminating 0–10 scores; fractional scores are allowed. Allow a tie when no meaningful preference "
      "is supported. Give concrete audible observations for EACH recording, including strengths and weaknesses. "
      "Measured speaking rates are supplied to prevent confusing faster and slower recordings. "
      "Return actual assessments, not a JSON schema. Timeline: "+json.dumps(timeline))
    body={"contents":[{"role":"user","parts":[{"text":instruction},
      {"inlineData":{"mimeType":"audio/flac","data":base64.b64encode(audio.read_bytes()).decode()}}]}],
      "generationConfig":{"temperature":.1,"maxOutputTokens":7000,"responseMimeType":"application/json",
        "responseJsonSchema":schema,"thinkingConfig":{"thinkingLevel":"LOW"}}}
    models=list(dict.fromkeys([getattr(api,"comparison_model",None),"gemini-3.6-flash",
                               "gemini-3.8-flash","gemini-3.5-flash-lite"]))
    errors=[]
    for model in filter(None,models):
        try:
            response=api.request(model,"models/"+model+":generateContent",body,"text")
            raw=json.loads("".join(p.get("text","") for p in response["candidates"][0]["content"]["parts"]
                                   if not p.get("thought")))
            found=validate(raw,labels)
            result={**raw,"model":model,"fingerprint":signature,"timeline":timeline,
              "order":[c["name"] for c in candidates],
              "selected":None if raw["preferred"]=="tie" else candidates[labels.index(raw["preferred"])]["name"],
              "scores":{c["name"]:found[label] for c,label in zip(candidates,labels)},
              "audio":audio.name,"model_errors":errors}
            api.comparison_model=model
            save_json(result_path,result)
            print("VOICE_COMPARATIVE_REVIEW "+json.dumps({"group":name,**result}),flush=True)
            return result
        except (PipelineError,ValueError,KeyError,IndexError) as exc:
            errors.append({"model":model,"error":str(exc)})
            print("VOICE_REVIEW_MODEL_UNAVAILABLE "+json.dumps(errors[-1]),flush=True)
    raise PipelineError("No complete comparative listening result; recordings retained")

def champion(candidates, review):
    by_name={c["name"]:c for c in candidates}
    scores=review["scores"]
    maximum=max(weighted(row) for row in scores.values())
    tied=[name for name,row in scores.items() if maximum-weighted(row)<=.15]
    if review["selected"] in tied:return by_name[review["selected"]]
    for preferred in ("Gemini custom","Warguy"):
        if preferred in tied:return by_name[preferred]
    return by_name[max(scores,key=lambda n:weighted(scores[n]))]

def decision(pair, forward, reverse):
    if forward["selected"] and forward["selected"]==reverse["selected"]:
        primary=forward["selected"]
        return primary,"Both comparisons preferred the same narrator after reversing playback order.",False
    primary=next(c["name"] for c in pair if c["provider"]=="Gemini")
    return primary,("The comparisons did not establish a stable quality winner. Prefer the Gemini finalist "
        "for the user's Gemini preference and substantially faster generation; retain the custom-voice finalist as fallback."),True

def main():
    root=Path("output/voice-comparison")
    candidates=[]
    for path in sorted(root.glob("*/candidate.json")):
        row=read_json(path);row["audio"]=str((path.parent/"sample.wav").resolve())
        if row.get("verification",{}).get("accepted") and Path(row["audio"]).is_file():candidates.append(row)
    if len(candidates)<9:raise PipelineError("All nine verified recordings are required for this comparison")
    api=MediaAPI(Path("work/voice-judgement/gemini"))
    api.use_sdk=False
    os.environ["GEMINI_SCHEMA_MODE"]="native"
    reviews=root/"comparative-review"
    randomizer=random.Random(20261204)
    champions=[];groups=[]
    for provider in ("Chatterbox","Gemini"):
        group=[c for c in candidates if c["provider"]==provider]
        randomizer.shuffle(group)
        result=group_review(api,group,reviews,provider.lower())
        groups.append(result);champions.append(champion(group,result))
    forward=group_review(api,champions,reviews,"finalists-forward")
    reverse=group_review(api,list(reversed(champions)),reviews,"finalists-reversed")
    primary,reason,tie=decision(champions,forward,reverse)
    fallback=next(c["name"] for c in champions if c["name"]!=primary)
    ranking=[]
    for candidate in candidates:
        result=next(r for r in groups if candidate["name"] in r["scores"])
        row=result["scores"][candidate["name"]]
        ranking.append({"name":candidate["name"],"provider":candidate["provider"],
            "score":weighted(row),"words_per_minute":candidate["words_per_minute"],
            "generation_seconds":candidate["generation_seconds"],"listening":row})
    selection={"version":2,"status":"measured_with_practical_tie_break" if tie else "measured",
      "primary":primary,"fallback":fallback,"decision_reason":reason,"benchmark_run":os.getenv("GITHUB_RUN_ID",""),
      "source_recording_run":"47311372671","ranking":sorted(ranking,key=lambda r:r["score"],reverse=True),
      "finalist_comparisons":[forward,reverse],
      "method":"Matched verified recordings, identical mastering, single lossless audio montages, comparative provider reviews, then reversed-order finalist reviews.",
      "scope":"Automated comparison of these tested recordings, with an explicit tie policy; not a universal or human-preference ranking."}
    designed=root/"gemini-designed.json"
    if designed.exists():selection["designed_voice"]=read_json(designed)
    save_json(root/"selection-v2.json",selection)
    print("VOICE_SELECTION_V2 "+json.dumps(selection),flush=True)

if __name__=="__main__":main()
