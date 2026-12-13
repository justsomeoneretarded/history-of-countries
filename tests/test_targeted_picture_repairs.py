"""A finished-picture repair must preserve good cuts and accepted timing."""
import copy,hashlib
import pytest
from history_of_countries import targeted_pictures as repair,runner
from history_of_countries.core import key,save_json,read_json,ffmpeg

def inputs():
    script={"title":"A factory","scenes":[{"scene_id":1,"chapter":"Roots","date_label":"1900",
        "narration":"The founder and workers built a factory."}]}
    assets=[{"id":"good","medium":"video","subject":"Factory workers","duration_seconds":20},
        {"id":"bad","medium":"video","subject":"Decorative animated factory","duration_seconds":10,
            "finished_frame_review":{"roles":["graphic"]}},
        {"id":"photo","medium":"photo","subject":"The factory founder"}]
    timeline=[{"asset_id":"good","scene_id":1,"global_start":0.,"global_end":4.4,"frames":132,"source_start":0.},
        {"asset_id":"bad","scene_id":1,"global_start":4.4,"global_end":8.8,"frames":132,"source_start":0.}]
    report={"notes":[{"shot_id":"Q002","asset_id":"bad","role":"graphic",
        "visible_subject":"An animated factory","issue":"A rendered illustration."}]}
    return script,{"assets":assets,"scenes":{"1":["good","bad","photo"]}},timeline,report

def test_targeted_edit_changes_only_the_flagged_shot_and_uses_new_source_frames(tmp_path):
    script,catalogue,timeline,report=inputs();original=copy.deepcopy(timeline)
    class API:
        last_model="test-model"
        def text(self,instruction,payload,schema,**kwargs):
            assert len(payload["shots"])==1 and payload["shots"][0]["shot_id"]=="Q002"
            aid=next(asset["id"] for asset in payload["media"] if asset["subject"]=="Factory workers")
            return {"replacements":[{"shot_id":"Q002","asset_id":aid,"reason":"Real factory workers."}]}
    revised,details=repair.revise(API(),script,catalogue,timeline,report,tmp_path)
    assert timeline==original and revised[0]==timeline[0]
    assert revised[1]["asset_id"]=="good" and revised[1]["source_start"]==pytest.approx(4.4)
    assert all(revised[1][k]==timeline[1][k] for k in ("frames","global_start","global_end","scene_id"))
    assert details["unflagged_shots_preserved"] and details["timing_preserved"] and len(catalogue["assets"])==3

def test_invalid_provider_ids_use_existing_local_alternatives_without_changing_good_cuts(tmp_path):
    script,catalogue,timeline,report=inputs()
    class API:
        def text(self,*args,**kwargs):
            return {"replacements":[{"shot_id":"Q002","asset_id":"not-in-this-library","reason":"An invented source"}]}
    revised,details=repair.revise(API(),script,catalogue,timeline,report,tmp_path)
    assert revised[0]==timeline[0] and revised[1]["asset_id"] in {"good","photo"}
    assert details["source_eligibility_unchanged"] and details["model_choices"]==0

def test_source_windows_reserve_the_ending_hold_without_reusing_encoded_frames():
    asset={"id":"video","duration_seconds":10}
    timeline=[{"asset_id":"video","source_start":0,"frames":168,"outro_hold_seconds":1.2}]
    assert repair.free_start(asset,timeline,132)==pytest.approx(4.4)
    assert repair.free_start(asset,timeline,200) is None

def test_absent_old_cut_references_do_not_trigger_a_new_source_choice(tmp_path):
    script,catalogue,timeline,report=inputs()
    report["notes"][0]["issue"]="A duplicate of Q999."
    class API:
        def text(self,*args,**kwargs):raise AssertionError("No valid current-cut note needs a model call")
    revised,details=repair.revise(API(),script,catalogue,timeline,report,tmp_path)
    assert revised==timeline and details["changes"]==[]

def test_saved_preview_runner_copies_the_verified_cut_without_replanning_or_narrating(tmp_path,monkeypatch):
    work=tmp_path/"countries";output=tmp_path/"output";baseline=tmp_path/"preview-baseline"
    request={"title":"A factory","brief":"The founder builds a factory.","minutes":1,"voice":"Orus","phase":"preview",
        "preview_scene_count":1,"youtube":True,"reuse_accepted_narration":True,"reuse_catalogue":True,"refine_saved_preview":True}
    script={"title":request["title"],"scenes":[{"scene_id":1,"chapter":"Hook","date_label":"1900",
        "narration":"The founder builds a factory."}]}
    audio=work/"speech/one.wav";audio.parent.mkdir(parents=True);audio.write_bytes(b"accepted speech")
    photo=work/"media/one.jpg";photo.parent.mkdir();photo.write_bytes(b"saved photo")
    speech={"voice":"Orus","provider":"Gemini","models_used":["saved-model"],"scenes":[{"scene_id":1,"audio":"one.wav",
        "duration":4.4,"verification":{"accepted":True},"words":[{"word":word,"start":i*.7,"end":i*.7+.5}
        for i,word in enumerate(script["scenes"][0]["narration"].split())]}]}
    catalogue={"assets":[{"id":"photo","medium":"photo","path":str(photo),
        "sha256":hashlib.sha256(photo.read_bytes()).hexdigest()}],"scenes":{"1":["photo"]}}
    for name,value in (("request.json",request),("script.json",script),("speech/speech.json",speech),("media/media.json",catalogue)):
        save_json(work/name,value)
    save_json(baseline/"accepted-inputs.json",{"script_fingerprint":key(script)})
    save_json(baseline/"timeline.json",[{"asset_id":"photo","scene_id":1}])
    save_json(baseline/"quality.json",{"passed":True})
    ffmpeg("-f","lavfi","-i","color=c=blue:s=160x90:r=30","-f","lavfi","-i","sine=frequency=440:sample_rate=48000",
        "-t","4.4","-c:v","libx264","-preset","ultrafast","-c:a","aac",baseline/"review.mp4")
    def forbidden(*args,**kwargs):raise AssertionError("No writing, TTS, sourcing or fresh render")
    monkeypatch.setattr(runner.director_script,"main",forbidden)
    monkeypatch.setattr(runner.media,"build",forbidden)
    monkeypatch.setattr(runner.bootstrap,"ensure",forbidden)
    monkeypatch.setattr(runner,"render",forbidden)
    result=runner.run(request,work,output)
    assert result.read_bytes()==(baseline/"review.mp4").read_bytes()
    assert read_json(output/"accepted-inputs.json")["narration_files_unchanged"]

def test_encoded_audio_hash_survives_picture_only_remux(tmp_path):
    source=tmp_path/"before.mp4";silent=tmp_path/"picture.mp4";after=tmp_path/"after.mp4"
    ffmpeg("-f","lavfi","-i","color=c=blue:s=160x90:r=30","-f","lavfi","-i","sine=frequency=440:sample_rate=48000",
        "-t","2","-c:v","libx264","-preset","ultrafast","-c:a","aac",source)
    ffmpeg("-f","lavfi","-i","color=c=red:s=160x90:r=30","-t","2","-an","-c:v","libx264","-preset","ultrafast",silent)
    ffmpeg("-i",silent,"-i",source,"-map","0:v:0","-map","1:a:0","-t","2","-c","copy","-movflags","+faststart",after)
    assert runner.audio_packet_hash(source)==runner.audio_packet_hash(after)
