"""Inspect saved public source metadata and the completed soundtrack, not source clips."""
from pathlib import Path
import json,os,re,subprocess
from history_of_countries.core import read_json,save_json,key
from history_of_countries.listening import review
from history_of_countries.media_api import MediaAPI

def main():
    event=read_json(os.environ["GITHUB_EVENT_PATH"])
    if os.environ["GITHUB_EVENT_NAME"]=="workflow_dispatch":
        ident=event.get("inputs",{}).get("run_id","")
    else:
        changed=subprocess.check_output(["git","diff-tree","--no-commit-id","--name-only","-r","HEAD"],text=True).splitlines()
        paths=[path for path in changed if re.fullmatch(r"production/inspections/[A-Za-z0-9_.-]+\.json",path)]
        if len(paths)!=1:raise SystemExit("Change one inspection request")
        ident=str(read_json(paths[0])["run_id"])
    if not re.fullmatch(r"[0-9]+",ident):raise SystemExit("Numeric run ID required")
    root=Path("work/production-inspection");root.mkdir(parents=True,exist_ok=True)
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
    selection=read_json(source/"narrator-selection.json")
    speech={"voice":selection["selected"],"fingerprint":key(ident,selection)}
    script=read_json(source/"script.json")
    heard=review(MediaAPI(root/"gemini"),movie,speech,script,root,output)
    save_json(output/"inspection.json",{"run_id":ident,"scope":"Saved source metadata and actual completed AAC audio only; no source-clip reinspection","listening":heard})
    print("COUNTRIES_INSPECTION "+json.dumps(heard,ensure_ascii=False),flush=True)

if __name__=="__main__":main()
