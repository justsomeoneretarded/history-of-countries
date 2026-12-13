"""A language-only revision with the existing picture choices retained."""
from __future__ import annotations
import copy,math,os
from pathlib import Path
from .core import PipelineError,key,read_json,save_json
from .editorial_story import apply_edit,validate_edit
from .presentation import VERSION,REFERENCE_DIRECTION,display_date
from .planning import VIDEO
from .reference_language import consistent_references

EDIT_VERSION="reference-language-v3-short-natural-references"

def revise(api,script,work,notes=""):
    work=Path(work);path=work/"reference-edit.json";accepted=work/"reference-edited-script.json"
    identity=key(EDIT_VERSION,script,REFERENCE_DIRECTION,notes)
    if path.exists() and accepted.exists():
        report=read_json(path);previous=read_json(accepted)
        if report.get("fingerprint")==identity and report.get("after_script")==key(previous):
            return previous,report
    schema={"type":"object","required":["scenes"],"properties":{"scenes":{"type":"array","items":{
        "type":"object","required":["scene_id","narration"],"properties":{
        "scene_id":{"type":"integer"},"narration":{"type":"string"}}}}}}
    instruction=(
        "Edit the wording of this accepted documentary for clear references to people and time. "
        +REFERENCE_DIRECTION+" "
        "Return all scenes, in the same order, with exactly the same scene IDs. "
        "Preserve the events, supported qualifications, viewpoint, sequence and chapter boundaries. "
        "Use the supplied scene dates as orientation, without inventing a day or month. "
        "Use only identities and roles already established in this script and its title. Explain a change of name "
        "when the story already establishes it. Identify who is acting when several people are in a passage. "
        "Replace stiff noun phrases with connected spoken sentences. Do not add facts, new incidents, quotations, "
        "jokes, dramatic claims, source commentary, headings or a review stage. Keep the opening and ending direct. "
        "Keep the complete word count within 10 percent and each written chapter below 430 words. "
         "Keep contractions where they sound natural. Merely expanding contractions, changing punctuation or substituting adjectives is not a reference edit. "
        "Fix the unclear identities, name changes and time jumps specified in editorial_notes. "
        "Keep all essential information. Footage, imagery and visual relevance are outside this edit. "
        "Return only the full JSON narration edit."
    )
    payload={"title":script["title"],"summary":script.get("summary",""),"editorial_notes":notes,
        "scenes":[{k:scene[k] for k in ("scene_id","chapter","date_label","narration")} for scene in script["scenes"]]}
    evidence={"sources":[{"id":ident} for ident in sorted({ident for scene in script["scenes"] for ident in scene["source_ids"]})]}
    target=sum(len(scene["narration"].split()) for scene in script["scenes"])
    from .speech_verify import _speech_tokens,spoken_form
    errors=[]
    for attempt in range(2):
        raw=api.optional_text(instruction,payload,schema,max_output=9000,
            model=os.getenv("GEMINI_EDITOR_MODEL","gemini-3.6-flash"),preserve_bounds=True)
        try:
            result=apply_edit(script,raw)
            validate_edit(result,evidence,target)
            meaningful=any(_speech_tokens(spoken_form(a["narration"]))!=_speech_tokens(spoken_form(b["narration"]))
                for a,b in zip(script["scenes"],result["scenes"]))
            if not meaningful:
                raise PipelineError("Reference wording is unchanged apart from cosmetic or contraction edits")
            result,consistency=consistent_references(script,result)
            # Names removed by the consistency edit must not survive as stale
            # emphasis metadata. Source bindings and scene IDs stay untouched.
            result=apply_edit(result,{"scenes":[{"scene_id":row["scene_id"],"narration":row["narration"]} for row in result["scenes"]]})
            validate_edit(result,evidence,target)
            break
        except PipelineError as exc:
            errors.append(str(exc))
            save_json(work/"reference-edit-rejected.json",{"attempt":attempt+1,"reason":str(exc),"response":raw})
            if attempt:raise
            payload={**payload,"previous_response":raw,"repair_required":str(exc)}
            instruction+=" Your previous response failed: "+str(exc)+". Make a substantive identity/time edit while preserving supported claims and the word budget. Do not merely expand contractions."
    for scene in result["scenes"]:scene["date_label"]=display_date(scene.get("date_label",""))
    changes=[{"scene_id":a["scene_id"],"before":a["narration"],"after":b["narration"],
              "date_before":a.get("date_label",""),"date_after":b.get("date_label","")}
             for a,b in zip(script["scenes"],result["scenes"])]
    if not any(row["before"]!=row["after"] for row in changes):
        raise PipelineError("The language edit returned every passage unchanged; no revised film was claimed")
    result.update(fingerprint=key(EDIT_VERSION,identity,[scene["narration"] for scene in result["scenes"]]),
        word_count=sum(len(scene["narration"].split()) for scene in result["scenes"]),
        reference_edit={"version":EDIT_VERSION,"original_script":key(script),"scope":"People and time references only"})
    report={"fingerprint":identity,"policy":EDIT_VERSION,"presentation_policy":VERSION,
        "before_script":key(script),"after_script":key(result),"model":getattr(api,"last_model",None),
        "changes":changes,"original_words":target,"edited_words":result["word_count"],
        "editorial_notes":notes,"language_repair_reasons":errors,"reference_consistency":consistency,
        "scope":"Narration wording and date-label formatting only. No source research, relevance edit or script fact-approval stage."}
    save_json(accepted,result);save_json(path,report)
    return result,report

def retime(timeline,script,speech,catalogue,fps=30):
    """Retain every source choice, source start and source-time span."""
    rows=copy.deepcopy(timeline)
    records={asset["id"]:asset for asset in catalogue["assets"]}
    expected={str(scene["scene_id"]) for scene in script["scenes"]}
    if {str(row["scene_id"]) for row in rows}!=expected:
        raise PipelineError("The saved picture timeline does not match this accepted story")
    durations={str(row["scene_id"]):float(row["duration"]) for row in speech["scenes"]}
    if set(durations)!=expected or any(not math.isfinite(value) or value<=0 for value in durations.values()):
        raise PipelineError("Revised speech does not cover the saved picture scenes")
    result=[];total_frames=0;voice_clock=0.
    for scene in script["scenes"]:
        ident=str(scene["scene_id"]);original=[row for row in rows if str(row["scene_id"])==ident]
        counts=[]
        for row in original:
            if row["asset_id"] not in records:raise PipelineError("A retained picture is absent from the saved library")
            count=int(row["frames"])-round(float(row.get("outro_hold_seconds",0))*fps)
            if count<1:raise PipelineError("A saved picture has no source-time interval")
            counts.append(count)
        voice_clock+=durations[ident];scene_frames=round(voice_clock*fps)-total_frames
        if scene_frames<len(original):raise PipelineError("Revised speech is too short to retain every picture")
        # Allocate at least one frame per retained shot, with no cumulative drift.
        spare=scene_frames-len(original);weight=sum(counts);used=0;weight_cursor=0
        for row,count in zip(original,counts):
            weight_cursor+=count;end=round(spare*weight_cursor/weight);frames=1+end-used;used=end
            row.pop("outro_hold_seconds",None)
            old_rate=float(row.get("source_playback_rate",1.))
            row.update(frames=frames,global_start=total_frames/fps,global_end=(total_frames+frames)/fps,
                year_label=display_date(scene.get("date_label","")),source_crop=False,motion="hold")
            if records[row["asset_id"]].get("medium") in VIDEO:
                row["source_playback_rate"]=count*old_rate/frames
            else:row.pop("source_playback_rate",None)
            total_frames+=frames;result.append(row)
    if [row["asset_id"] for row in result]!=[row["asset_id"] for row in rows]:
        raise PipelineError("A narration revision changed the picture sequence")
    return result


def picture_preservation(before,after,catalogue,fps=30):
    """Stills have a hold duration, not a playable source-time interval."""
    records={row["id"]:row for row in catalogue["assets"]}
    sequence=[row["asset_id"] for row in before]==[row["asset_id"] for row in after]
    starts=sequence and all(a.get("source_start",0)==b.get("source_start",0) for a,b in zip(before,after))
    def span(row):
        count=int(row["frames"])-round(float(row.get("outro_hold_seconds",0))*fps)
        return count*float(row.get("source_playback_rate",1.))/fps
    windows=sequence and all(
        records[a["asset_id"]].get("medium") not in VIDEO or abs(span(a)-span(b))<1e-6
        for a,b in zip(before,after))
    return {"picture_sequence_preserved":sequence,"source_start_points_preserved":starts,
            "source_time_windows_preserved":windows,"picture_count":len(after)}
