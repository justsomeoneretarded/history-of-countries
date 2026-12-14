"""Read untrusted workflow inputs as data, never interpolate them into shell code."""
from pathlib import Path
import argparse,json,os,re,subprocess
from history_of_countries.runner import validate_request
from history_of_countries.core import save_json,key
from history_of_countries.voices import needs_custom
from history_of_countries.editorial_story import available_drafts

def configure():
    event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    if os.environ.get("GITHUB_EVENT_NAME")=="workflow_dispatch":
        raw=event.get("inputs",{})
        request={"title":raw.get("title",""),"brief":raw.get("brief",""),
          "voice":raw.get("voice","auto"),"minutes":float(raw.get("minutes",8.75)),
          "youtube":str(raw.get("youtube","true")).lower()=="true",
          "refresh_footage":str(raw.get("refresh_footage","false")).lower()=="true",
          "reuse_accepted_narration":str(raw.get("reuse_accepted_narration","false")).lower()=="true",
          "youtube_urls":[x for x in re.split(r"[\s,]+",raw.get("youtube_urls","")) if x],
          "phase":raw.get("phase","full"),"review_cut":str(raw.get("review_cut","false")).lower()=="true","resume_run":raw.get("resume_run",""),
          "resume_repository":raw.get("resume_repository") or os.environ["GITHUB_REPOSITORY"],
          "resume_artifact":raw.get("resume_artifact","countries-checkpoint"),
          "footage_resume_run":raw.get("footage_resume_run",""),
          "source_windows_run":raw.get("source_windows_run",""),
          "source_windows_artifact":raw.get("source_windows_artifact","download-check"),
          "youtube_review_limit":int(raw.get("youtube_review_limit",64)),
          "fact_check_strict":str(raw.get("fact_check_strict","false")).lower()=="true"}
    else:
        paths=subprocess.check_output(["git","diff-tree","--no-commit-id","--name-only","-r","HEAD"],text=True).splitlines()
        paths=[p for p in paths if re.fullmatch(r"production/requests/[A-Za-z0-9_.-]+\.json",p)]
        if len(paths)!=1:raise SystemExit("Change exactly one production/requests JSON per production commit")
        request=json.loads(Path(paths[0]).read_text())
    request=validate_request(request)
    run=str(request.get("resume_run",""));repo=request.get("resume_repository") or os.environ["GITHUB_REPOSITORY"]
    artifact=request.get("resume_artifact","countries-checkpoint")
    extra=str(request.get("footage_resume_run",""))
    if extra and not re.fullmatch(r"[0-9]+",extra):raise SystemExit("Numeric extra footage run ID required")
    if run and not re.fullmatch(r"[0-9]+",run):raise SystemExit("Numeric resume run ID required")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",repo):raise SystemExit("owner/repository resume source required")
    if artifact not in {"countries-checkpoint","directed-checkpoint","director-audio","footage-research"}:raise SystemExit("Unsupported checkpoint artifact")
    source_run=str(request.get("source_windows_run",""))
    if source_run and not re.fullmatch(r"[0-9]+",source_run):raise SystemExit("Numeric acquired-source run ID required")
    source_artifact=str(request.get("source_windows_artifact","download-check"))
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,120}",source_artifact):raise SystemExit("Use a source artifact name")
    review_limit=int(request.get("youtube_review_limit",os.getenv("YOUTUBE_REVIEW_LIMIT","64")))
    if not 1<=review_limit<=64:raise SystemExit("Source review budget must be 1 to 64")
    save_json("work/input.json",request)
    with open(os.environ["GITHUB_ENV"],"a") as env:
        env.write("NARRATION_NEEDS_CUSTOM="+str(needs_custom(request["voice"]) and not request.get("reuse_accepted_narration",False)).lower()+"\n")
        env.write("REUSE_ACCEPTED_NARRATION="+str(request.get("reuse_accepted_narration",False)).lower()+"\n")
        env.write("SOURCE_WINDOWS_RUN="+source_run+"\nSOURCE_WINDOWS_ARTIFACT="+source_artifact+"\nYOUTUBE_REVIEW_LIMIT="+str(review_limit)+"\n")
        env.write("YOUTUBE_FORCE_RESEARCH="+str(request.get("refresh_footage") is True).lower()+"\n")
        env.write("RETAIN_REVIEWED_MEDIA="+str(request.get("retain_reviewed_media",False)).lower()+"\n")
        env.write("OPEN_FOOTAGE_ALWAYS_RESEARCH="+str(request.get("broaden_sources",False)).lower()+"\n")
        env.write("VIDEO_PHASE="+request["phase"]+"\nRESUME_RUN="+run+"\nRESUME_REPOSITORY="+repo+"\nRESUME_ARTIFACT="+artifact+"\nEXTRA_FOOTAGE_RUN="+extra+"\n")
    print(json.dumps({k:request[k] for k in ("title","voice","minutes","phase","youtube")}))

def restore(media_only=False):
    import shutil
    source=Path("work/footage-restore" if media_only else "work/restore");destination=Path("work/countries")
    destination.mkdir(parents=True,exist_ok=True)
    names=["script.json","script.txt","research.json","request.json","style-profile.json",
      "writing-metrics.json","editorial-writing.json","narration-metrics.json","directed-packaging.json","thumbnail-choice.json","director-corrections.json",
      "reference-edit.json","reference-base-script.json","reference-edited-script.json","reference-picture-timeline.json","spoken-reference-inputs.json",
      "speech","director-chapters","voice-auditions"]
    if os.getenv("RESUME_ARTIFACT") in {"countries-checkpoint","footage-research"}:
        names+=["gemini","media"]
    if os.getenv("RESUME_ARTIFACT")=="countries-checkpoint":
        names+=["simple-render","storyboard.json","finished-frame-review","finished-frame-review-latest.json"]
    request=json.loads(Path("work/input.json").read_text())
    if request.get("fresh_pictures") is True:
        names=[name for name in names if name not in {"simple-render","storyboard.json"}]
    if media_only:names=["media"]
    for name in names:
        path=source/name
        if path.is_dir():shutil.copytree(path,destination/name,dirs_exist_ok=True)
        elif path.is_file():shutil.copy2(path,destination/name)
    if not media_only:
        accepted_script=source/"script.json";accepted_board=destination/"storyboard.json";progress=source/"progress.json"
        if accepted_script.exists() and accepted_board.exists() and progress.exists():
            status=json.loads(progress.read_text());board=json.loads(accepted_board.read_text())
            if status.get("complete") is True and not board.get("script_fingerprint"):
                board["script_fingerprint"]=key(json.loads(accepted_script.read_text()))
                save_json(accepted_board,board)
    # A narrator change must not alter the writing fingerprint of an accepted story.
    if not media_only:
        story_path=destination/"script.json";settings_path=destination/"request.json"
        if story_path.exists() and settings_path.exists():
            accepted=json.loads(story_path.read_text());settings=json.loads(settings_path.read_text())
            same_story=all(request.get(k)==settings.get(k) for k in ("title","brief","minutes"))
            if same_story and accepted.get("title")==request.get("title"):
                rate=request.get("script_target_wpm",settings.get("script_target_wpm",accepted.get("script_target_words_per_minute",160)))
                if type(rate) in (int,float) and 100<=rate<=210:
                    request["script_target_wpm"]=rate
                    request["retained_script_for_narrator"]=True
                    save_json("work/input.json",request)
    # Workflow dispatch does not require the caller to know how the accepted
    # story was written. Recover its draft mode only for unchanged story inputs.
    if not media_only and request.get("editorial_draft") is None:
        script_path=destination/"script.json";settings_path=destination/"request.json"
        if script_path.exists() and settings_path.exists():
            accepted=json.loads(script_path.read_text());settings=json.loads(settings_path.read_text())
            same_story=all(request.get(k)==settings.get(k) for k in ("title","brief","minutes"))
            name=settings.get("editorial_draft")
            # Checkpoints from before drafts were recorded in request.json.
            if name is None and "ethiop" in str(request.get("title","")).casefold():name="ethiopia"
            if (same_story and accepted.get("title")==request.get("title")
                and str(accepted.get("provenance","")).startswith("original_director_draft")
                and name in available_drafts()):
                request["editorial_draft"]=name
                save_json("work/input.json",request)
                print("Recovered the accepted "+name+" writing mode from its checkpoint.")
    # Research checkpoints and production checkpoints have different work roots.
    # Rebase only local media-file fields; source URLs, claims and hashes stay intact.
    root=destination.resolve()
    def rebase(value):
        if isinstance(value,list):return [rebase(v) for v in value]
        if not isinstance(value,dict):return value
        result={}
        for field,item in value.items():
            if field in {"path","local_path"} and isinstance(item,str) and item.startswith("/"):
                for marker in ("/work/footage/","/work/countries/"):
                    if marker not in item:continue
                    candidate=(root/item.split(marker,1)[1]).resolve()
                    if not candidate.is_relative_to(root):raise SystemExit("Checkpoint media path escapes the work directory")
                    item=str(candidate);break
            result[field]=rebase(item)
        return result
    for path in (destination/"media").rglob("*.json") if (destination/"media").exists() else []:
        before=json.loads(path.read_text());after=rebase(before)
        if after!=before:save_json(path,after)
    if media_only:
        original=source/"script.json";accepted=destination/"script.json"
        reviewed=destination/"media/footage-research.json"
        yt=destination/"media/youtube/discovery.json"
        if original.exists() and accepted.exists() and reviewed.exists() and yt.exists():
            actual=json.loads(original.read_text())
            if key(actual)==key(json.loads(accepted.read_text())):
                report=json.loads(reviewed.read_text())
                query_source=json.loads(yt.read_text())
                if query_source.get("script_fingerprint")==key(actual):
                    report["script_fingerprint"]=key(actual)
                    report["requested_urls"]=query_source.get("requested_urls",[])
                    save_json(reviewed,report)
                    print("The imported completed footage research matches the accepted script.")
    shutil.rmtree(source,ignore_errors=True)
    print("Restored writing, available narration and licensed media; local media paths now use this run's work directory.")

def restore_source_windows():
    """Import raw acquired bytes only; no source is editorially approved here."""
    import shutil
    from history_of_countries.core import probe
    source=Path("work/source-windows")
    destination=Path("work/countries/media/youtube/clips")
    destination.mkdir(parents=True,exist_ok=True)
    count=0
    for movie in source.rglob("youtube-*.mp4"):
        if not re.fullmatch(r"youtube-[A-Za-z0-9_-]{11}-[0-9]+-[0-9]+",movie.stem):continue
        meta=probe(movie)
        if float(meta["format"]["duration"])<=0 or not any(s.get("codec_type")=="video" for s in meta["streams"]):continue
        shutil.copy2(movie,destination/movie.name)
        sidecar=movie.with_suffix(".acquisition.json")
        if sidecar.exists():shutil.copy2(sidecar,destination/sidecar.name)
        count+=1
    if not count:raise SystemExit("The acquired-source artifact contains no playable windows")
    print(f"Imported {count} raw source windows. They still require their first Gemini source review.",flush=True)
    shutil.rmtree(source,ignore_errors=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("command",choices=("configure","restore","restore-media","restore-source-windows"))
    args=parser.parse_args()
    if args.command=="configure":configure()
    elif args.command=="restore-source-windows":restore_source_windows()
    else:restore(media_only=args.command=="restore-media")
