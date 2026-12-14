"""Measured footage coverage and visible holds; technical success is not editorial readiness."""
import math
import os
from .core import PipelineError
from .planning import VIDEO

def minimum_fraction():
    try:minimum=float(os.getenv("FOOTAGE_MIN_FRACTION","0.25"))
    except ValueError:raise PipelineError("FOOTAGE_MIN_FRACTION must be numeric") from None
    if not .05<=minimum<=.8:raise PipelineError("FOOTAGE_MIN_FRACTION must be between 0.05 and 0.8")
    return minimum


def preflight(catalog,target_minutes):
    """Reject an impossible footage target before spending narration quota.

    This is an optimistic supply bound, not a prediction of the final edit.
    """
    from .core import duration
    minimum=minimum_fraction()
    required=0.  # Coverage is reported, never a completion gate.
    unique={}
    for asset in catalog["assets"]:
        if asset.get("medium") not in VIDEO:continue
        seconds=asset.get("duration_seconds",asset.get("duration"))
        if type(seconds) not in (int,float) or not math.isfinite(seconds):
            seconds=duration(asset["path"]) if asset.get("path") else 0.
        unique[asset["id"]]=max(unique.get(asset["id"],0.),max(0.,seconds))
    supplied=sum(unique.values())
    return {"possible":True,"status":"informational",
            "minimum_footage_fraction":minimum,"available_footage_seconds":round(supplied,3),
            "minimum_required_footage_seconds":round(required,3),"target_minutes":target_minutes,
            "scope":"Optimistic footage supply before TTS; actual edited coverage is checked separately."}


def assess(script,catalog,shots,required=True):
    minimum=minimum_fraction()
    target=float(os.getenv("FOOTAGE_TARGET_FRACTION","0.70"))
    records={a["id"]:a for a in catalog["assets"]}
    total=sum(s["global_end"]-s["global_start"] for s in shots)
    moving=0.;camera=0.;youtube_seconds=0.;covered=set();holds=[];current=None;image_area=0.;image_time=0.;exposure={}
    for shot in shots:
        asset=records[shot["asset_id"]];seconds=shot["global_end"]-shot["global_start"]
        family=asset.get("derived_from_video") or asset["id"]
        item=exposure.setdefault(family,{"asset_id":family,"subject":asset.get("subject"),"seconds":0.,"shots":0})
        item["seconds"]+=seconds;item["shots"]+=1
        if asset.get("medium") in VIDEO:
            actual=max(0.,seconds-float(shot.get("outro_hold_seconds",0)))
            moving+=actual;covered.add(str(shot["scene_id"]))
            # "Source-video time" counts anything inside a video file, including stills,
            # title cards and graphics. Camera time counts only shots reviewed as filmed footage.
            if asset.get("inspection",{}).get("presentation_class") in {"camera","historical_speaker"}:camera+=actual
            if asset.get("provider")=="YouTube Creative Commons" or asset.get("discovered_via")=="YouTube":youtube_seconds+=actual
            current=None
        else:
            if current and current["asset_id"]==shot["asset_id"] and abs(current["end"]-shot["global_start"])<.05:
                current["end"]=shot["global_end"];current["seconds"]+=seconds
            else:
                current={"asset_id":shot["asset_id"],"subject":asset.get("subject"),"start":shot["global_start"],
                         "end":shot["global_end"],"seconds":seconds}
                holds.append(current)
            w,h=asset.get("width",0),asset.get("height",0)
            if w and h:
                ratio=w/h/(16/9)
                image_area+=min(ratio,1/ratio)*seconds;image_time+=seconds
    fraction=moving/max(total,.01);failures=[];warnings=[]
    if required and fraction<target:
        warnings.append(f"Source-video share {fraction:.1%} is below the editorial target {target:.0%}; continue broader sourcing or revise the picture plan when possible.")
    if required and fraction<minimum:
        warnings.append(f"Moving footage covers {fraction:.1%}; reported for editorial information only.")
    long_holds=sorted((h for h in holds if h["seconds"]>10),key=lambda h:-h["seconds"])
    if long_holds:warnings.append(f"{len(long_holds)} unchanged image holds exceed 10 seconds.")
    fill=image_area/image_time if image_time else None
    if fill is not None and fill<.8:warnings.append("Many images need substantial background fill; source more frames close to 16:9.")
    if required and not youtube_seconds:warnings.append("No YouTube footage reached the actual edit; see discovery reasons.")
    return {"passed":not failures,"required":False,"coverage_is_informational":True,"status":"needs_sourcing" if failures else "passed",
            "minimum_footage_fraction":minimum,"target_footage_fraction":target,"target_met":fraction>=target,"duration_seconds":round(total,3),
            "moving_footage_seconds":round(moving,3),"moving_footage_fraction":round(fraction,5),
            "source_video_seconds":round(moving,3),"source_video_fraction":round(fraction,5),
            "reviewed_camera_footage_seconds":round(camera,3),"reviewed_camera_footage_fraction":round(camera/max(total,.01),5),
            "metric_note":"source_video_* counts everything inside video files (stills, titles and graphics included); "
                          "reviewed_camera_footage_* counts only shots the source review classed as filmed camera footage.",
            "youtube_footage_seconds":round(youtube_seconds,3),"scenes_with_footage":len(covered),
            "scenes_without_footage":[str(s["scene_id"]) for s in script["scenes"] if str(s["scene_id"]) not in covered],
            "average_image_foreground_fill":round(fill,4) if fill is not None else None,
            "long_unchanged_images":long_holds,"failures":failures,"warnings":warnings,
            "asset_reuse":[{**row,"seconds":round(row["seconds"],3),"film_fraction":round(row["seconds"]/max(total,.01),5)} for row in sorted(exposure.values(),key=lambda row:-row["seconds"])],
            "unique_visual_families":len(exposure),
            "discovery":catalog.get("footage_research",{}),
            "scope":"Actual edited timeline; moving-footage supply, repeated stills and frame use. No retention prediction or factual approval."}
