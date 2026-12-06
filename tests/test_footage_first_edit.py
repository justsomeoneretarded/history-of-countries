"""Prefer available moving excerpts without looping them or enforcing a quota."""
from history_of_countries import planning
from history_of_countries.footage_policy import ranked_clips

def scene():
    return {"scene_id":1,"chapter":"Hook","date_label":"1896","narration":"The army advances into a dangerous campaign."}

def pool(seconds=8):
    return {"assets":[{"id":"portrait","subject":"The commander","medium":"photo"},
        {"id":"event","subject":"The army advances","medium":"video","duration_seconds":seconds,
         "inspection":{"relation":"exact_event"}},
        {"id":"context","subject":"Related troops marching","medium":"video","duration_seconds":seconds,
         "inspection":{"relation":"related_context"}},
        {"id":"card","subject":"Intertitle text about the campaign","medium":"video","duration_seconds":30}],
        "scenes":{"1":["portrait","event","context","card"]}}

def test_footage_first_keeps_an_image_anchor_then_uses_ranked_available_excerpts():
    media=pool();script={"scenes":[scene()]};speech={"scenes":[{"scene_id":1,"duration":18}]}
    rows=planning.shots(script,speech,media,{"1":["portrait"]*4},prefer_planned=True,motion_first=True)
    assert sum(row["frames"] for row in rows)==540
    assert rows[0]["asset_id"]=="portrait" and rows[1]["asset_id"]=="event"
    assert sum(row["frames"] for row in rows if row["asset_id"]=="portrait")==132
    assert "context" in {row["asset_id"] for row in rows} and "card" not in {row["asset_id"] for row in rows}
    for row in rows:
        if row["asset_id"] in {"event","context"}:
            assert row["source_start"]+row["frames"]/30<=8.001
    assert len(media["assets"])==4

def test_exhausted_camera_footage_falls_back_to_images_without_forcing_title_cards():
    media=pool(3);media["assets"]=[asset for asset in media["assets"] if asset["id"]!="context"]
    media["scenes"]["1"].remove("context")
    rows=planning.shots({"scenes":[scene()]},{"scenes":[{"scene_id":1,"duration":12}]},media,
        {"1":["portrait"]*3},prefer_planned=True,motion_first=True)
    assert sum(row["frames"] for row in rows)==360
    assert sum(row["frames"] for row in rows if row["asset_id"]=="event")==90
    assert "card" not in {row["asset_id"] for row in rows}

def test_planned_visual_mode_can_preserve_an_all_image_plan(tmp_path):
    media={**pool(),"visual_mode":"planned"}
    class API:
        def text(self,instruction,payload,schema,**kwargs):
            return {"scenes":[{"scene_id":"1","asset_ids":["A1"]*len(payload["scenes"][0]["shot_cues"])}]}
    rows,board=planning.make(API(),{"title":"A campaign","scenes":[scene()]},
        {"scenes":[{"scene_id":1,"duration":18}]},media,tmp_path)
    assert {row["asset_id"] for row in rows}=={"portrait"}
    assert board["visual_mode"]=="planned"

def test_broad_army_footage_beats_country_scenery_without_an_exact_year_match():
    passage={**scene(),"_topic_title":"Belgium"}
    scenery={"id":"scenic","medium":"video","subject":"Belgium aerial mountain landscape"}
    army={"id":"army","medium":"video","subject":"Troops advancing on horseback in another decade"}
    assert [asset["id"] for asset in ranked_clips([scenery,army],passage)]==["army","scenic"]

def test_normal_gemini_edit_uses_available_broad_footage_despite_an_all_still_model_order(tmp_path):
    class API:
        calls=0
        def text(self,instruction,payload,schema,**kwargs):
            self.calls+=1
            return {"scenes":[{"scene_id":"1","asset_ids":["A1"]*len(payload["scenes"][0]["shot_cues"])}]}
    api=API();media=pool();script={"title":"A campaign","scenes":[scene()]}
    speech={"scenes":[{"scene_id":1,"duration":18}]}
    rows,board=planning.make(api,script,speech,media,tmp_path)
    assert rows[0]["asset_id"]=="portrait"
    assert sum(row["frames"] for row in rows if row["asset_id"] in {"event","context"})>=400
    assert "card" not in {row["asset_id"] for row in rows}
    assert sum(row["frames"] for row in rows)==540
    assert planning.make(api,script,speech,media,tmp_path)[0]==rows and api.calls==1
