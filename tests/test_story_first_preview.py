"""Regressions from comparing the actual saved-source previews."""
import json
from PIL import Image
from history_of_countries import planning,frame_review,accepted_episode
from history_of_countries.footage_policy import observation_summary
from history_of_countries.core import key,save_json

def story():
    return {"title":"A founder","scenes":[{"scene_id":1,"chapter":"Roots","date_label":"1900",
        "narration":"The founder builds a factory and the workers gather."}]}

def test_story_first_keeps_useful_still_anchors_and_varies_repeated_portraits():
    assets=[{"id":aid,"subject":"The factory founder","medium":"photo"} for aid in ("one","two")]
    assets.append({"id":"camera","subject":"Workers in the factory","medium":"video","duration_seconds":30})
    media={"assets":assets,"scenes":{"1":["one","two","camera"]}}
    rows=planning.shots(story(),{"scenes":[{"scene_id":1,"duration":13.2}]},media,{"1":["one"]*3},
        prefer_planned=True,motion_first=True,story_first=True)
    assert [row["asset_id"] for row in rows]==["one","two","one"]
    assert sum(row["frames"] for row in rows)==396 and len(media["assets"])==3

def test_story_first_avoids_portrait_flashes_after_short_clips_when_full_footage_exists():
    assets=[{"id":"short","subject":"Factory workers","medium":"video","duration_seconds":4},
        {"id":"long","subject":"Factory workers","medium":"video","duration_seconds":30},
        {"id":"portrait","subject":"The founder","medium":"photo"}]
    media={"assets":assets,"scenes":{"1":[a["id"] for a in assets]}}
    rows=planning.shots(story(),{"scenes":[{"scene_id":1,"duration":13.2}]},media,{"1":["short","long","short"]},
        prefer_planned=True,motion_first=True,story_first=True)
    assert sum(row["frames"] for row in rows)==396
    assert all(row["frames"]>=60 for row in rows)
    assert "portrait" not in {row["asset_id"] for row in rows}
    assert len(media["assets"])==3

def test_story_first_replaces_a_graphic_video_with_available_broad_camera_context():
    assets=[{"id":"graphic","subject":"Factory animation","medium":"video","duration_seconds":20,
        "finished_frame_review":{"roles":["graphic"]}},
        {"id":"camera","subject":"Workers at another factory","medium":"video","duration_seconds":20,
        "inspection":{"relation":"related_context"}}]
    rows=planning.shots(story(),{"scenes":[{"scene_id":1,"duration":8.8}]},
        {"assets":assets,"scenes":{"1":["graphic","camera"]}},{"1":["graphic"]*2},
        prefer_planned=True,motion_first=True,story_first=True)
    assert {row["asset_id"] for row in rows}=={"camera"}

def test_old_repeat_notes_are_not_presented_as_current_pixel_evidence():
    asset={"editorial_observation":"Finished-film samples: Workers in a factory. Shot Q056 is an identical duplicate of Q025. Intrusive subtitle overlay at the bottom."}
    text=observation_summary(asset)
    assert "Q056" not in text and "Q025" not in text and "duplicate" not in text
    assert "Workers in a factory" in text and "subtitle overlay" in text

def test_review_does_not_repeat_old_cut_notes_or_accept_references_to_absent_shots(tmp_path,monkeypatch):
    movie=tmp_path/"film.mp4";movie.write_bytes(b"assembled export")
    def capture(*args,**kwargs):Image.new("RGB",(80,45),"gray").save(args[-1])
    monkeypatch.setattr(frame_review,"ffmpeg",capture)
    class API:
        def request(self,model,endpoint,body,kind,**kwargs):
            prompt=body["contents"][0]["parts"][0]["text"]
            assert "existing_note" not in prompt and "Q999" not in prompt
            value={"notes":[{"shot_id":"Q001","visible_subject":"Workers","role":"graphic",
                "issue":"Identical repeat of Q999."}]}
            return {"candidates":[{"content":{"parts":[{"text":json.dumps(value)}]}}]}
    catalogue={"assets":[{"id":"one","medium":"photo","subject":"Workers",
        "editorial_observation":"Repeat of Q999 from a prior cut."}]}
    rows=[{"asset_id":"one","scene_id":1,"global_start":0,"global_end":4.4}]
    report=frame_review.review(API(),movie,story(),rows,catalogue,tmp_path)
    assert report["assessed"] and report["notes"]==[]

def test_repeated_camera_setup_is_not_persisted_as_a_source_graphic_defect():
    catalogue={"assets":[{"id":"camera","medium":"video"}]}
    updated,changed=frame_review.apply_notes(catalogue,{"notes":[{
        "asset_id":"camera","visible_subject":"Workers","role":"graphic","issue":"Repeated duplicate of Q001."}]})
    assert changed==[] and updated["assets"]==catalogue["assets"]

def test_previous_preview_preferences_follow_the_story_and_preserve_all_sources(tmp_path):
    work=tmp_path/"countries";baseline=tmp_path/"preview-baseline"
    catalogue={"assets":[{"id":"one","medium":"video"},{"id":"two","medium":"video"}]}
    save_json(baseline/"accepted-inputs.json",{"script_fingerprint":key(story())})
    save_json(baseline/"timeline.json",[{"asset_id":"one"}])
    save_json(baseline/"preview-picture-review.json",{"notes":[{"shot_id":"Q001","asset_id":"one",
        "visible_subject":"A source subtitle overlay","role":"source_text","issue":"Large subtitle overlay."}]})
    updated,changed=accepted_episode.restore_picture_notes(story(),catalogue,work)
    assert changed==["one"] and len(updated["assets"])==2
    other={**story(),"title":"A different founder"}
    assert accepted_episode.restore_picture_notes(other,catalogue,work)==(catalogue,[])
