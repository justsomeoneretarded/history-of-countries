"""Explicit director corrections preserve the clock and finite source footage."""
from history_of_countries.runner import apply_director_replacements

def test_director_corrections_keep_all_frames_and_do_not_loop_a_short_clip():
    scenes=[{"scene_id":i,"chapter":"Roots","date_label":"1896","narration":"The army advances."} for i in range(1,4)]
    speech={"scenes":[{"scene_id":i,"duration":6,"words":[]} for i in range(1,4)]}
    catalog={"assets":[{"id":"bad","medium":"photo"},{"id":"good","medium":"video","duration_seconds":10},
        {"id":"good-still","medium":"photo","derived_from_video":"good"}],
        "scenes":{str(i):["bad","good-still"] for i in range(1,4)}}
    board={"mode":"Gemini_spoken_cue_media_order","model_error":None,
        "scenes":[{"scene_id":str(i),"asset_ids":["bad"]} for i in range(1,4)]}
    shots,revised=apply_director_replacements({"scenes":scenes},speech,catalog,board,{"bad":"good"})
    assert sum(row["frames"] for row in shots)==18*30
    assert all(row["asset_id"] in {"good","good-still"} for row in shots)
    footage=[row for row in shots if row["asset_id"]=="good"]
    assert sum(row["frames"] for row in footage)<=10*30
    assert all(row["source_start"]+row["frames"]/30<=10.001 for row in footage)
    assert len(revised["director_replacements"])==3
    assert board["scenes"][0]["asset_ids"]==["bad"]
    assert catalog["scenes"]["1"]==["bad","good-still"]

def test_director_intent_survives_a_checkpoint_without_applying_to_a_new_story(tmp_path,monkeypatch):
    from history_of_countries.runner import director_intent
    from history_of_countries.core import save_json
    from scripts import request
    monkeypatch.chdir(tmp_path);monkeypatch.setenv("RESUME_ARTIFACT","countries-checkpoint")
    script={"title":"Any subject","scenes":[{"scene_id":1,"narration":"The army advances."}]}
    catalog={"assets":[{"id":"bad"},{"id":"good"}]}
    work=tmp_path/"work/countries";work.mkdir(parents=True)
    assert director_intent({"shot_replacements":{"bad":"good"}},work,script,catalog)=={"bad":"good"}
    source=tmp_path/"work/restore";source.mkdir()
    import shutil
    shutil.copy2(work/"director-corrections.json",source/"director-corrections.json")
    (work/"director-corrections.json").unlink()
    save_json("work/input.json",{"title":"Any subject"})
    request.restore()
    assert director_intent({},work,script,catalog)=={"bad":"good"}
    assert director_intent({},work,{"title":"A different story"},catalog)=={}
    assert director_intent({},work,script,{"assets":[{"id":"bad"}]})=={}
    assert director_intent({"shot_replacements":{}},work,script,catalog)=={}

def test_reviewed_same_story_cut_is_reused_for_a_targeted_correction(tmp_path,monkeypatch):
    from history_of_countries.runner import picture_plan
    from history_of_countries.core import key,save_json
    from history_of_countries import planning
    script={"title":"Any campaign","scenes":[{"scene_id":1,"chapter":"Roots","date_label":"1896","narration":"The army advances."}]}
    speech={"scenes":[{"scene_id":1,"duration":6,"words":[]}]}
    catalog={"assets":[{"id":"photo","medium":"photo"}],"scenes":{"1":["photo"]}}
    save_json(tmp_path/"storyboard.json",{"script_fingerprint":key(script),
        "mode":"Gemini_spoken_cue_media_order","model_error":None,
        "scenes":[{"scene_id":"1","asset_ids":["photo"]}]})
    calls=[]
    def fresh(*args,**kwargs):calls.append(True);return [],{"mode":"fresh"}
    monkeypatch.setattr(planning,"make",fresh)
    shots,board=picture_plan(None,script,speech,catalog,tmp_path,{"shot_replacements":{"photo":"photo"}},"cinematic")
    assert shots and not calls
    changed={**script,"title":"Another story"}
    picture_plan(None,changed,speech,catalog,tmp_path,{"shot_replacements":{"photo":"photo"}},"cinematic")
    assert calls==[True]
