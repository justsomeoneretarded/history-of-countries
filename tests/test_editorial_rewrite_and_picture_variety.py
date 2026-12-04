"""Editorial rewrite, retained source observations and film-wide picture variety."""
import hashlib
import pytest
from history_of_countries import editorial_story,footage,planning,sourcing
from history_of_countries.core import PipelineError,key,read_json,save_json
from history_of_countries.runner import validate_request

def test_adwa_draft_uses_the_current_research_ids_and_bounded_tts_chapters():
    evidence={"sources":[{"id":"live-9","title":"Italian colonial empire","url":"https://en.wikipedia.org/wiki/Italian_Empire"},
        {"id":"live-42","title":"Battle of Adwa","url":"https://en.wikipedia.org/wiki/Battle_of_Adwa"}]}
    story=editorial_story.load_draft("adwa-v2","Battle of Adwa",evidence)
    words=sum(len(scene["narration"].split()) for scene in story["scenes"])
    assert 1350<=words<=1490
    assert editorial_story.validate_edit(story,evidence,words)==words
    assert {ident for scene in story["scenes"] for ident in scene["source_ids"]}=={"live-42"}
    text=" ".join(scene["narration"] for scene in story["scenes"])
    assert all(name in text for name in ("Amba Alagi","Mekelle","Taytu","Crispi","Eritrea"))
    assert "ask for peace" in story["scenes"][-1]["narration"]
    with pytest.raises(PipelineError,match="another topic"):
        editorial_story.load_draft("adwa-v2","Bill Ackman",evidence)
    assert editorial_story.load_draft("adwa-v2","Battle of Adwa",evidence)==story

def test_rewriting_keeps_first_source_observations_without_inspecting_excerpts(tmp_path,monkeypatch):
    movie=tmp_path/"youtube"/"accepted.mp4";movie.parent.mkdir()
    movie.write_bytes(b"the already-reviewed original clip")
    asset={"id":"approved","path":str(movie.resolve()),"sha256":hashlib.sha256(movie.read_bytes()).hexdigest(),
        "medium":"video","inspection":{"relation":"related_context","observed":"Mounted troops"}}
    report={"script_fingerprint":"old-script","assets":[asset],
        "inspection_reports":[{"source_id":"original","segments":[{"observed":"Mounted troops"}]}],"scenes":{"1":["approved"]}}
    for relative in ("footage-research.json","youtube/discovery.json"):
        save_json(tmp_path/relative,report)
    script={"title":"Battle of Adwa","scenes":[{"scene_id":7},{"scene_id":8}]}
    def no_inspection(*args,**kwargs):raise AssertionError("A rewrite must reuse the first observation")
    monkeypatch.setattr(footage.MediaAPI,"__init__",no_inspection)
    assert footage.retain_after_edit(script,tmp_path) is None
    monkeypatch.setenv("RETAIN_REVIEWED_MEDIA","true")
    retained=footage.retain_after_edit(script,tmp_path)
    assert retained["script_fingerprint"]==key(script)
    assert retained["source_observation_script_fingerprint"]=="old-script"
    assert retained["assets"]==report["assets"] and retained["inspection_reports"]==report["inspection_reports"]
    assert retained["scenes"]=={"7":["approved"],"8":["approved"]}
    assert read_json(tmp_path/"youtube/discovery.json")["source_observations_retained"] is True
    assert movie.read_bytes()==b"the already-reviewed original clip"
    assert footage.retain_after_edit(script,tmp_path)["source_observation_script_fingerprint"]=="old-script"

def test_rewrite_retention_does_not_adopt_changed_or_external_bytes(tmp_path,monkeypatch):
    monkeypatch.setenv("RETAIN_REVIEWED_MEDIA","true")
    movie=tmp_path/"changed.mp4";movie.write_bytes(b"changed")
    save_json(tmp_path/"footage-research.json",{"script_fingerprint":"old","assets":[
        {"id":"changed","path":str(movie),"sha256":hashlib.sha256(b"original").hexdigest()}]})
    assert footage.retain_after_edit({"scenes":[{"scene_id":1}]},tmp_path) is None
    assert read_json(tmp_path/"footage-research.json")["script_fingerprint"]=="old"

def test_local_picture_variety_continues_across_scene_boundaries():
    script={"title":"Campaign","scenes":[{"scene_id":i,"narration":"The troops advance."} for i in (1,2,3)]}
    speech={"scenes":[{"scene_id":i,"duration":4.4} for i in (1,2,3)]}
    media={"assets":[{"id":aid,"medium":"photo","subject":"Troops advance"} for aid in ("a","b")],
        "scenes":{str(i):["a","b"] for i in (1,2,3)}}
    orders=planning._local_order(script,media,speech)
    assert orders["1"]!=orders["2"]
    media["assets"]=media["assets"][:1];media["scenes"]={str(i):["a"] for i in (1,2,3)}
    assert planning._local_order(script,media,speech)=={str(i):["a"] for i in (1,2,3)}

def test_gemini_picture_ledger_includes_stills_across_batches(tmp_path,monkeypatch):
    monkeypatch.setenv("GEMINI_INPUT_TOKEN_BUDGET","20000")
    script={"title":"Campaign","scenes":[{"scene_id":i,"chapter":"Roots","date_label":"1896",
        "narration":"The troops advance."} for i in range(1,6)]}
    speech={"scenes":[{"scene_id":i,"duration":4.4} for i in range(1,6)]}
    media={"assets":[{"id":"image","medium":"photo","subject":"Troops advancing"}],
        "scenes":{str(i):["image"] for i in range(1,6)},"visual_mode":"planned"}
    class API:
        calls=[]
        def text(self,instruction,payload,schema,**kwargs):
            item=payload["media"][0];self.calls.append((item["used_seconds"],item["previous_uses"],payload["recent_film_asset_ids"]))
            return {"scenes":[{"scene_id":row["scene_id"],"asset_ids":[item["id"]]*len(row["shot_cues"])} for row in payload["scenes"]]}
    api=API();shots,board=planning.make(api,script,speech,media,tmp_path)
    assert len(api.calls)==2 and board["model_error"] is None
    assert api.calls[0]==(0.,0,[])
    assert api.calls[1][0]==pytest.approx(17.6) and api.calls[1][1]==4 and len(api.calls[1][2])==4
    assert {shot["asset_id"] for shot in shots}=={"image"}

def test_sourcing_reports_actual_family_reuse_without_new_editorial_gates():
    catalogue={"assets":[{"id":"clip","subject":"Troops","medium":"video","width":1920,"height":1080},
        {"id":"still","subject":"Troops still","medium":"photo","derived_from_video":"clip","width":1920,"height":1080}]}
    shots=[{"asset_id":"clip","scene_id":1,"global_start":0,"global_end":3},
        {"asset_id":"still","scene_id":2,"global_start":3,"global_end":6}]
    report=sourcing.assess({"scenes":[{"scene_id":1},{"scene_id":2}]},catalogue,shots)
    assert report["passed"] and report["failures"]==[]
    assert report["unique_visual_families"]==1 and report["asset_reuse"][0]["seconds"]==6
    assert report["asset_reuse"][0]["shots"]==2 and report["moving_footage_seconds"]==3

def test_preview_can_research_full_story_before_cutting_its_opening():
    request=validate_request({"title":"Battle of Adwa","brief":"The campaign.","editorial_draft":"adwa-v2",
        "phase":"preview","preview_scene_count":6,"preview_full_research":True,"retain_reviewed_media":True,"broaden_sources":True})
    assert request["preview_scene_count"]==6 and request["preview_full_research"] is True
    for invalid in (0,151,True):
        with pytest.raises(PipelineError,match="Preview scene count"):
            validate_request({**request,"preview_scene_count":invalid})
    with pytest.raises(PipelineError,match="broaden_sources"):
        validate_request({**request,"broaden_sources":"yes"})

def test_editorial_cache_preserves_the_writing_budget_instead_of_measured_length(tmp_path,monkeypatch):
    monkeypatch.setenv("SCRIPT_TARGET_WPM","155")
    evidence={"sources":[{"id":"live","title":"Battle of Adwa","url":"https://en.wikipedia.org/wiki/Battle_of_Adwa"}]}
    class API:
        calls=0
        def text(self,instruction,payload,schema,**kwargs):
            self.calls+=1
            return {"scenes":[{"scene_id":row["scene_id"],"narration":row["narration"]} for row in payload["draft"]["scenes"]]}
    api=API()
    first=editorial_story.write(api,"Battle of Adwa","Concrete choices.",8.75,evidence,tmp_path,"adwa-v2")
    assert first["script_target_words_per_minute"]==155
    assert first["script_target_words_per_minute"]!=first["word_count"]/8.75
    again=editorial_story.write(api,"Battle of Adwa","Concrete choices.",8.75,evidence,tmp_path,"adwa-v2")
    assert first==again and api.calls==1

def test_picture_retention_does_not_reintroduce_old_overlapping_clip_variants(tmp_path,monkeypatch):
    from PIL import Image
    from history_of_countries import media
    monkeypatch.setenv("RETAIN_REVIEWED_MEDIA","true")
    photo=tmp_path/"photo.jpg";Image.new("RGB",(320,180),"blue").save(photo)
    movie=tmp_path/"older-short-window.mp4";movie.write_bytes(b"old accepted shorter window")
    assets=[{"id":"photo","medium":"documentary_photo","subject":"The commander","path":str(photo),
        "sha256":hashlib.sha256(photo.read_bytes()).hexdigest()},
        {"id":"old-clip","medium":"video","path":str(movie),"sha256":hashlib.sha256(movie.read_bytes()).hexdigest()}]
    save_json(tmp_path/"media.json",{"assets":assets,"scenes":{"1":["photo","old-clip"]}})
    monkeypatch.setattr(media,"catalog",lambda *args,**kwargs:{"assets":[],"scenes":{},"provider_status":[]})
    script={"title":"Battle of Adwa","scenes":[{"scene_id":1,"narration":"The commander chooses."}]}
    result=media.build(script,tmp_path,fetch=False)
    assert [asset["id"] for asset in result["assets"]]==["photo"]
    assert result["scenes"]=={"1":["photo"]}
    assert movie.read_bytes()==b"old accepted shorter window"
