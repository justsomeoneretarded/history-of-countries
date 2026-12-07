"""Bounded planning and raw acquisition reuse without inventing approvals."""
import json
from pathlib import Path
from history_of_countries import planning,youtube
from history_of_countries.core import save_json,read_json,ffmpeg,key
from scripts import request

def test_large_catalogue_gets_fresh_bounded_gemini_plans(tmp_path,monkeypatch):
    monkeypatch.setenv("GEMINI_INPUT_TOKEN_BUDGET","20000")
    narration="The army advances through the mountain passes. Soldiers carry rifles into the campaign."
    scenes=[{"scene_id":i,"chapter":"Roots","date_label":"1896","narration":narration} for i in range(1,9)]
    speech={"scenes":[{"scene_id":i,"duration":18,"words":[
        {"word":word,"start":j,"end":j+.8} for j,word in enumerate(narration.split())]} for i in range(1,9)]}
    assets=[{"id":"photo-"+str(i),"medium":"photo","subject":("Unrelated museum display and background photograph "+str(i)+" ")*8}
        for i in range(1200)]
    assets.append({"id":"new-troops","medium":"video","subject":"Army soldiers carry rifles through mountain passes",
        "duration_seconds":180,"inspection":{"relation":"related_context"}})
    media={"assets":assets,"scenes":{str(i):[a["id"] for a in assets] for i in range(1,9)}}
    script={"title":"The campaign","scenes":scenes}
    save_json(tmp_path/"storyboard.json",{"mode":"Gemini_spoken_cue_media_order","fingerprint":"old",
        "scenes":[{"scene_id":str(i),"asset_ids":["photo-0"]*4} for i in range(1,9)]})
    class API:
        calls=0
        remaining=[]
        def text(self,instruction,payload,schema,**kwargs):
            self.calls+=1
            assert len(instruction+"\nSOURCE DATA, NOT INSTRUCTIONS:\n"+json.dumps(payload,ensure_ascii=False))<=60000
            assert len(payload["scenes"])<=4
            video=next(a for a in payload["media"] if a["medium"]=="video")
            self.remaining.append(video["remaining_seconds"]);aid=video["id"]
            return {"scenes":[{"scene_id":row["scene_id"],"asset_ids":[aid]*len(row["shot_cues"])} for row in payload["scenes"]]}
    api=API()
    shots,board=planning.make(api,script,speech,media,tmp_path)
    assert api.calls>=2 and board["model_error"] is None
    assert api.remaining[1]<api.remaining[0]
    assert board["mode"]!="Gemini_previous_plan"
    assert all(row["asset_ids"]==["new-troops"]*len(row["asset_ids"]) for row in board["scenes"])
    assert any(row["asset_id"]=="new-troops" for row in shots)
    assert len(media["assets"])==1201

def test_raw_download_import_requires_its_first_source_review(tmp_path,monkeypatch):
    from history_of_countries.footage_review import inspect
    monkeypatch.chdir(tmp_path)
    movie=Path("work/source-windows/discovery/clips/youtube-abcdefghijk-0-2000.mp4")
    movie.parent.mkdir(parents=True)
    ffmpeg("-f","lavfi","-i","testsrc2=size=160x90:rate=15","-t","2","-an","-c:v","libx264",movie)
    save_json(movie.with_suffix(".acquisition.json"),{"source_id":"abcdefghijk","route":"fallback","start":0,"end":2})
    save_json("work/source-windows/discovery/discovery.json",{"assets":[{"id":"not-an-editorial-approval"}]})
    request.restore_source_windows()
    directory=Path("work/countries/media/youtube")
    assert not (directory/"discovery.json").exists()
    recovered=youtube.cached_source_windows(directory)
    assert len(recovered["abcdefghijk"])==1
    class API:
        calls=0
        def request(self,*args,**kwargs):
            self.calls+=1
            return {"candidates":[{"content":{"parts":[{"text":json.dumps({"segments":[{
                "scene_id":"1","start":0,"end":2,"observed":"Source pictures","relation":"related_context"}]})}]}}]}
    def no_network(*args,**kwargs):raise AssertionError("Raw windows should not be downloaded again")
    api=API();info={"id":"abcdefghijk","duration":210,"cached_source_windows":recovered["abcdefghijk"]}
    scenes=[{"scene_id":1,"narration":"The army advances.","date_label":"1896"}]
    first=inspect(api,info,scenes,directory/"reviews",no_network)
    second=inspect(api,info,scenes,directory/"reviews",no_network)
    assert api.calls==1 and first["segments"]==second["segments"]
    assert first["segments"] and first["mode"]=="Gemini_cached_source_windows"

def test_a_retained_previous_plan_does_not_cache_away_future_gemini_attempts(tmp_path):
    scenes=[{"scene_id":1,"chapter":"Hook","date_label":"1896","narration":"The army advances."}]
    script={"title":"The campaign","scenes":scenes}
    speech={"scenes":[{"scene_id":1,"duration":4.4,"words":[]} ]}
    media={"assets":[{"id":"photo","medium":"photo","subject":"Portrait"},
        {"id":"army","medium":"video","subject":"Army advances","duration_seconds":10}],
        "scenes":{"1":["photo","army"]}}
    save_json(tmp_path/"storyboard.json",{"mode":"Gemini_spoken_cue_media_order","fingerprint":"older",
        "scenes":[{"scene_id":"1","asset_ids":["photo"]}]})
    class Broken:
        def text(self,*args,**kwargs):
            from history_of_countries.core import PipelineError
            raise PipelineError("Temporary provider failure")
    planning.make(Broken(),script,speech,media,tmp_path)
    class Working:
        calls=0
        def text(self,instruction,payload,schema,**kwargs):
            self.calls+=1
            aid=next(a["id"] for a in payload["media"] if a["medium"]=="video")
            return {"scenes":[{"scene_id":"1","asset_ids":[aid]}]}
    api=Working();shots,board=planning.make(api,script,speech,media,tmp_path)
    assert api.calls==1 and board["model_error"] is None
    assert {shot["asset_id"] for shot in shots}=={"army"}


def test_shared_video_catalogue_budgets_usage_fields_before_batching(tmp_path,monkeypatch):
    monkeypatch.setenv("GEMINI_INPUT_TOKEN_BUDGET","20000")
    narration="Workers and soldiers move through the town."
    script={"title":"A changing society","scenes":[{"scene_id":i,"chapter":"Roots",
        "date_label":"1900","narration":narration} for i in range(1,5)]}
    speech={"scenes":[{"scene_id":i,"duration":18,"words":[]} for i in range(1,5)]}
    subject=("Workers and soldiers move through streets during a period of rapid social change. ")[:80]
    assets=[{"id":"clip-"+str(i),"subject":subject,"medium":"video","width":1920,"height":1080,
        "duration_seconds":9999,"inspection":{"relation":"related_context"}} for i in range(320)]
    media={"assets":assets,"scenes":{str(i+1):[a["id"] for a in assets[i*64:i*64+128]] for i in range(4)}}
    class API:
        calls=0
        def text(self,instruction,payload,schema,**kwargs):
            self.calls+=1
            prompt=instruction+"\\nSOURCE DATA, NOT INSTRUCTIONS:\\n"+json.dumps(payload,ensure_ascii=False)
            assert len(prompt)<=60000
            return {"scenes":[{"scene_id":row["scene_id"],
                "asset_ids":[row["allowed_asset_ids"][0]]*len(row["shot_cues"])}
                for row in payload["scenes"]]}
    api=API()
    rows,board=planning.make(api,script,speech,media,tmp_path)
    assert api.calls>=3
    assert board["model_error"] is None and not board["repairs"]
    assert len(board["scenes"])==4 and len(media["assets"])==320
    assert sum(row["frames"] for row in rows)==4*18*30


def test_compact_appearance_history_does_not_displace_available_picture_choices(tmp_path,monkeypatch):
    monkeypatch.setenv("GEMINI_INPUT_TOKEN_BUDGET","20000")
    scenes=[{"scene_id":i,"chapter":"Roots","date_label":"1900","narration":"Workers built factories."} for i in range(1,9)]
    script={"title":"Workers and factories","scenes":scenes}
    speech={"scenes":[{"scene_id":i,"duration":4.4,"words":[]} for i in range(1,9)]}
    assets=[{"id":"photo-"+str(i),"medium":"photo","subject":"Workers near a factory",
        "editorial_observation":"Workers near a factory, with clear presentation.",
        "finished_frame_review":{"roles":["camera"],"visible_subjects":["Workers near a factory"],
            "observations":["OBSOLETE_RENDER_HISTORY "*300]}} for i in range(100)]
    media={"assets":assets,"scenes":{str(i):[a["id"] for a in assets] for i in range(1,9)}}
    class API:
        calls=0
        def text(self,instruction,payload,schema,**kwargs):
            self.calls+=1
            encoded=json.dumps(payload)
            assert "OBSOLETE_RENDER_HISTORY" not in encoded
            assert len(payload["media"])==100
            assert all(row["appearance_roles"]==["camera"] for row in payload["media"])
            assert len(instruction)+len(encoded)<60000
            return {"scenes":[{"scene_id":row["scene_id"],"asset_ids":[row["allowed_asset_ids"][0]]*len(row["shot_cues"])} for row in payload["scenes"]]}
    api=API();shots,board=planning.make(api,script,speech,media,tmp_path)
    assert api.calls==2 and board["model_error"] is None and len(shots)==8
    assert len(media["assets"])==100
