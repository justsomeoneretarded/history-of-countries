"""Prefer clear pictures while preserving broad footage availability and accepted speech."""
import json
import pytest
from pathlib import Path
from history_of_countries import frame_review,planning
from history_of_countries.core import ffmpeg,read_json,save_json
from history_of_countries.footage_policy import preferred_motion
from scripts import refine_episode

def passage():
    return {"scene_id":1,"chapter":"Roots","date_label":"1900",
            "narration":"The workers built a new factory."}

def library():
    return {"assets":[
        {"id":"photo","medium":"photo","subject":"The factory workers"},
        {"id":"host","medium":"video","subject":"A host presenting the factory documentary",
         "footage_presentation":"Host-presented documentary","duration_seconds":30},
        {"id":"workers","medium":"video","subject":"Workers inside the factory",
         "duration_seconds":12,"inspection":{"relation":"related_context"}}],
        "scenes":{"1":["photo","host","workers"]}}

def test_motion_does_not_force_a_source_presenter_over_available_related_camera_footage():
    media=library()
    rows=planning.shots({"title":"A factory","scenes":[passage()]},
        {"scenes":[{"scene_id":1,"duration":12}]},media,{"1":["photo","host","host"]},
        prefer_planned=True,motion_first=True)
    assert {row["asset_id"] for row in rows}=={"photo","workers"}
    assert {asset["id"] for asset in media["assets"]}=={"photo","host","workers"}
    assert sum(row["frames"] for row in rows)==360

def test_an_actual_subject_interview_remains_preferred_motion_and_weak_footage_is_a_last_fallback():
    assert preferred_motion({"subject":"The company founder speaking in an interview","medium":"video"})
    media=library();media["assets"]=[media["assets"][1]];media["scenes"]={"1":["host"]}
    rows=planning.shots({"scenes":[passage()]},{"scenes":[{"scene_id":1,"duration":8}]},
        media,{"1":["host"]},prefer_planned=True,motion_first=True)
    assert {row["asset_id"] for row in rows}=={"host"} and sum(row["frames"] for row in rows)==240

def test_finished_frame_notes_preserve_every_source_and_demote_only_comparatively():
    media=library()
    report={"notes":[{"asset_id":"host","visible_subject":"A modern documentary host",
        "role":"presenter","issue":"The host displaces useful pictures of the workers."}]}
    updated,changed=frame_review.apply_notes(media,report)
    assert changed==["host"] and [a["id"] for a in updated["assets"]]==[a["id"] for a in media["assets"]]
    assert "finished_frame_review" not in media["assets"][1]
    assert not preferred_motion(updated["assets"][1]) and preferred_motion(updated["assets"][2])

def test_finished_film_review_maps_only_supplied_shots_and_caches_the_same_export(tmp_path,monkeypatch):
    monkeypatch.setenv("GEMINI_FRAME_REVIEW_MODEL","gemini-3.6-flash")
    movie=tmp_path/"movie.mp4"
    ffmpeg("-f","lavfi","-i","testsrc2=size=320x180:rate=5","-t","8","-an","-c:v","libx264",movie)
    media=library();timeline=[
        {"asset_id":"photo","scene_id":1,"global_start":0,"global_end":4},
        {"asset_id":"host","scene_id":1,"global_start":4,"global_end":8}]
    class API:
        calls=0
        def request(self,model,endpoint,body,kind,**kwargs):
            self.calls+=1
            assert model=="gemini-3.6-flash"
            raw={"notes":[{"shot_id":"Q002","visible_subject":"A source presenter",
                    "role":"presenter","issue":"Prefer the subject's actual activity."},
                  {"shot_id":"Q001","visible_subject":"A related historical location","role":"camera","issue":"This location is anachronistic for the narrated timeline."},
                  {"shot_id":"invented","visible_subject":"A claim","role":"unrelated","issue":"Invalid ID"}]}
            return {"candidates":[{"content":{"parts":[{"text":json.dumps(raw)}]}}]}
    api=API();story={"title":"A factory","scenes":[passage()]}
    report=frame_review.review(api,movie,story,timeline,media,tmp_path)
    assert report["assessed"] and report["sample_count"]==2
    assert len(report["notes"])==1 and report["notes"][0]["asset_id"]=="host"
    assert len(report["context_advice"])==1 and report["context_advice"][0]["asset_id"]=="photo"
    assert report["notes"][0]["seconds"]==6
    assert frame_review.review(api,movie,story,timeline,media,tmp_path)==report and api.calls==1

def test_refinement_reuses_saved_speech_and_sources_without_running_the_pipeline_again(tmp_path,monkeypatch):
    work=tmp_path/"work";output=tmp_path/"output";output.mkdir()
    (output/"final.mp4").write_bytes(b"saved playable export")
    story={"title":"A factory","scenes":[passage()]};speech={"voice":"Orus","scenes":[{"scene_id":1,"duration":12}]}
    save_json(work/"script.json",story);save_json(work/"speech/speech.json",speech)
    save_json(work/"media/media.json",library())
    save_json(output/"timeline.json",[{"asset_id":"host","scene_id":1,"global_start":0,"global_end":12,"frames":360}])
    calls=[]
    def review(*args,**kwargs):
        index=kwargs["pass_index"]
        return {"assessed":True,"sample_count":1,"errors":[],"notes":[] if index else [
            {"shot_id":"Q001","asset_id":"host","visible_subject":"A modern presenter","role":"presenter","issue":"Shows a host rather than workers."}]}
    def render(script,accepted,catalogue,*args,**kwargs):
        assert accepted==speech and script==story
        assert len(catalogue["assets"])==3
        assert kwargs["picture_timeline"][0]["asset_id"]!="host"
        assert kwargs["picture_timeline"][0]["frames"]==360
        assert kwargs["request"]["preserve_encoded_audio"]==str(output/"final.mp4")
        calls.append("render")
    def forbidden(*args,**kwargs):raise AssertionError("Writing, source discovery and TTS must not run again")
    monkeypatch.setattr(frame_review,"review",review)
    monkeypatch.setattr(refine_episode.runner,"render",render)
    monkeypatch.setattr(refine_episode.runner,"run",forbidden)
    result=refine_episode.refine({"phase":"full"},work,output,api=object(),passes=1)
    assert calls==["render"] and result["remaining_notes"]==0
    assert read_json(work/"speech/speech.json")==speech


def test_a_flagged_presenter_cannot_return_as_the_first_still_anchor():
    media=library()
    media["assets"].append({"id":"host-frame","medium":"photo","subject":"Factory workers",
                            "derived_from_video":"host"})
    media["scenes"]["1"].append("host-frame")
    media,_=frame_review.apply_notes(media,{"notes":[{"asset_id":"host",
        "visible_subject":"A modern presenter","role":"presenter","issue":"Host displaces the subject."}]})
    rows=planning.shots({"title":"A factory","scenes":[passage()]},
        {"scenes":[{"scene_id":1,"duration":12}]},media,{"1":["host-frame","workers","workers"]},
        prefer_planned=True,motion_first=True)
    assert rows[0]["asset_id"]=="photo" and "host-frame" not in {row["asset_id"] for row in rows}
    assert len(media["assets"])==4

def test_picture_planning_uses_the_observed_subject_when_a_saved_description_is_wrong():
    asset={"id":"a","medium":"photo","subject":"A factory exterior",
           "finished_frame_review":{"roles":["presenter"],"visible_subjects":["A modern studio presenter"]}}
    assert planning.compact_media(asset)["subject"]=="A modern studio presenter"

def test_a_partial_finished_review_retries_only_the_failed_batch(tmp_path,monkeypatch):
    from PIL import Image
    from history_of_countries.media_api import TransientAPIUnavailable
    movie=tmp_path/"movie.mp4";movie.write_bytes(b"completed film")
    def capture(*args,**kwargs):Image.new("RGB",(80,45),"gray").save(args[-1])
    monkeypatch.setattr(frame_review,"ffmpeg",capture)
    timeline=[{"asset_id":"photo","scene_id":1,"global_start":i,"global_end":i+1} for i in range(49)]
    class API:
        calls=0
        def request(self,*args,**kwargs):
            self.calls+=1
            if self.calls==2:raise TransientAPIUnavailable("Temporary provider outage")
            return {"candidates":[{"content":{"parts":[{"text":'{"notes":[]}'}]}}]}
    api=API();story={"title":"A factory","scenes":[passage()]}
    first=frame_review.review(api,movie,story,timeline,library(),tmp_path)
    assert not first["assessed"] and api.calls==2
    second=frame_review.review(api,movie,story,timeline,library(),tmp_path)
    assert second["assessed"] and api.calls==3
    assert frame_review.review(api,movie,story,timeline,library(),tmp_path)==second and api.calls==3


def test_first_source_presenter_class_also_applies_to_its_derived_photo():
    media=library();media["assets"][1]["inspection"]={"presentation_class":"modern_presenter"}
    media["assets"].append({**media["assets"][1],"id":"host-frame","medium":"photo","derived_from_video":"host"})
    media["scenes"]["1"].append("host-frame")
    rows=planning.shots({"title":"A factory","scenes":[passage()]},
        {"scenes":[{"scene_id":1,"duration":12}]},media,{"1":["host-frame","workers","workers"]},
        prefer_planned=True,motion_first=True)
    assert rows[0]["asset_id"]=="photo" and "host-frame" not in {row["asset_id"] for row in rows}
    assert len(media["assets"])==4


def test_resume_restores_last_legacy_finished_pass_without_source_reinspection(tmp_path):
    from history_of_countries.core import key
    story={"title":"A factory","scenes":[passage()]}
    save_json(tmp_path/"storyboard.json",{"script_fingerprint":key(story)})
    save_json(tmp_path/"finished-frame-review/a/review.json",{"pass_index":0,"notes":[]})
    save_json(tmp_path/"finished-frame-review/b/review.json",{"pass_index":2,"notes":[
        {"asset_id":"host","visible_subject":"A modern presenter","role":"presenter","issue":"Source presenter displaces the subject."}]})
    original=library()
    updated,changed=frame_review.restore_latest_preferences(original,story,tmp_path)
    assert changed==["host"] and not preferred_motion(updated["assets"][1])
    assert len(updated["assets"])==len(original["assets"])
    assert "finished_frame_review" not in original["assets"][1]

def test_latest_finished_review_from_a_different_story_does_not_change_the_library(tmp_path):
    save_json(tmp_path/"finished-frame-review-latest.json",{"script_fingerprint":"another-story","review":{"notes":[
        {"asset_id":"host","visible_subject":"A modern presenter","role":"presenter","issue":"Old episode advice"}]}})
    original=library()
    updated,changed=frame_review.restore_latest_preferences(original,{"title":"A factory","scenes":[passage()]},tmp_path)
    assert updated is original and changed==[]


@pytest.mark.parametrize("legacy",[False,True])
def test_checkpoint_recovery_preserves_finished_picture_advice_and_accepted_speech(tmp_path,monkeypatch,legacy):
    from scripts import request
    from history_of_countries.core import key
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("RESUME_ARTIFACT","countries-checkpoint")
    story={"title":"A factory","scenes":[passage()]}
    settings={"title":"A factory","brief":"How the factory developed.","minutes":1,"voice":"Orus"}
    accepted={"voice":"Orus","scenes":[{"scene_id":1,"duration":12}]}
    save_json("work/input.json",settings)
    save_json("work/restore/request.json",settings)
    save_json("work/restore/script.json",story)
    save_json("work/restore/speech/speech.json",accepted)
    save_json("work/restore/media/media.json",library())
    save_json("work/restore/storyboard.json",{"script_fingerprint":key(story)})
    report={"script_fingerprint":key(story),"pass_index":2,"created_at":200,"notes":[
        {"asset_id":"host","visible_subject":"A modern presenter","role":"presenter",
         "issue":"The presenter displaces useful pictures of the workers."}]}
    save_json("work/restore/finished-frame-review/final/review.json",report)
    if not legacy:
        save_json("work/restore/finished-frame-review-latest.json",{"script_fingerprint":key(story),"review":report})
    def forbidden(*args,**kwargs):raise AssertionError("Recovery must reuse observations without calling a reviewer")
    monkeypatch.setattr(frame_review,"review",forbidden)
    request.restore()
    work=Path("work/countries")
    recovered=read_json(work/"media/media.json")
    updated,changed=frame_review.restore_latest_preferences(recovered,story,work)
    assert changed==["host"] and not preferred_motion(updated["assets"][1])
    assert read_json(work/"speech/speech.json")==accepted
    assert (work/"finished-frame-review/final/review.json").exists()
    assert not Path("work/restore").exists()
    rows=planning.shots(story,accepted,updated,{"1":["photo","host","host"]},
        prefer_planned=True,motion_first=True)
    assert {row["asset_id"] for row in rows}=={"photo","workers"}
    assert len(updated["assets"])==3
