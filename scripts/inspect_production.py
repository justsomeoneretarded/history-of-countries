"""Inspect saved public source metadata and the completed soundtrack, not source clips."""
from pathlib import Path
import json,os,re,subprocess
from history_of_countries.core import read_json,save_json,key
from history_of_countries.listening import review
from history_of_countries.media_api import MediaAPI

def compare_edits(script,speech,catalogue,storyboard,timeline):
    """Hold sources, speech and model orders constant; change only compilation."""
    from history_of_countries import planning,sourcing
    orders=planning.validate_order(storyboard,script,catalogue)
    metrics={}
    for label,locked in (("preserve_all_picture_choices",True),("normal_footage_first",False)):
        rows=planning.shots(script,speech,catalogue,orders,
            prefer_planned=storyboard.get("mode","").startswith("Gemini"),
            motion_first=True,respect_choices=locked)
        report=sourcing.assess(script,catalogue,rows,required=False)
        metrics[label]={k:report[k] for k in ("duration_seconds","moving_footage_seconds",
            "moving_footage_fraction","youtube_footage_seconds","unique_visual_families",
            "scenes_without_footage","long_unchanged_images")}
        metrics[label]["shot_count"]=len(rows)
    assert abs(metrics["preserve_all_picture_choices"]["duration_seconds"]-
               metrics["normal_footage_first"]["duration_seconds"])<.001
    actual=sourcing.assess(script,catalogue,timeline,required=False)
    fields=("duration_seconds","moving_footage_seconds","moving_footage_fraction",
            "youtube_footage_seconds","unique_visual_families","scenes_without_footage")
    records={asset["id"]:asset for asset in catalogue["assets"]}
    publishers={};sources={}
    for row in timeline:
        asset=records[row["asset_id"]]
        if asset.get("medium") not in planning.VIDEO:continue
        seconds=max(0,row["global_end"]-row["global_start"]-float(row.get("outro_hold_seconds",0)))
        publisher=str(asset.get("creator") or "Unknown")
        source=asset.get("original_source_url") or asset.get("source_url") or asset["id"]
        publishers[publisher]=publishers.get(publisher,0)+seconds
        sources[source]=sources.get(source,0)+seconds
    return {"scope":"Same saved catalogue, narration, scene orders and current compiler. Only respect_choices changes. No source reinspection or regenerated media.",
            "comparisons":metrics,"actual_finished_timeline":{k:actual[k] for k in fields},
            "difference_percentage_points":round(100*(metrics["normal_footage_first"]["moving_footage_fraction"]-
                metrics["preserve_all_picture_choices"]["moving_footage_fraction"]),3),
            "publishers_by_screen_seconds":dict(sorted(((k,round(v,3)) for k,v in publishers.items()),key=lambda x:-x[1])),
            "source_videos_used":len(sources)}

def inspect_explainer(ident, root, output):
    """Expose saved writing and provider responses without any new generation calls."""
    import re
    from history_of_countries.script import BANNED
    checkpoint=root/"checkpoint"
    subprocess.run(["gh","run","download",ident,"--repo",os.environ["GITHUB_REPOSITORY"],
                    "--name","explainer-checkpoint","--dir",str(checkpoint)],check=True)
    rows=[]
    for path in sorted((checkpoint/"chapters").glob("*.json")):
        data=read_json(path)
        scenes=data.get("scenes",[])
        texts=[s.get("narration","") for s in scenes]
        rows.append({"file":path.name,"words":sum(len(s.split()) for s in texts),
            "passage_words":[len(s.split()) for s in texts],
            "banned":[word for word in BANNED if any(re.search(r"\b"+re.escape(word)+r"\b",s,re.I) for s in texts)],
            "scenes":scenes})
    provider=[]
    for path in sorted((checkpoint/"gemini").glob("*.json")):
        data=read_json(path)
        for candidate in data.get("candidates",[]):
            text="".join(p.get("text","") for p in candidate.get("content",{}).get("parts",[]) if not p.get("thought"))
            try:
                parsed=json.loads(text)
            except (TypeError,ValueError):
                continue
            if isinstance(parsed,dict) and isinstance(parsed.get("scenes"),list):
                provider.append({"file":path.name,"response":parsed})
    direction=[]
    from history_of_countries.doodle_story import normalize_shot
    for path in sorted((checkpoint/"direction").glob("*.json")):
        data=read_json(path)
        issues=[]
        for shot in data.get("shots",[]):
            try:
                normalize_shot(shot,{"beat_id":shot.get("beat_id","unknown")})
            except (Exception,) as exc:
                issues.append({"beat_id":shot.get("beat_id"),"error":str(exc),"raw":shot})
        direction.append({"file":path.name,"beat_ids":[s.get("beat_id") for s in data.get("shots",[])],
                          "issues":issues})
    speech=read_json(checkpoint/"speech/speech.json") if (checkpoint/"speech/speech.json").exists() else None
    summary={"voice":speech.get("voice"),"models":speech.get("models_used"),
             "seconds":sum(s["duration"] for s in speech["scenes"])} if speech else None
    print("EXPLAINER_DIRECTION_INSPECTION "+json.dumps(
        {"run_id":ident,"speech":summary,"batches":direction},ensure_ascii=False),flush=True)
    report={"run_id":ident,"kind":"explainer","saved_chapters":rows,"writing_responses":provider,
            "source":"Saved artifacts only; no new writing, narration or review requests"}
    output.mkdir(parents=True,exist_ok=True)
    save_json(output/"explainer-checkpoint.json",report)
    print("EXPLAINER_CHECKPOINT_INSPECTION "+json.dumps(report,ensure_ascii=False),flush=True)

def main():
    event=read_json(os.environ["GITHUB_EVENT_PATH"])
    if os.environ["GITHUB_EVENT_NAME"]=="workflow_dispatch":
        settings=event.get("inputs",{})
        ident=settings.get("run_id","")
    else:
        changed=subprocess.check_output(["git","diff-tree","--no-commit-id","--name-only","-r","HEAD"],text=True).splitlines()
        paths=[path for path in changed if re.fullmatch(r"production/inspections/[A-Za-z0-9_.-]+\.json",path)]
        if len(paths)!=1:raise SystemExit("Change one inspection request")
        settings=read_json(paths[0])
        ident=str(settings["run_id"])
    if not re.fullmatch(r"[0-9]+",ident):raise SystemExit("Numeric run ID required")
    root=Path("work/production-inspection");root.mkdir(parents=True,exist_ok=True)
    if settings.get("kind")=="explainer":
        inspect_explainer(ident,root,Path("output/production-inspection"))
        return
    for name,folder in (("countries-checkpoint","checkpoint"),("countries-video","video")):
        subprocess.run(["gh","run","download",ident,"--repo",os.environ["GITHUB_REPOSITORY"],"--name",name,
            "--dir",str(root/folder)],check=True)
    catalogue=read_json(root/"checkpoint/media/media.json")
    fields=("id","subject","title","provider","creator","source_url","original_source_url","medium","duration_seconds","derived_from_video","footage_presentation","editorial_observation")
    metadata=[{name:asset.get(name) for name in fields if asset.get(name) is not None} for asset in catalogue["assets"]]
    output=Path("output/production-inspection");output.mkdir(parents=True,exist_ok=True)
    save_json(output/"source-metadata.json",metadata)
    print("COUNTRIES_SOURCE_METADATA "+json.dumps(metadata,ensure_ascii=False),flush=True)
    source=root/"video";movie=source/"final.mp4"
    if not movie.exists():movie=source/"review.mp4"
    checkpoint=root/"checkpoint"
    comparison=compare_edits(read_json(source/"script.json"),read_json(checkpoint/"speech/speech.json"),
        catalogue,read_json(source/"storyboard.json"),read_json(source/"timeline.json"))
    save_json(output/"edit-comparison.json",comparison)
    print("COUNTRIES_EDIT_COMPARISON "+json.dumps(comparison,ensure_ascii=False),flush=True)
    selection=read_json(source/"narrator-selection.json")
    speech={"voice":selection["selected"],"fingerprint":key(ident,selection)}
    script=read_json(source/"script.json")
    heard=review(MediaAPI(root/"gemini"),movie,speech,script,root,output)
    save_json(output/"inspection.json",{"run_id":ident,"scope":"Saved source metadata and actual completed AAC audio only; no source-clip reinspection","listening":heard})
    print("COUNTRIES_INSPECTION "+json.dumps(heard,ensure_ascii=False),flush=True)

if __name__=="__main__":main()
