"""Inspect local style ranking on an existing finished film; never render it."""
import base64,json,math
from pathlib import Path
from PIL import Image,ImageDraw
from history_of_countries.core import ffmpeg,read_json,save_json
from history_of_countries import local_style

def main():
    source=Path("input/video");work=Path("work/style-review");out=Path("output/style-review")
    work.mkdir(parents=True,exist_ok=True);out.mkdir(parents=True,exist_ok=True)
    timeline=read_json(source/"timeline.json");media=read_json(source/"media-credits.json")
    records={a["id"]:a for a in media["assets"]};samples=[]
    for index,row in enumerate(timeline):
        ident="Q"+str(index+1).zfill(3);at=(row["global_start"]+row["global_end"])/2
        ffmpeg("-ss",str(at),"-i",source/"final.mp4","-frames:v","1",
            "-vf","scale=480:270:force_original_aspect_ratio=decrease",work/(ident+".jpg"),timeout=45)
        asset=records[row["asset_id"]]
        samples.append({"shot_id":ident,"asset_id":row["asset_id"],"scene_id":str(row["scene_id"]),
            "seconds":at,"medium":asset.get("medium"),"description":asset.get("subject","")})
    result=local_style.review(samples,work);save_json(out/"style-review.json",result)
    print("LOCAL_STYLE_SUMMARY "+json.dumps({k:v for k,v in result.items() if k not in {"scores","notes"}}),flush=True)
    for note in result.get("notes",[]):print("LOCAL_STYLE_NOTE "+json.dumps(note),flush=True)
    selected=result.get("notes",[])[:20]
    if selected:
        sheet=Image.new("RGB",(1280,204*math.ceil(len(selected)/4)),(12,18,24))
        draw=ImageDraw.Draw(sheet)
        for index,note in enumerate(selected):
            with Image.open(work/(note["shot_id"]+".jpg")) as frame:
                frame=frame.convert("RGB");frame.thumbnail((320,180))
                x=index%4*320;y=index//4*204;sheet.paste(frame,(x+(320-frame.width)//2,y))
                draw.text((x+5,y+183),note["shot_id"]+" | "+str(note["relative_style_score"]),fill="white")
        path=out/"style-notes.jpg";sheet.save(path,quality=86)
        encoded=base64.b64encode(path.read_bytes()).decode()
        for index in range(0,len(encoded),8000):print("LOCAL_STYLE_SHEET_CHUNK "+encoded[index:index+8000],flush=True)

if __name__=="__main__":main()
