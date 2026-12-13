"""Inspectable production evidence without dumping credentials or model internals."""
from pathlib import Path
import base64,io,json
from PIL import Image
work=Path("work/countries");output=Path("output/countries")
for root,names in ((work,["writing-metrics.json","editorial-writing.json","narration-metrics.json","progress.json","failure.json","voice-auditions/audition.json"]),(output,["quality.json","delivery.json","failure.json","media-discovery.json","package-checks.json","framing.json","final-listening.json","sourcing.json","sourcing-preflight.json","narration-quality.json","narration-loudness.json","accepted-inputs.json","preview-comparison.json","preview-picture-review.json","preview-refinement.json","picture-only-audio.json","preview-refinement-deferred.json"])):
    for name in names:
        path=root/name
        if path.exists():
            print("COUNTRIES_REPORT "+json.dumps({"file":str(path),"data":json.loads(path.read_text())},ensure_ascii=False))
path=work/"media/youtube/query-plan.json"
if path.exists():
    value=json.loads(path.read_text())
    print("COUNTRIES_QUERY_PLAN "+json.dumps({k:value.get(k) for k in
        ("query_policy","canonical_subject","topic_aliases","scene_aliases","model_error","model_expanded_scenes","capacity_results","scene_query_counts","queries")},ensure_ascii=False))

path=output/"storyboard.json"
if path.exists():
    data=json.loads(path.read_text())
    print("COUNTRIES_STORYBOARD "+json.dumps({k:data.get(k) for k in ("mode","planner_model","selection_notes","model_error","repairs","scenes")},ensure_ascii=False))
path=work/"media/media.json"
if path.exists():
    data=json.loads(path.read_text())
    print("COUNTRIES_MEDIA "+json.dumps({"assets":[{k:a.get(k) for k in ("id","subject","provider","creator","source_url","original_source_url","medium","duration_seconds","derived_from_video","footage_presentation","editorial_observation")} for a in data["assets"]],
      "coverage":data["scenes"],"provider_status":data.get("provider_status",[])},ensure_ascii=False))
path=output/"timeline.json"
if path.exists():
    data=json.loads(path.read_text())
    print("COUNTRIES_TIMELINE "+json.dumps([{k:row.get(k) for k in
      ("scene_id","asset_id","global_start","global_end","source_start","frames")} for row in data],ensure_ascii=False))

# Inspect actual finished-film frames, without another source-clip inspection.
try:
    movie=output/"final.mp4" if (output/"final.mp4").exists() else output/"review.mp4"
    timeline=output/"timeline.json"
    if movie.exists() and timeline.exists():
        from PIL import ImageDraw
        from history_of_countries.core import ffmpeg,save_json
        from history_of_countries.typography import font
        rows=json.loads(timeline.read_text());samples=[]
        temporary=work/"final-frame-review";temporary.mkdir(parents=True,exist_ok=True)
        for start in range(0,len(rows),24):
            group=rows[start:start+24]
            sheet=Image.new("RGB",(1280,204*((len(group)+3)//4)),(10,16,22));draw=ImageDraw.Draw(sheet)
            for offset,row in enumerate(group):
                at=(row["global_start"]+row["global_end"])/2
                frame=temporary/"frame.jpg"
                ffmpeg("-ss",str(at),"-i",movie,"-frames:v","1","-vf","scale=320:180",frame,timeout=90)
                x,y=offset%4*320,offset//4*204
                with Image.open(frame) as picture:sheet.paste(picture.convert("RGB"),(x,y))
                draw.text((x+5,y+182),f"Shot {start+offset+1}, scene {row['scene_id']}, {at:.1f}s",font=font(13),fill="white")
                samples.append({"shot":start+offset+1,"scene_id":row["scene_id"],"seconds":at,"asset_id":row["asset_id"]})
                frame.unlink(missing_ok=True)
            sheet.save(output/f"shot-contact-sheet-{start//24:02}.jpg",quality=87)
        save_json(output/"shot-review.json",{"scope":"One sample from each actual finished shot; no source-clip approval or script fact review","samples":samples})
except Exception as exc:
    print("SHOT_REVIEW_SKIPPED "+type(exc).__name__)

pictures=[("contact-sheet.jpg","COUNTRIES_IMAGE"),("thumbnail.jpg","COUNTRIES_THUMBNAIL")]
pictures += [(path.name,"COUNTRIES_SHOT_SHEET_"+str(index)) for index,path in enumerate(sorted(output.glob("shot-contact-sheet-*.jpg")))]
for name,tag in pictures:
    path=output/name
    if path.exists():
        with Image.open(path) as im:
            im=im.convert("RGB");im.thumbnail((1600,1800) if tag.startswith("COUNTRIES_SHOT_SHEET") else (1440,1200));buffer=io.BytesIO();im.save(buffer,format="JPEG",quality=78)
        encoded=base64.b64encode(buffer.getvalue()).decode()
        print(tag+"_START")
        for i in range(0,len(encoded),8000):print(tag+"_CHUNK "+encoded[i:i+8000])
        print(tag+"_END")

path=output/"description.txt"
if path.exists():
    print("COUNTRIES_UPLOAD_METADATA "+json.dumps({"title":(output/"title.txt").read_text().strip(),
      "description_characters":len(path.read_text()),"description":path.read_text()},ensure_ascii=False))

path=work/"speech/masters"
if path.exists():
    reports=[json.loads(p.read_text()) for p in sorted(path.glob("*.json"))]
    print("COUNTRIES_VOICE_MASTERS "+json.dumps(reports,ensure_ascii=False))

path=work/"script.json"
if path.exists():
    value=json.loads(path.read_text())
    print("COUNTRIES_NARRATION "+json.dumps({"title":value["title"],
      "scenes":[{k:s.get(k) for k in ("scene_id","chapter","date_label","narration")} for s in value["scenes"]]},ensure_ascii=False))


for metadata in work.glob("media/open-footage/archive/metadata/PreludeToWar.json"):
    value=json.loads(metadata.read_text())
    films=[{k:item.get(k) for k in ("name","size","width","height","length","format")}
      for item in value.get("files",[]) if str(item.get("name","")).lower().endswith((".mp4",".mpeg",".mpg",".webm",".ogv"))]
    print("COUNTRIES_ARCHIVE_FORMATS "+json.dumps({"id":"PreludeToWar","files":films[:15]}))
