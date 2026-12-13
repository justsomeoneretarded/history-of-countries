"""Keep actual visible subjects and planned camera continuity ahead of tags."""
import pytest
from history_of_countries import planning
from history_of_countries.footage_policy import preferred_motion

def scene(i=1):
    return {"scene_id":i,"chapter":"Roots","date_label":"1900","narration":"The founder builds a factory."}

def test_query_tags_cannot_outvote_the_described_visible_subject():
    script={"title":"A founder","scenes":[scene()]};speech={"scenes":[{"scene_id":1,"duration":4.4}]}
    media={"assets":[{"id":"wrong","medium":"photo","subject":"An unrelated volcano",
        "tags":["founder","builds","factory","the"]},
        {"id":"right","medium":"photo","subject":"The factory founder"}],"scenes":{"1":["wrong","right"]}}
    assert planning._local_order(script,media,speech)["1"]==["right"]
    assert len(media["assets"])==2

def test_story_first_source_variety_does_not_replace_an_advancing_planned_shot_with_a_shorter_weak_insert():
    assets=[{"id":"planned","medium":"video","subject":"Workers at a factory gate","duration_seconds":10,
        "inspection":{"relation":"related_context"}},
        {"id":"insert","medium":"video","subject":"The founder shakes hands","duration_seconds":1.5,
        "inspection":{"relation":"exact_event"}}]
    media={"assets":assets,"scenes":{"1":["planned","insert"]}}
    rows=planning.shots({"title":"A founder","scenes":[scene()]},
        {"scenes":[{"scene_id":1,"duration":8.8}]},media,{"1":["planned","planned"]},
        prefer_planned=True,motion_first=True,story_first=True)
    assert [row["asset_id"] for row in rows]==["planned","planned"]
    assert rows[1]["source_start"]==pytest.approx(4.4)
    assert sum(row["frames"] for row in rows)==264 and len(media["assets"])==2

def test_short_scene_batches_keep_story_context_and_record_visible_subject_choices(tmp_path):
    script={"title":"A founder","summary":"A worker built a new factory.","scenes":[scene(i) for i in (1,2,3)]}
    speech={"scenes":[{"scene_id":i,"duration":4.4} for i in (1,2,3)]}
    media={"visual_mode":"story_first","assets":[{"id":"people","medium":"video",
        "subject":"The founder and factory workers","duration_seconds":30}],
        "scenes":{str(i):["people"] for i in (1,2,3)}}
    class API:
        calls=0
        last_model="test-provider"
        def text(self,instruction,payload,schema,**kwargs):
            self.calls+=1
            assert payload["story_title"]==script["title"] and payload["story_summary"]==script["summary"]
            assert len(payload["scenes"])==1
            assert "selection_notes" in schema["properties"]["scenes"]["items"]["required"]
            aid=payload["media"][0]["id"];row=payload["scenes"][0]
            return {"scenes":[{"scene_id":row["scene_id"],"asset_ids":[aid],
                "selection_notes":["Workers establish the factory's human activity."]}]}
    api=API();rows,board=planning.make(api,script,speech,media,tmp_path)
    assert api.calls==3 and board["planner_model"]=="test-provider"
    assert set(board["selection_notes"])=={"1","2","3"} and len(rows)==3

@pytest.mark.parametrize("issue,expected",[
    ("This camera setup is repeated from an earlier shot.",True),
    ("This illustrated scene is repeated from an earlier shot.",False)])
def test_old_repeat_only_graphic_labels_do_not_disqualify_actual_camera_footage(issue,expected):
    asset={"id":"recording","medium":"video","subject":"Workers in a factory",
        "finished_frame_review":{"roles":["graphic"],"observations":[issue]}}
    assert preferred_motion(asset) is expected
