"""Compare a short saved-source edit and review its assembled frames."""
from pathlib import Path
from collections import Counter
import json
from history_of_countries import frame_review,planning,sourcing
from history_of_countries.core import read_json,save_json,ffmpeg,duration,key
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

def main():
    request=read_json("work/input.json")
    if request.get("phase")!="preview" or not request.get("reuse_accepted_narration"):return 0
    work=Path("work/countries");output=Path("output/countries")
    movie=output/"review.mp4" if (output/"review.mp4").exists() else output/"final.mp4"
    if not movie.exists():return 0
    timeline=read_json(output/"timeline.json");catalogue=read_json(work/"media/media.json")
    ids={str(row["scene_id"]) for row in timeline}
    complete_script=read_json(work/"script.json");script={**complete_script,"scenes":[s for s in complete_script["scenes"] if str(s["scene_id"]) in ids]}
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
    if (baseline/"before.mp4").exists():
        ffmpeg("-i",baseline/"before.mp4","-t",str(duration(movie)),"-map","0:v:0","-map","0:a:0",
            "-c","copy","-movflags","+faststart",output/"original.mp4")
    report=frame_review.review(MediaAPI(work/"gemini"),movie,script,timeline,catalogue,work)
    save_json(output/"preview-picture-review.json",report)
    catalogue,changed=frame_review.apply_notes(catalogue,report)
    save_json(work/"media/media.json",catalogue)
    save_json(work/"finished-frame-review-latest.json",{"script_fingerprint":key(complete_script),"review":report})
    print("PREVIEW_PICTURE_REVIEW "+json.dumps({k:report.get(k) for k in
        ("assessed","sample_count","models_used","notes","context_advice","errors")}),flush=True)
    return 0

if __name__=="__main__":raise SystemExit(main())
