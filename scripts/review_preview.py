"""Compare a short saved-source edit and review its assembled frames."""
from pathlib import Path
from collections import Counter
import json
from history_of_countries import frame_review,planning,sourcing
from history_of_countries.core import read_json,save_json,ffmpeg,duration,key,PipelineError
from history_of_countries.media_api import MediaAPI

def metrics(script,catalogue,timeline):
    report=sourcing.assess(script,catalogue,timeline,required=False)
    records={a["id"]:a for a in catalogue["assets"]}
    groups=[planning.source_group(records[row["asset_id"]]) for row in timeline]
    seconds=Counter()
    for group,row in zip(groups,timeline):seconds[group]+=row["global_end"]-row["global_start"]
    return {**{k:report[k] for k in ("duration_seconds","moving_footage_fraction","unique_visual_families")},
        "shots":len(timeline),"unique_sources":len(set(groups)),
        "adjacent_same_source_pairs":sum(a==b for a,b in zip(groups,groups[1:])),
        "largest_source_screen_seconds":round(max(seconds.values(),default=0),3)}

def refine_saved(request,script,speech,catalogue,work,output,api):
    """Make bounded, transactional repairs without replanning accepted shots."""
    from history_of_countries import targeted_pictures
    from scripts.refine_episode import render_candidate
    history=[]
    for index in range(3):
        movie=output/"review.mp4" if (output/"review.mp4").exists() else output/"final.mp4"
        timeline=read_json(output/"timeline.json")
        report=frame_review.review(api,movie,script,timeline,catalogue,work,pass_index=index)
        catalogue,changed=frame_review.apply_notes(catalogue,report)
        save_json(work/"media/media.json",catalogue)
        row={"pass":index,"assessed":report["assessed"],"notes":len(report["notes"]),"changes":[]}
        history.append(row)
        if not report["assessed"] or not report["notes"] or index==2:break
        revised,details=targeted_pictures.revise(api,script,catalogue,timeline,report,work)
        row.update(details)
        if not details["changes"]:break
        render_candidate(script,speech,catalogue,work,output,api,
            {**request,"targeted_picture_repair":True,"preserve_encoded_audio":str(movie)},picture_timeline=revised)
    summary={"passes":history,"scope":"Only flagged finished-preview shots change; accepted narration and all unaffected cuts are retained"}
    save_json(output/"preview-refinement.json",summary)
    print("PREVIEW_REFINEMENT "+json.dumps(summary),flush=True)
    return catalogue

def main():
    request=read_json("work/input.json")
    if request.get("phase")!="preview" or not request.get("reuse_accepted_narration"):return 0
    work=Path("work/countries");output=Path("output/countries")
    movie=output/"review.mp4" if (output/"review.mp4").exists() else output/"final.mp4"
    if not movie.exists():return 0
    timeline=read_json(output/"timeline.json");catalogue=read_json(work/"media/media.json")
    ids={str(row["scene_id"]) for row in timeline}
    complete_script=read_json(work/"script.json");script={**complete_script,"scenes":[s for s in complete_script["scenes"] if str(s["scene_id"]) in ids]}
    api=MediaAPI(work/"gemini")
    if request.get("refine_saved_preview"):
        speech=read_json(work/"speech/speech.json")
        speech={**speech,"scenes":[row for row in speech["scenes"] if str(row["scene_id"]) in ids]}
        from history_of_countries.accepted_episode import load as load_accepted,verify
        _,_,before_audit=load_accepted(request,work)
        catalogue=refine_saved(request,script,speech,catalogue,work,output,api)
        timeline=read_json(output/"timeline.json")
        if before_audit["script_fingerprint"]!=read_json(output/"accepted-inputs.json")["script_fingerprint"]:
            raise ValueError("Targeted preview repair changed its accepted story")
        save_json(output/"accepted-inputs.json",verify(request,work,before_audit))
    baseline=Path("work/preview-baseline");old=baseline/"final.mp4"
    if not old.exists():old=baseline/"review.mp4"
    before=None
    if old.exists() and (baseline/"timeline.json").exists():
        previous=[row for row in read_json(baseline/"timeline.json") if str(row["scene_id"]) in ids]
        before=metrics(script,catalogue,previous)
        ffmpeg("-i",old,"-t",str(duration(movie)),"-map","0:v:0","-map","0:a:0",
            "-c","copy","-movflags","+faststart",output/"before.mp4")
    comparison={"scope":"Same saved narration and opening scenes; visual selection changes. Source-file duration is not proof of actual camera motion or viewer retention.",
        "before":before,"after":metrics(script,catalogue,timeline),"narration":read_json(output/"accepted-inputs.json")}
    save_json(output/"preview-comparison.json",comparison)
    print("PREVIEW_COMPARISON "+json.dumps(comparison),flush=True)
    original=baseline/"original.mp4" if (baseline/"original.mp4").exists() else baseline/"before.mp4"
    if original.exists():
        ffmpeg("-i",original,"-t",str(duration(movie)),"-map","0:v:0","-map","0:a:0",
            "-c","copy","-movflags","+faststart",output/"original.mp4")
    report=frame_review.review(api,movie,script,timeline,catalogue,work)
    save_json(output/"preview-picture-review.json",report)
    catalogue,changed=frame_review.apply_notes(catalogue,report)
    save_json(work/"media/media.json",catalogue)
    save_json(work/"finished-frame-review-latest.json",{"script_fingerprint":key(complete_script),"review":report})
    print("PREVIEW_PICTURE_REVIEW "+json.dumps({k:report.get(k) for k in
        ("assessed","sample_count","models_used","notes","context_advice","errors")}),flush=True)
    return 0

if __name__=="__main__":
    from scripts.refine_episode import review_time_budget,RefinementDeadline
    try:
        with review_time_budget(12*60):result=main()
    except (RefinementDeadline,PipelineError,ValueError,OSError) as exc:
        save_json("output/countries/preview-refinement-deferred.json",{"status":"deferred",
            "error":str(exc),"scope":"Last complete preview preserved"})
        print("PREVIEW_REFINEMENT_DEFERRED "+type(exc).__name__,flush=True)
        result=0
    raise SystemExit(result)
