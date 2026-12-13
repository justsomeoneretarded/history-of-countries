"""Title and short brief to a simple narrated archival video on GitHub Actions."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
from .core import ROOT,PipelineError,read_json,save_json,ffmpeg,duration,key
from .gemini import QuotaDeferred
from .media_api import MediaAPI
from .editorial_story import available_drafts
from .voices import ALL_VOICES,canonical_voice,target_word_rate
from . import director_script,bootstrap,media,planning,editing,packaging,quality,sourcing
from .audio_edit import mix
from .director_sound import compose

DEFAULT_BRIEF="Tell an original, absorbing history of Ethiopia from Aksum through the November 2022 Pretoria agreement. Begin inside the Adwa reversal, connect centuries through decisions and consequences, and pay off the opening question at the end. Conversational, clear, lightly ironic about rulers' mistakes, sober about suffering. Real historical photographs and footage only. Preserve complete source images, prefer widescreen compositions, use minimal on-screen dates and no animated graphics."

def validate_request(raw):
    if not isinstance(raw,dict):raise PipelineError("Request must be an object")
    request={"title":"The Entire History of Ethiopia","brief":DEFAULT_BRIEF,"voice":"auto","minutes":8.75,"youtube":True,"youtube_urls":[],"phase":"full","editorial_draft":None,"review_cut":False,**raw}
    if not isinstance(request["title"],str) or not 1<=len(request["title"].strip())<=200:raise PipelineError("Supply a title of 1–200 characters")
    if not isinstance(request["brief"],str) or not 1<=len(request["brief"].strip())<=6000:raise PipelineError("Supply a brief of 1–6000 characters")
    request["voice"]=canonical_voice(request["voice"])
    if type(request["minutes"]) not in (int,float) or not .5<=request["minutes"]<=10:raise PipelineError("Choose 0.5–10 minutes")
    if "script_target_wpm" in request and (type(request["script_target_wpm"]) not in (int,float) or not 100<=request["script_target_wpm"]<=210):raise PipelineError("Use a bounded saved script rate")
    if type(request["review_cut"]) is not bool:raise PipelineError("review_cut must be true or false")
    if type(request["youtube"]) is not bool:raise PipelineError("youtube must be true or false")
    if request["phase"] not in {"full","preview","voice"}:raise PipelineError("Choose full, preview or voice")
    if not isinstance(request["youtube_urls"],list) or len(request["youtube_urls"])>8:raise PipelineError("Supply at most eight YouTube URLs")
    if request["editorial_draft"] is not None and request["editorial_draft"] not in available_drafts():raise PipelineError("Unknown editorial draft")
    if type(request.get("preview_scene_count",3)) is not int or not 1<=request.get("preview_scene_count",3)<=150:raise PipelineError("Preview scene count must be 1 to 150")
    for field in ("preview_full_research","retain_reviewed_media","broaden_sources","reuse_catalogue","reuse_accepted_narration","refine_saved_preview"):
        if field in request and type(request[field]) is not bool:raise PipelineError(field+" must be true or false")
    for url in request["youtube_urls"]:media.youtube.video_id(url)
    return request

def picture_plan(api,script,speech,catalog,work,request,profile):
    """Retain the reviewed cut for a targeted correction of the same story."""
    path=Path(work)/"storyboard.json"
    if (request.get("shot_replacements") or request.get("scene_asset_orders")) and path.exists():
        saved=read_json(path)
        if (saved.get("script_fingerprint")==key(script) and saved.get("mode","").startswith("Gemini")
            and not saved.get("model_error")):
            try:orders=planning.validate_order(saved,script,catalog)
            except PipelineError:pass
            else:
                print("Reusing the reviewed Gemini picture plan for explicit director corrections.",flush=True)
                return planning.shots(script,speech,catalog,orders,fps=editing.PROFILES[profile][2],
                    prefer_planned=True,motion_first=True,respect_choices=True),saved
    return planning.make(api,script,speech,catalog,work)

def director_intent(request,work,script,catalog):
    """Keep explicit corrections on checkpoints for the same accepted story."""
    path=Path(work)/"director-corrections.json"
    if "shot_replacements" in request:
        replacements=request["shot_replacements"]
        save_json(path,{"script_fingerprint":key(script),"shot_replacements":replacements})
        return replacements
    if "prior_shot_replacements" in request:
        candidates=request["prior_shot_replacements"]
        if not isinstance(candidates,dict):raise PipelineError("Prior corrections must map asset IDs")
        available={asset["id"] for asset in catalog["assets"]}
        replacements={source:targets for source,targets in candidates.items()
            if source in available and all(target in available for target in ([targets] if isinstance(targets,str) else targets))}
        save_json(path,{"script_fingerprint":key(script),"shot_replacements":replacements})
        return replacements
    if not path.exists():return {}
    saved=read_json(path)
    if saved.get("script_fingerprint")!=key(script):return {}
    available={asset["id"] for asset in catalog["assets"]}
    return {source:targets for source,targets in saved.get("shot_replacements",{}).items()
        if source in available and all(target in available for target in ([targets] if isinstance(targets,str) else targets))}

def apply_director_replacements(script,speech,catalog,storyboard,replacements,fps=30):
    """Recompile explicit finished-film corrections against the approved library."""
    if not replacements:return None,storyboard
    if not isinstance(replacements,dict):raise PipelineError("Shot replacements must map library IDs to library IDs")
    records={asset["id"]:asset for asset in catalog["assets"]};choices={}
    for original,targets in replacements.items():
        targets=[targets] if isinstance(targets,str) else targets
        if original not in records or not isinstance(targets,list) or not targets or any(
            not isinstance(target,str) or target not in records for target in targets):
            raise PipelineError("A director replacement selected an unknown library asset")
        choices[original]=targets
    explicit_targets={target for targets in choices.values() for target in targets}
    for asset in catalog["assets"]:
        parent=asset.get("derived_from_video")
        if parent in choices and asset["id"] not in choices and asset["id"] not in explicit_targets:
            choices[asset["id"]]=list(choices[parent])
    excluded=set(choices)-explicit_targets
    # This is the director's current edit, not source eligibility. Keep the catalogue intact.
    allowed={ident:[aid for aid in ids if aid not in excluded] for ident,ids in catalog["scenes"].items()}
    orders={};counts={};changes=[]
    for row in storyboard["scenes"]:
        ident=str(row["scene_id"]);orders[ident]=[]
        for index,original in enumerate(row["asset_ids"]):
            target=original
            if original in choices:
                occurrence=counts.get(original,0);counts[original]=occurrence+1
                target=choices[original][occurrence%len(choices[original])]
                companions=[asset["id"] for asset in catalog["assets"] if asset.get("derived_from_video")==target]
                allowed[ident]=list(dict.fromkeys([target,*companions,*allowed[ident]]))
                changes.append({"scene_id":ident,"cue":index,"from":original,"to":target})
            orders[ident].append(target)
    revised={**storyboard,"mode":storyboard.get("mode","")+"+director_corrections",
        "director_replacements":changes,"scenes":[{"scene_id":ident,"asset_ids":ids} for ident,ids in orders.items()]}
    shots=planning.shots(script,speech,{**catalog,"scenes":allowed},orders,fps=fps,
        prefer_planned=True,motion_first=True,respect_choices=True)
    return shots,revised

def apply_scene_orders(script,speech,catalog,storyboard,overrides,fps=30):
    """Compile explicit director choices without changing source eligibility."""
    if not overrides:return None,storyboard
    if not isinstance(overrides,dict):raise PipelineError("Scene asset orders must map scene IDs to picture lists")
    known={str(scene["scene_id"]) for scene in script["scenes"]}
    records={asset["id"] for asset in catalog["assets"]}
    orders={str(row["scene_id"]):list(row["asset_ids"]) for row in storyboard["scenes"]}
    allowed={ident:list(ids) for ident,ids in catalog["scenes"].items()}
    for ident,ids in overrides.items():
        if ident not in known:raise PipelineError("A directed order selected an unknown scene")
        if not isinstance(ids,list) or not 1<=len(ids)<=500 or any(not isinstance(aid,str) or aid not in records for aid in ids):
            raise PipelineError("A directed order selected an unknown library asset")
        orders[ident]=list(ids)
        allowed[ident]=list(dict.fromkeys(ids+allowed.get(ident,[])))
    revised={**storyboard,"mode":storyboard.get("mode","")+"+directed_scene_orders",
        "directed_scenes":list(overrides),
        "scenes":[{"scene_id":ident,"asset_ids":ids} for ident,ids in orders.items()]}
    return planning.shots(script,speech,{**catalog,"scenes":allowed},orders,fps=fps,
        prefer_planned=True,motion_first=True,respect_choices=True),revised

def audio_packet_hash(movie):
    """Compare encoded AAC packets independently of picture or container metadata."""
    return ffmpeg("-i",movie,"-map","0:a:0","-c:a","copy","-f","hash","-hash","sha256","-").strip()

def render(script,speech,catalog,work,output,profile,api=None,full_script=None,request=None,picture_timeline=None):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    work=Path(work);directory=work/"simple-render";directory.mkdir(parents=True,exist_ok=True)
    if picture_timeline is None:
        shots,storyboard=picture_plan(api,script,speech,catalog,work,request or {},profile)
        directed,revised=apply_director_replacements(script,speech,catalog,storyboard,
            director_intent(request or {},work,script,catalog),fps=editing.PROFILES[profile][2])
        if directed is not None:
            shots,storyboard=directed,revised
            print("DIRECTOR_REPLACEMENTS "+json.dumps(storyboard["director_replacements"]),flush=True)
        ordered,revised=apply_scene_orders(script,speech,catalog,storyboard,
            (request or {}).get("scene_asset_orders"),fps=editing.PROFILES[profile][2])
        if ordered is not None:
            shots,storyboard=ordered,revised
            print("DIRECTED_SCENES "+json.dumps(storyboard["directed_scenes"]),flush=True)
    else:
        import copy
        shots=copy.deepcopy(picture_timeline)
        storyboard={"mode":"targeted_finished_picture_repair" if (request or {}).get("targeted_picture_repair") else "preserved_picture_sequence_for_narration","script_fingerprint":key(script),
            "scope":"Saved timing and unaffected cuts retained; flagged pictures replaced from the saved library." if (request or {}).get("targeted_picture_repair") else "Existing asset order and source-time windows retained; timing follows revised speech.",
            "scenes":[{"scene_id":str(scene["scene_id"]),"asset_ids":[row["asset_id"] for row in shots if str(row["scene_id"])==str(scene["scene_id"])]} for scene in script["scenes"]]}
    outro=1.2 if profile=="cinematic" else 0.
    if outro:
        extra=outro-float(shots[-1].get("outro_hold_seconds",0))
        shots[-1]["outro_hold_seconds"]=outro
        shots[-1]["frames"]+=round(extra*editing.PROFILES[profile][2])
        shots[-1]["global_end"]+=extra
    save_json(output/"storyboard.json",storyboard);save_json(output/"timeline.json",shots)
    records={a["id"]:a for a in catalog["assets"]}
    sourcing_report=sourcing.assess(script,catalog,shots,required=bool((request or {}).get("youtube",False)))
    save_json(output/"sourcing.json",sourcing_report)
    paths=[]
    for index,shot in enumerate(shots):
        print(f'Editing shot {index+1}/{len(shots)}, scene {shot["scene_id"]}: {records[shot["asset_id"]]["subject"][:75]}',flush=True)
        paths.append(editing.render_shot(records[shot["asset_id"]],shot,directory/"shots",profile))
        save_json(work/"progress.json",{"stage":"visuals","rendered_shots":index+1,"shot_count":len(shots),"seconds":shot["global_end"],"complete":False})
    silent=directory/"picture.mp4";editing.concat(paths,silent)
    width,height,fps=editing.PROFILES[profile]
    editing.captions(script,speech,output,width,height)
    narration_seconds=sum(s["duration"] for s in speech["scenes"])
    expected=narration_seconds+outro
    review_cut=bool((request or {}).get("review_cut",False))
    final=output/("review.mp4" if review_cut else "final.mp4")
    retained_audio=(request or {}).get("preserve_encoded_audio")
    audio_reused=False
    if retained_audio:
        retained_audio=Path(retained_audio)
        if abs(duration(retained_audio)-expected)>.06:raise PipelineError("The saved soundtrack has different timing")
        original_audio=audio_packet_hash(retained_audio)
        ffmpeg("-i",silent,"-i",retained_audio,"-map","0:v:0","-map","1:a:0","-t",str(expected),
            "-c:v","copy","-c:a","copy","-movflags","+faststart",final,timeout=max(900,expected*3))
        final_audio=audio_packet_hash(final)
        if original_audio!=final_audio:raise PipelineError("A picture-only repair changed encoded audio packets")
        audio_reused=True
        save_json(output/"picture-only-audio.json",{"encoded_audio_preserved":True,
            "before_packet_hash":original_audio,"after_packet_hash":final_audio})
    else:
        mixed,filters,timing=mix(speech,shots,work/"speech",directory,[{"before_scene_id":None,"seconds":outro}] if outro else [],output,soundtrack_builder=compose)
        for name in ("music-credits.json","music-credits.txt","soundtrack.json"):
            shutil.copy2(directory/name,output/name)
        ffmpeg("-i",silent,"-i",mixed,"-af",filters,
          "-map","0:v:0","-map","1:a:0","-t",str(expected),"-c:v","copy",
          "-c:a","aac","-b:a","192k","-ar","48000","-movflags","+faststart",final,timeout=max(900,expected*3))
    used={s["asset_id"] for s in shots}
    save_json(output/"render.json",{"style":"simple-archival-editor","duration":duration(final),"profile":profile,
      "voice":speech["voice"],"credits_seconds":0,"interlude_seconds":0,"outro_seconds":outro,"source_crop":False,"image_animation":False})
    quality_assets={"film":{"assets":[{"source_url":records[i]["source_url"]} for i in used]}}
    black_repairs=[]
    try:
        report=quality.inspect(final,script,speech,quality_assets,output)
    except PipelineError:
        failed=read_json(output/"quality.json") if (output/"quality.json").exists() else {}
        if failed.get("failures")!=["Unexpected black interval over one second"]:raise
        report=failed
    # Short detected gaps also interrupt the narration even when below the failure threshold.
    if report.get("black_intervals"):
        repaired,black_repairs=editing.repair_black_intervals(final,report["black_intervals"],directory/"black-repair")
        if black_repairs:
            repaired.replace(final)
            report=quality.inspect(final,script,speech,quality_assets,output)
            report["black_gap_repairs"]=black_repairs
            report["repair_audio"]="Original encoded soundtrack copied unchanged"
            save_json(output/"quality.json",report)
            print("BLACK_GAP_REPAIR "+json.dumps(black_repairs),flush=True)
        elif not report.get("passed"):raise PipelineError("Detected black intervals could not be repaired")
    evidence=read_json(work/"research.json") if (work/"research.json").exists() else {"sources":[]}
    save_json(output/"sources.json",evidence)
    selected={**catalog,"assets":[a for a in catalog["assets"] if a["id"] in used]}
    packaging.package(api,script,speech,selected,output,work,thumbnail_pool=catalog,thumbnail_copy=(request or {}).get("thumbnail_copy"))
    if (work/"editorial-writing.json").exists():shutil.copy2(work/"editorial-writing.json",output/"story-notes.json")
    save_json(output/"media-discovery.json",{"provider_status":catalog.get("provider_status",[]),
      "used_images":len([i for i in used if records[i].get("medium") not in planning.VIDEO]),
      "used_videos":len([i for i in used if records[i].get("medium") in planning.VIDEO]),
      "used_youtube_videos":len([i for i in used if records[i].get("provider")=="YouTube Creative Commons" or records[i].get("discovered_via")=="YouTube"]),
      "deep_search":catalog.get("footage_research",{})})
    full=profile=="cinematic" and (request or {}).get("phase")=="full"
    film_seconds=duration(final)
    target_seconds=float((request or {}).get("minutes",film_seconds/60))*60
    # The requested runtime describes the finished film, including its short ending.
    # Allow one second for approximate minute targets and frame rounding.
    runtime_within_target=.9*target_seconds-1<=film_seconds<=1.1*target_seconds+1
    runtime_warning=None
    if full and not runtime_within_target:
        if speech.get("selection",{}).get("fallback_used") or (request or {}).get("retained_script_for_narrator"):
            runtime_warning="Complete accepted narration retained; the selected narrator changed the approximate target runtime."
            print("FALLBACK_RUNTIME "+json.dumps({"actual_seconds":film_seconds,"target_seconds":target_seconds,"warning":runtime_warning}),flush=True)
        else:raise PipelineError("The full film missed the target duration")
    query_path=work/"media/youtube/query-plan.json"
    if query_path.exists():
        plan=read_json(query_path)
        outcomes=[row for row in catalog.get("provider_status",[]) if row.get("query")]
        save_json(output/"search-terms.json",{"youtube_plan":plan,"provider_search_outcomes":outcomes,
                  "scope":"Saved planned queries plus recorded search outcomes; planned is not the same as successfully searched."})
        lines=["YOUTUBE SEARCH PLAN","Planned terms; see search-terms.json for recorded outcomes.",""]
        for scene in script["scenes"]:
            ident=str(scene["scene_id"]);lines.append("SCENE "+ident)
            lines += [f'[{row.get("search_tier","subject")}] {row["query"]}' for row in plan.get("queries",[])
                      if ident in row.get("scene_ids",[row["scene_id"]])]
            lines.append("")
        (output/"search-terms.txt").write_text("\n".join(lines)+"\n")
    save_json(output/"delivery.json",{"upload_ready":bool(full and report["passed"] and sourcing_report["passed"] and not review_cut),"preview":not full,
      "duration_seconds":expected,"voice":speech["voice"],"runtime_within_target":runtime_within_target,"target_seconds":target_seconds,"runtime_warning":runtime_warning,"technical_passed":report["passed"],"sourcing_passed":sourcing_report["passed"],
      "review_cut":review_cut,
      "status":"review_cut" if review_cut else "upload_ready" if full and report["passed"] and sourcing_report["passed"] else "needs_sourcing" if not sourcing_report["passed"] else "preview",
      "visual_style":"Complete historical images and real footage, phrase-aligned cuts, discreet dates and no animation",
      "source_crop":False,"image_animation":False,"outro_seconds":outro,
      "youtube_published":False,"quality_scope":"Encoded-media, timing, speech-verification and provenance checks; no animation-score approval stage"})
    save_json(output/"framing.json",{"source_crop":False,"image_animation":False,
      "fit":"Complete foreground contained proportionally within the output frame; prefer native widescreen media",
      "frame_size":[width,height],
      "date_only_overlay":True,"shots":len(shots),
      "video_continuity":"Consecutive footage cuts use increasing source offsets"})
    listening_path=output/"final-listening.json"
    prior_listening=read_json(listening_path) if listening_path.exists() else {}
    if audio_reused and prior_listening.get("assessed"):
        prior_listening["encoded_audio_reused"]=True
        prior_listening["reuse_scope"]="Identical encoded AAC packets; previous listening assessment retained"
        save_json(listening_path,prior_listening)
    elif api is not None:
        from .listening import review as listen
        listen(api,final,speech,script,work,output)
    if full and not sourcing_report["passed"]:
        save_json(work/"progress.json",{"stage":"needs_sourcing","complete":False,"output":str(output),"failures":sourcing_report["failures"]})
        if review_cut:
            print("REVIEW_CUT "+str(final)+"; sourcing still incomplete.",flush=True)
            return final
        raise PipelineError("Draft video saved; insufficient moving footage. See sourcing.json: "+"; ".join(sourcing_report["failures"]))
    save_json(work/"progress.json",{"stage":"complete","complete":True,"output":str(output)})
    return final

def apply_visual_notes(catalogue,notes):
    """Carry observed editing preferences without removing any usable assets."""
    notes=notes if isinstance(notes,list) else []
    by_id={row["asset_id"]:row["observation"][:600] for row in notes if isinstance(row,dict)
        and isinstance(row.get("asset_id"),str) and isinstance(row.get("observation"),str)}
    by_creator={row["creator"].casefold():row["observation"][:600] for row in notes if isinstance(row,dict)
        and isinstance(row.get("creator"),str) and isinstance(row.get("observation"),str)}
    from .frame_review import inherit_family_preferences
    updated={**catalogue,"assets":[{**asset,"editorial_observation":by_id.get(asset["id"]) or
        by_id.get(asset.get("derived_from_video")) or by_creator.get(str(asset.get("creator","")).casefold()) or asset.get("editorial_observation")}
        for asset in catalogue["assets"]]}
    return inherit_family_preferences(updated)


def reusable_catalogue(script,work,retained_episode=False):
    """Keep the exact ordering of verified saved media for a render-only retry."""
    work=Path(work);path=work/"media/media.json";research=work/"media/footage-research.json"
    if not path.exists():return None
    if not retained_episode and (not research.exists() or read_json(research).get("script_fingerprint")!=key(script)):return None
    catalogue=read_json(path);roots=((work/"media").resolve(),(ROOT/"assets").resolve())
    if any(str(scene["scene_id"]) not in catalogue.get("scenes",{}) for scene in script["scenes"]):return None
    try:
        for asset in catalogue["assets"]:
            local=Path(asset["path"]).resolve()
            if not any(local.is_relative_to(root) for root in roots) or not local.is_file():return None
            if hashlib.sha256(local.read_bytes()).hexdigest()!=asset.get("sha256"):return None
    except (OSError,KeyError,TypeError,ValueError):return None
    print("Reusing the exact verified media catalogue for this accepted script.",flush=True)
    return catalogue


def run(request,work,output):
    request=validate_request(request);work=Path(work);output=Path(output)
    os.environ["RETAIN_REVIEWED_MEDIA"]=str(request.get("retain_reviewed_media",False)).lower()
    os.environ["OPEN_FOOTAGE_ALWAYS_RESEARCH"]=str(request.get("broaden_sources",False)).lower()
    work.mkdir(parents=True,exist_ok=True);output.mkdir(parents=True,exist_ok=True)
    os.environ.setdefault("GEMINI_SCHEMA_MODE","prompt")
    os.environ.setdefault("GEMINI_MODEL",os.getenv("GEMINI_WRITER_MODEL","gemini-3.6-flash"))
    os.environ.setdefault("GEMINI_TTS_MODEL","gemini-3.8-flash-tts")
    os.environ.setdefault("GEMINI_PACKAGE_MODEL","gemini-3.5-flash-lite")
    os.environ.setdefault("GEMINI_INPUT_TOKEN_BUDGET","40000")
    os.environ.setdefault("SCRIPT_TARGET_WPM",str(request.get("script_target_wpm") or target_word_rate(request["voice"])))
    draft_args=["--draft",request["editorial_draft"]] if request["editorial_draft"] else []
    accepted=None
    if request.get("reuse_accepted_narration",False):
        from .accepted_episode import load as load_accepted
        script,speech,accepted=load_accepted(request,work)
        print("PICTURE_ONLY_INPUTS "+json.dumps(accepted),flush=True)
    else:
        code=director_script.main(["--stage","plan","--title",request["title"],"--brief",request["brief"],
          "--voice",request["voice"],"--minutes",str(request["minutes"]),"--work",str(work),*draft_args])
        if code:
            if code==75:raise QuotaDeferred("Gemini free quota deferred; resume the saved countries-checkpoint after the quota reset")
            raise PipelineError("Writing or narration failed; see checkpoint failure.json")
        script=read_json(work/"script.json")
    if request["phase"]!="voice":
        media_script={**script,"scenes":script["scenes"][:request.get("preview_scene_count",3)]} if request["phase"]=="preview" and not request.get("preview_full_research",False) else script
        if accepted is None:bootstrap.ensure(script["title"]+" "+script.get("summary",""))
        catalogue=reusable_catalogue(script,work,retained_episode=accepted is not None) if request.get("reuse_catalogue",False) or accepted is not None else None
        if catalogue is None and accepted is not None:
            raise PipelineError("Picture-only editing needs the complete saved catalogue; source discovery was not started")
        if catalogue is None:catalogue=media.build(media_script,work/"media",use_youtube=request["youtube"],youtube_urls=request["youtube_urls"])
        elif request.get("reuse_catalogue",False):
            from .frame_review import restore_latest_preferences
            catalogue,updated=restore_latest_preferences(catalogue,script,work)
            if updated:save_json(work/"media/media.json",catalogue)
        if accepted is not None:
            from .accepted_episode import restore_picture_notes
            catalogue,changed=restore_picture_notes(script,catalogue,work)
            if changed:save_json(work/"media/media.json",catalogue)
        catalogue=apply_visual_notes(catalogue,request.get("visual_notes",[]))
        catalogue["visual_mode"]=request.get("visual_mode","footage_first")
        if request["phase"]=="full" and request["youtube"]:
            feasibility=sourcing.preflight(catalogue,request["minutes"])
            save_json(output/"sourcing-preflight.json",feasibility)
            if not feasibility["possible"] and not request["review_cut"]:
                save_json(output/"delivery.json",{"upload_ready":False,"status":"needs_sourcing","stage":"before_narration"})
                save_json(work/"progress.json",{"complete":False,"stage":"needs_sourcing","output":str(output)})
                raise PipelineError("Not enough inspected footage to satisfy the full edit: "+
                    str(feasibility["available_footage_seconds"])+"s available, at least "+
                    str(feasibility["minimum_required_footage_seconds"])+"s needed. Writing and media are saved; TTS quota was not spent.")
    # Resolve sourcing before spending free TTS quota. The writing pass is cached.
    if accepted is None:
        code=director_script.main(["--stage","all","--title",request["title"],"--brief",request["brief"],
          "--voice",request["voice"],"--minutes",str(request["minutes"]),"--work",str(work),*draft_args])
        if code:
            if code==75:raise QuotaDeferred("Gemini free quota deferred; resume the saved countries-checkpoint after the quota reset")
            raise PipelineError("Narration failed; accepted writing and media remain checkpointed")
        speech=read_json(work/"speech/speech.json")
    if {str(s["scene_id"]) for s in speech["scenes"]}!={str(s["scene_id"]) for s in script["scenes"]}:raise PipelineError("Speech/script scene IDs do not match")
    if any(s.get("verification",{}).get("accepted") is not True for s in speech["scenes"]):raise PipelineError("Unverified narration cannot be exported")
    save_json(output/"narrator-selection.json",{
      "requested":request["voice"],"selected":speech["voice"],
      "provider":speech.get("provider","Gemini"),"models_used":speech.get("models_used",[]),
      "selection":speech.get("selection"),"scope":"Actual complete episode narration; no mid-episode provider substitution"})
    audition=work/"voice-auditions/audition.json"
    if audition.exists() and not speech.get("routing_fingerprint"):
        shutil.copy2(audition,output/"voice-comparison.json")
        for source in (work/"voice-auditions").glob("*.wav"):
            target=output/"voice-samples"/source.name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
    if request["phase"]=="voice":
        from .audio_edit import export_narration
        from .listening import review as listen
        audio,report=export_narration(speech,work/"speech",work/"voice-export",output)
        listen(MediaAPI(work/"gemini"),audio,speech,script,work,output)
        save_json(output/"delivery.json",{"upload_ready":False,"stage":"narration","voice":speech["voice"],
          "duration_seconds":report["encoded_seconds"],"audio_master":audio.name,
          "note":"Narration master for review and reuse; this is not a completed video."})
        save_json(work/"progress.json",{"complete":True,"stage":"narration","output":str(audio)})
        for name in ("script.txt","script.json","narration-metrics.json"):
            shutil.copy2(work/name,output/name)
        print("NARRATION_MASTER "+json.dumps(report),flush=True)
        return audio
    if accepted is not None:
        from .accepted_episode import verify as verify_accepted
        save_json(output/"accepted-inputs.json",verify_accepted(request,work,accepted))
    if request["phase"]=="preview":
        selected={s["scene_id"] for s in script["scenes"][:request.get("preview_scene_count",3)]}
        script={**script,"scenes":[s for s in script["scenes"] if s["scene_id"] in selected]}
        speech={**speech,"scenes":[s for s in speech["scenes"] if s["scene_id"] in selected]}
    if request.get("refine_saved_preview",False):
        base=work.parent/"preview-baseline"
        audit=base/"accepted-inputs.json"
        movie=base/"review.mp4" if (base/"review.mp4").exists() else base/"final.mp4"
        if (accepted is None or request["phase"]!="preview" or not audit.exists()
            or read_json(audit).get("script_fingerprint")!=accepted["script_fingerprint"] or not movie.exists()):
            raise PipelineError("Targeted refinement requires the saved preview of this accepted narration")
        prior=read_json(base/"timeline.json")
        if {str(row["scene_id"]) for row in prior}!={str(s["scene_id"]) for s in script["scenes"]}:
            raise PipelineError("The saved preview covers different scenes")
        technical=base/"quality.json"
        if (not technical.exists() or not read_json(technical).get("passed")
            or abs(duration(movie)-sum(row["duration"] for row in speech["scenes"]))>.06):
            raise PipelineError("The saved preview does not have matching verified media timing")
        shutil.copytree(base,output,dirs_exist_ok=True)
        save_json(output/"accepted-inputs.json",verify_accepted(request,work,accepted))
        return output/movie.name
    result=render(script,speech,catalogue,work,output,"cinematic" if request["phase"]=="full" else "preview",
      api=MediaAPI(work/"gemini"),request=request)
    if accepted is not None:
        save_json(output/"accepted-inputs.json",verify_accepted(request,work,accepted))
    return result

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request",type=Path)
    parser.add_argument("--title",default="The Entire History of Ethiopia")
    parser.add_argument("--brief",default=DEFAULT_BRIEF)
    parser.add_argument("--voice",type=canonical_voice,choices=list(ALL_VOICES),default="auto")
    parser.add_argument("--minutes",type=float,default=8.75)
    parser.add_argument("--work",type=Path,default=ROOT/"work/countries")
    parser.add_argument("--output",type=Path,default=ROOT/"output/countries")
    parser.add_argument("--no-youtube",action="store_true")
    parser.add_argument("--preview",action="store_true")
    args=parser.parse_args(argv)
    request=read_json(args.request) if args.request else {"title":args.title,"brief":args.brief,"voice":args.voice,"minutes":args.minutes,
      "youtube":not args.no_youtube,"phase":"preview" if args.preview else "full"}
    try:
        result=run(request,args.work,args.output)
        print("COUNTRIES_VIDEO "+str(result),flush=True);return 0
    except (PipelineError,ValueError,KeyError,OSError) as exc:
        save_json(args.output/"failure.json",{"error":str(exc),"upload_ready":False})
        print("Production stopped: "+str(exc),flush=True)
        return 75 if isinstance(exc,QuotaDeferred) else 1

if __name__=="__main__":raise SystemExit(main())
