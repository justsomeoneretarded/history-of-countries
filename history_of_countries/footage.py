"""Coordinate YouTube discovery with directly downloadable open footage."""
from pathlib import Path
import os
import hashlib
from .core import save_json,read_json,key
from . import youtube,open_footage,footage_verify
from .footage_policy import VERSION
from .footage_review import REVIEW_POLICY
from .media_api import MediaAPI

def cached_research(script,directory,urls=()):
    """Reuse a completed actual-clip review, including its unsuccessful searches."""
    if os.getenv("YOUTUBE_FORCE_RESEARCH")=="true" or os.getenv("OPEN_FOOTAGE_ALWAYS_RESEARCH")=="true":return None
    path=Path(directory)/"footage-research.json"
    if not path.exists():return None
    report=read_json(path)
    if report.get("script_fingerprint")!=key(script) or report.get("requested_urls")!=list(urls):return None
    if report.get("selection_policy")!=VERSION or report.get("source_review_policy")!=REVIEW_POLICY:return None
    assets=report.get("assets",[])
    if not assets:return None
    root=Path(directory).resolve()
    try:
        for asset in assets:
            movie=Path(asset["path"])
            if (not movie.resolve().is_relative_to(root) or not movie.is_file()
                or hashlib.sha256(movie.read_bytes()).hexdigest()!=asset["sha256"]):return None
    except (OSError,KeyError,TypeError,ValueError):return None
    return report

def unique_excerpts(assets):
    """Keep the longest verified nonoverlapping intervals, in catalogue order."""
    accepted=set();intervals={}
    def length(asset):
        if asset.get("duration_seconds") is not None:return float(asset["duration_seconds"])
        return float(asset.get("source_end_seconds",0))-float(asset.get("source_start_seconds",0))
    for asset in sorted(assets,key=length,reverse=True):
        source=asset.get("original_source_url") or asset.get("source_url")
        start,end=asset.get("source_start_seconds"),asset.get("source_end_seconds")
        if source and isinstance(start,(int,float)) and isinstance(end,(int,float)):
            if any(min(end,b)-max(start,a)>.1 for a,b in intervals.get(source,[])):continue
            intervals.setdefault(source,[]).append((start,end))
        accepted.add(asset["id"])
    return [asset for asset in assets if asset["id"] in accepted]


def retain_after_edit(script,directory):
    """Keep existing first source observations when an explicitly requested edit changes words."""
    if os.getenv("RETAIN_REVIEWED_MEDIA")!="true":return None
    directory=Path(directory);root=directory.resolve();saved=None
    for relative in ("footage-research.json","youtube/discovery.json","open-footage/discovery.json"):
        path=directory/relative
        if not path.exists():continue
        report=read_json(path);valid=[]
        for asset in report.get("assets",[]):
            try:
                local=Path(asset["path"]).resolve()
                if (local.is_relative_to(root) and local.is_file()
                    and hashlib.sha256(local.read_bytes()).hexdigest()==asset.get("sha256")):
                    valid.append(asset)
            except (OSError,KeyError,TypeError,ValueError):continue
        if not valid:continue
        if report.get("script_fingerprint")!=key(script):
            report["source_observation_script_fingerprint"]=report.get("source_observation_script_fingerprint") or report.get("script_fingerprint")
            report["script_fingerprint"]=key(script)
            report["source_observations_retained"]=True
            report["assignment_scope"]="Existing first source observations reused for a rewritten story; no second source or excerpt inspection."
            report["assets"]=valid
            report["scenes"]={str(scene["scene_id"]):[asset["id"] for asset in valid] for scene in script["scenes"]}
            save_json(path,report)
        if relative=="footage-research.json":saved=report
    return saved

def discover(script,directory,urls=()):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    retained=retain_after_edit(script,directory)
    reused=cached_research(script,directory,urls)
    if reused is not None:
        print("Reusing completed footage research and first source observations; local file hashes verified.",flush=True)
        return reused
    yt=youtube.bounded(script,directory/"youtube",urls)
    combined={"script_fingerprint":key(script),"requested_urls":list(urls),"assets":list(yt["assets"]),"scenes":{k:list(v) for k,v in yt["scenes"].items()},
              "provider_status":list(yt["provider_status"]),"inspection_reports":list(yt.get("inspection_reports",[]))}
    if retained:
        combined["assets"]=[*retained["assets"],*combined["assets"]]
        for ident,ids in retained.get("scenes",{}).items():
            combined["scenes"][ident]=list(dict.fromkeys(combined["scenes"].get(ident,[])+ids))
        current_sources={row.get("source_id") for row in combined["inspection_reports"]}
        combined["inspection_reports"]+= [row for row in retained.get("inspection_reports",[]) if row.get("source_id") not in current_sources]
        combined["source_observations_retained"]=True
        combined["source_observation_script_fingerprint"]=retained.get("source_observation_script_fingerprint") or retained.get("script_fingerprint")
        combined["assignment_scope"]="First source observations retained across an editorial rewrite; no second source or excerpt inspection."
    api=MediaAPI(directory.parent/"gemini")
    expected=sum(len(s["narration"].split()) for s in script["scenes"])/165*60
    supplied=sum(a.get("duration_seconds",0) for a in yt["assets"])
    direct={"summary":{}}
    if supplied<expected*.35 or os.getenv("OPEN_FOOTAGE_ALWAYS_RESEARCH")=="true" or retained is None:
        direct=open_footage.discover(api,script,directory/"open-footage",
                                    max_reviews=int(os.getenv("OPEN_FOOTAGE_REVIEW_LIMIT","24")))
        combined["assets"]+=direct["assets"]
        combined["provider_status"]+=direct["provider_status"]
        combined["inspection_reports"]+=direct.get("inspection_reports",[])
        for ident,ids in direct["scenes"].items():
            combined["scenes"].setdefault(ident,[]).extend(ids)
    acquired=list({asset["id"]:asset for asset in combined["assets"]}.values())
    combined["selection_policy"]=VERSION
    combined["source_review_policy"]=REVIEW_POLICY
    combined["second_inspection"]=False
    checks=[]  # Source review is the only editorial inspection.
    verified=unique_excerpts(acquired)
    ids={asset["id"] for asset in verified}
    combined["assets"]=verified
    combined["scenes"]={scene:[aid for aid in assigned if aid in ids] for scene,assigned in combined["scenes"].items()
                         if any(aid in ids for aid in assigned)}
    combined["excerpt_verification"]=checks
    combined["provider_status"]+=[{"provider":"Actual-excerpt inspection","source_id":row["asset_id"],
        "status":"available" if row["passed"] else "skipped","reason":row["reason"]} for row in checks]
    youtube_ids={asset["id"] for asset in yt["assets"]}
    yt_final=[asset for asset in verified if asset["id"] in youtube_ids]
    open_final=[asset for asset in verified if asset["id"] not in youtube_ids]
    def verified_summary(source,final):
        covered={str(asset.get("inspection",{}).get("scene_id")) for asset in final if asset.get("inspection",{}).get("scene_id") is not None}
        return {**source,"acquired_clips":source.get("accepted_clips",0),"acquired_seconds":source.get("accepted_seconds",0),
                "accepted_clips":len(final),"accepted_seconds":round(sum(asset.get("duration_seconds",0) for asset in final),2),
                "actual_excerpt_check":False,"selection_policy":VERSION,
                "scenes_with_footage":len(covered),
                "uncovered_scene_ids":[str(scene["scene_id"]) for scene in script["scenes"] if str(scene["scene_id"]) not in covered]}
    combined["summary"]={"youtube":verified_summary(yt.get("summary",{}),yt_final),
        "open_sources":verified_summary(direct.get("summary",{}),open_final),"acquired_clips":len(acquired),
        "accepted_clips":len(combined["assets"]),"accepted_seconds":round(sum(a.get("duration_seconds",0) for a in combined["assets"]),2),
        "scenes_with_footage":len(combined["scenes"]),"total_scenes":len(script["scenes"])}
    save_json(directory/"footage-research.json",combined)
    return combined
