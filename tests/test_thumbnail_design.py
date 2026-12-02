"""Actual thumbnail-picture input, selection and free-tier cache reuse."""
import json
from PIL import Image
from history_of_countries.packaging import package
from history_of_countries.thumbnail_design import choose
from history_of_countries.runner import apply_visual_notes

def fixtures(tmp_path):
    rows=[]
    for ident,color,subject in (("terrain","red","A topic terrain map"),("person","blue","A clean subject portrait")):
        path=tmp_path/(ident+".jpg");Image.new("RGB",(400,700),color).save(path)
        rows.append({"id":ident,"subject":subject,"medium":"photo","path":str(path),
            "license":"Not screened","source_url":"https://example.test/"+ident})
    script={"title":"A historical subject","summary":"Choices and consequences.",
        "scenes":[{"scene_id":1,"chapter":"Hook","date_label":"1896","narration":"A commander makes a costly choice."}]}
    return rows,script

class Designer:
    calls=0
    def text(self,*args,**kwargs):
        return {"title":"A historical subject","description":"Choices and consequences.",
            "thumbnail_subject":"TERRAIN","thumbnail_hook":"THE COSTLY CHOICE"}
    def request(self,model,endpoint,body,kind):
        self.calls+=1
        pictures=[part for part in body["contents"][0]["parts"] if part.get("inlineData",{}).get("mimeType")=="image/jpeg"]
        assert len(pictures)==2
        return {"candidates":[{"content":{"parts":[{"text":json.dumps({
            "asset_id":"person","thumbnail_subject":"THE COMMANDER","thumbnail_hook":"ONE COSTLY CHOICE",
            "crop_box":[0,0,1,1],"reason":"The actual picture supplies a clear focal subject."})}]}}]}

def test_actual_picture_design_controls_thumbnail_and_reuses_its_choice_after_label_changes(tmp_path):
    rows,script=fixtures(tmp_path);api=Designer()
    output=tmp_path/"output";output.mkdir();work=tmp_path/"work";work.mkdir()
    for repeat in range(2):
        package(api,script,{"scenes":[{"duration":10}]},{"assets":[rows[0]]},output,work,
            thumbnail_pool={"assets":rows},thumbnail_copy={"thumbnail_subject":"THE EVENT","thumbnail_hook":"THE INVADER'S MISTAKE"})
    assert api.calls==1
    saved=json.loads((work/"directed-packaging.json").read_text())
    assert saved["thumbnail_hook"]=="THE INVADER'S MISTAKE"
    plan=json.loads((output/"thumbnail-plan.json").read_text())
    assert plan["asset_id"]=="person" and plan["mode"]=="Gemini_actual_candidate_images"
    with Image.open(output/"thumbnail.jpg") as picture:
        red,green,blue=picture.convert("RGB").getpixel((1100,80))
        assert blue>red+100 and blue>green+100

def test_unavailable_model_picture_cannot_become_a_file_path_or_stop_packaging(tmp_path):
    rows,script=fixtures(tmp_path)
    class Unavailable(Designer):
        def request(self,*args,**kwargs):
            return {"candidates":[{"content":{"parts":[{"text":json.dumps({"asset_id":"../../unavailable"})}]}}]}
    plan=choose(Unavailable(),rows,script,{"title":script["title"]},tmp_path)
    assert plan["asset_id"]=="terrain" and plan["mode"]=="ranked_topic_fallback"
    assert not (tmp_path/"thumbnail-choice.json").exists()

def test_directorial_picture_notes_preserve_all_media_and_follow_derived_frames():
    source={"id":"source","medium":"video"}
    frame={"id":"frame","medium":"photo","derived_from_video":"source"}
    other={"id":"other","medium":"photo"}
    catalogue={"assets":[source,frame,other],"scenes":{"1":["source","frame","other"]}}
    result=apply_visual_notes(catalogue,[{"asset_id":"source","observation":"The draft shows dominant source text."}])
    assert [asset["id"] for asset in result["assets"]]==["source","frame","other"]
    assert result["assets"][0]["editorial_observation"]==result["assets"][1]["editorial_observation"]
    assert result["scenes"]==catalogue["scenes"] and "editorial_observation" not in source
