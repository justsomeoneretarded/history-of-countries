"""Retain valid model work when a later planning response fails."""
import hashlib,json
import requests
from history_of_countries.core import PipelineError,save_json,key
from history_of_countries.media_api import MediaAPI
from history_of_countries import planning
from history_of_countries.runner import reusable_catalogue

class Session:
    def __init__(self):self.bodies=[]
    def post(self,*args,**kwargs):
        self.bodies.append(kwargs["json"])
        value={"type":"object","properties":{"scenes":{"type":"array"}}} if len(self.bodies)==1 else {"scenes":[{"scene_id":"1","asset_ids":["A1"]}]}
        response=requests.Response();response.status_code=200
        response._content=json.dumps({"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":json.dumps(value)}]}}]}).encode()
        return response

def test_schema_echo_retries_native_once_and_reuses_the_successful_response(tmp_path,monkeypatch):
    monkeypatch.setenv("GEMINI_SCHEMA_MODE","prompt")
    monkeypatch.setenv("GEMINI_MEDIA_LEDGER",str(tmp_path/"usage.json"))
    now=[1000.]
    def sleep(seconds):now[0]+=seconds
    session=Session();api=MediaAPI(tmp_path/"api",session=session,clock=lambda:now[0],sleeper=sleep)
    shape={"type":"object","required":["scenes"],"properties":{"scenes":{"type":"array","items":{"type":"object"}}}}
    first=api.text("Choose pictures.",{"passage":"The army advances."},shape,model="gemini-3.5-flash-lite")
    assert first["scenes"][0]["asset_ids"]==["A1"] and len(session.bodies)==2
    assert "responseJsonSchema" not in session.bodies[0]["generationConfig"]
    assert "responseJsonSchema" in session.bodies[1]["generationConfig"]
    assert api.text("Choose pictures.",{"passage":"The army advances."},shape,model="gemini-3.5-flash-lite")==first
    assert len(session.bodies)==2

def inputs():
    script={"title":"The campaign","scenes":[{"scene_id":i,"chapter":"Roots","date_label":"1896",
        "narration":"The army advances."} for i in range(1,9)]}
    speech={"scenes":[{"scene_id":i,"duration":4.4} for i in range(1,9)]}
    media={"assets":[{"id":"photo","medium":"photo","subject":"Commander portrait"},
        {"id":"army","medium":"video","subject":"Army advances","duration_seconds":60}],
        "scenes":{str(i):["photo","army"] for i in range(1,9)}}
    return script,speech,media

def test_later_failure_keeps_completed_gemini_passages_and_resumes_only_the_missing_batch(tmp_path):
    script,speech,media=inputs()
    class Interrupted:
        calls=0
        def text(self,instruction,payload,schema,**kwargs):
            self.calls+=1
            if self.calls==2:raise PipelineError("Temporary provider failure")
            aid=next(asset["id"] for asset in payload["media"] if asset["medium"]=="photo")
            return {"scenes":[{"scene_id":row["scene_id"],"asset_ids":[aid]*len(row["shot_cues"])} for row in payload["scenes"]]}
    api=Interrupted();rows,board=planning.make(api,script,speech,media,tmp_path)
    assert api.calls==2 and board["mode"]=="Gemini_spoken_cue_media_order_partial"
    assert all(row["asset_id"]=="photo" for row in rows if int(row["scene_id"])<=4)
    assert board["model_error"]=="Temporary provider failure"
    class Recovered:
        calls=0
        def text(self,instruction,payload,schema,**kwargs):
            self.calls+=1
            assert all(int(row["scene_id"])>4 for row in payload["scenes"])
            aid=next(asset["id"] for asset in payload["media"] if asset["medium"]=="video")
            return {"scenes":[{"scene_id":row["scene_id"],"asset_ids":[aid]*len(row["shot_cues"])} for row in payload["scenes"]]}
    recovered=Recovered();rows,board=planning.make(recovered,script,speech,media,tmp_path)
    assert recovered.calls==1 and board["model_error"] is None
    assert all(row["asset_id"]=="photo" for row in rows if int(row["scene_id"])<=4)
    assert all(row["asset_id"]=="army" for row in rows if int(row["scene_id"])>4)

def test_render_only_catalogue_reuse_preserves_order_and_requires_the_same_script_and_bytes(tmp_path):
    script={"title":"Campaign","scenes":[{"scene_id":1,"narration":"The army advances."}]}
    directory=tmp_path/"media";directory.mkdir()
    assets=[]
    for aid in ("z-last","a-first"):
        path=directory/(aid+".jpg");path.write_bytes(aid.encode())
        assets.append({"id":aid,"path":str(path),"sha256":hashlib.sha256(path.read_bytes()).hexdigest()})
    catalogue={"assets":assets,"scenes":{"1":["z-last","a-first"]}}
    save_json(directory/"media.json",catalogue)
    save_json(directory/"footage-research.json",{"script_fingerprint":key(script)})
    assert reusable_catalogue(script,tmp_path)==catalogue
    assert reusable_catalogue({**script,"title":"Different"},tmp_path) is None
    (directory/"z-last.jpg").write_bytes(b"changed")
    assert reusable_catalogue(script,tmp_path) is None
