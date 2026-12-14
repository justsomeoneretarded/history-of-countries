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

def inspect_explainer_video(ident, root, output):
    """Read the actual completed MP4 and measured soundtrack without another provider call."""
    import base64,io,math
    from PIL import Image,ImageDraw
    from history_of_countries.core import probe,ffmpeg
    video=root/"video"
    subprocess.run(["gh","run","download",ident,"--repo",os.environ["GITHUB_REPOSITORY"],
                    "--name","explainer-video","--dir",str(video)],check=True)
    movie=video/"final.mp4"
    if not movie.is_file():
        raise RuntimeError("This run has not supplied a final MP4")
    output.mkdir(parents=True,exist_ok=True)
    metadata=probe(movie)
    pictures=next(s for s in metadata["streams"] if s["codec_type"]=="video")
    soundtrack=next(s for s in metadata["streams"] if s["codec_type"]=="audio")
    seconds=float(metadata["format"]["duration"])
    # Decode both streams fully; audio measurement is performed on the final AAC track.
    decoded=subprocess.run(["ffmpeg","-hide_banner","-nostdin","-xerror","-i",str(movie),
        "-af","loudnorm=I=-16:TP=-1.5:LRA=9:print_format=json","-f","null","-"],
        capture_output=True,text=True,timeout=600)
    matches=re.findall(r'\{\s*"input_i".*?\}',decoded.stderr,re.S)
    if decoded.returncode or not matches:
        raise RuntimeError("Final MP4 readback failed: "+decoded.stderr[-1800:])
    loudness=json.loads(matches[-1])
    report={"run_id":ident,"full_decode_passed":True,"seconds":seconds,
        "width":pictures["width"],"height":pictures["height"],"fps":pictures["avg_frame_rate"],
        "video_codec":pictures["codec_name"],"pixel_format":pictures["pix_fmt"],
        "audio_codec":soundtrack["codec_name"],"sample_rate":soundtrack["sample_rate"],
        "channels":soundtrack["channels"],"integrated_lufs":float(loudness["input_i"]),
        "true_peak_dbfs":float(loudness["input_tp"]),
        "producer_quality":read_json(video/"quality.json"),
        "source":"Completed encoded MP4, decoded end-to-end; no new narration or generation"}
    thumbnail=Image.open(video/"thumbnail.jpg")
    report["thumbnail"]={"width":thumbnail.width,"height":thumbnail.height,
                         "bytes":(video/"thumbnail.jpg").stat().st_size}
    sheet=Image.new("RGB",(1280,4*205),(253,252,248))
    draw=ImageDraw.Draw(sheet)
    samples=[]
    for index in range(12):
        timestamp=min(seconds-.1,max(.5,(seconds-.5)*index/11))
        frame=output/("frame-"+str(index+1).zfill(2)+".jpg")
        ffmpeg("-ss",str(timestamp),"-i",movie,"-frames:v","1","-vf","scale=640:-2",frame)
        image=Image.open(frame).convert("RGB")
        image.thumbnail((320,180),Image.Resampling.LANCZOS)
        x,y=(index%4)*320,(index//4)*205
        sheet.paste(image,(x,y))
        draw.text((x+8,y+183),f'{timestamp:.1f}s',fill=(28,31,34))
        samples.append({"seconds":timestamp,"file":frame.name})
    sheet=sheet.crop((0,0,1280,3*205))
    sheet.save(output/"finished-film.jpg","JPEG",quality=90)
    report["sampled_frames"]=samples
    save_json(output/"explainer-video-check.json",report)
    print("EXPLAINER_VIDEO_READBACK "+json.dumps(report,ensure_ascii=False),flush=True)
    buffer=io.BytesIO();sheet.save(buffer,"JPEG",quality=85)
    print("EXPLAINER_FINISHED_FRAMES "+json.dumps({
        "mime":"image/jpeg","base64":base64.b64encode(buffer.getvalue()).decode()}),flush=True)
    # The thumbnail is separate from the video's sparse labels.
    buffer=io.BytesIO();thumbnail.convert("RGB").save(buffer,"JPEG",quality=88)
    print("EXPLAINER_FINISHED_THUMBNAIL "+json.dumps({
        "mime":"image/jpeg","base64":base64.b64encode(buffer.getvalue()).decode()}),flush=True)

def inspect_explainer_package(ident, root, output, verification=None):
    """Correct topic packaging while keeping the accepted final MP4 byte-for-byte."""
    import base64,hashlib,io,shutil
    from PIL import Image
    from history_of_countries.doodle_art import thumbnail
    video=root/"video"
    subprocess.run(["gh","run","download",ident,"--repo",os.environ["GITHUB_REPOSITORY"],
                    "--name","explainer-video","--dir",str(video)],check=True)
    movie=video/"final.mp4"
    if not movie.is_file():
        raise RuntimeError("A complete final MP4 is required before packaging")
    before=hashlib.sha256(movie.read_bytes()).hexdigest()
    shutil.copytree(video,output,dirs_exist_ok=True)
    script=read_json(video/"script.json")
    board=read_json(video/"storyboard.json")
    choice=thumbnail(board,script["outline"]["thumbnail_headline"],output/"thumbnail.jpg",script["title"])
    if verification:
        if not re.fullmatch(r"[0-9]+",str(verification)):
            raise ValueError("Numeric verification run required")
        subprocess.run(["gh","run","download",str(verification),"--repo",os.environ["GITHUB_REPOSITORY"],
            "--name","production-inspection","--dir",str(output/"verification")],check=True)
    after=hashlib.sha256((output/"final.mp4").read_bytes()).hexdigest()
    if before!=after:
        raise RuntimeError("Packaging changed the accepted movie")
    report={"run_id":ident,"video_unchanged":True,"video_sha256":after,"thumbnail":choice,
            "verification_run":verification,"new_generation_calls":0,"new_tts_calls":0}
    save_json(output/"packaging.json",report)
    print("EXPLAINER_PACKAGING "+json.dumps(report,ensure_ascii=False),flush=True)
    buffer=io.BytesIO()
    Image.open(output/"thumbnail.jpg").convert("RGB").save(buffer,"JPEG",quality=88)
    print("EXPLAINER_PACKAGE_THUMBNAIL "+json.dumps({
        "mime":"image/jpeg","base64":base64.b64encode(buffer.getvalue()).decode()}),flush=True)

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
    if settings.get("kind")=="explainer_package":
        inspect_explainer_package(ident,root,Path("output/production-inspection"),settings.get("verification_run"))
        return
    if settings.get("kind")=="explainer_video":
        inspect_explainer_video(ident,root,Path("output/production-inspection"))
        return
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
