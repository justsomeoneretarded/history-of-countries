"""Local appearance advice is a fallback, never footage eligibility screening."""
from pathlib import Path
from PIL import Image
from history_of_countries import local_style,frame_review
from history_of_countries.media_api import TransientAPIUnavailable

def rows():
    return [{"shot_id":"Q001","asset_id":"paint-video","medium":"video","description":"Related historical scene"},
        {"shot_id":"Q002","asset_id":"paint-still","medium":"photo","description":"Related historical painting"},
        {"shot_id":"Q003","asset_id":"camera","medium":"video","description":"Related activity"}]

def test_style_advice_exempts_still_images_and_retains_ambiguous_camera_footage():
    original=rows();notes=local_style.style_notes(original,[[.05,.05,.4,.4,.1],
        [.01,.01,.88,.05,.05],[.3,.25,.15,.15,.15]])
    assert len(notes)==1 and notes[0]["asset_id"]=="paint-video" and notes[0]["role"]=="graphic"
    assert len(original)==3 and original[1]["medium"]=="photo"
    assert all("date" not in row and "licence" not in row for row in notes)

def test_local_style_results_are_cached_for_the_same_finished_frames(tmp_path,monkeypatch):
    calls=[]
    def predict(paths,descriptions):
        calls.append(paths)
        assert descriptions[0] in {"Related historical scene","Another related scene"}
        assert descriptions[1]=="Related activity"
        assert all(path.parent==tmp_path for path in paths)
        return [[.05,.05,.4,.4,.1],[.4,.4,.1,.05,.05]]
    monkeypatch.setattr(local_style,"predictions",predict)
    first=local_style.review(rows(),tmp_path);second=local_style.review(rows(),tmp_path)
    assert first["assessed"] and first["notes"]==second["notes"] and len(calls)==1
    assert first["samples"]==2
    changed=rows();changed[0]["description"]="Another related scene"
    assert local_style.review(changed,tmp_path)["assessed"] and len(calls)==2

def test_provider_outage_can_add_local_finished_frame_advice_without_claiming_full_review(tmp_path,monkeypatch):
    movie=tmp_path/"film.mp4";movie.write_bytes(b"completed movie")
    def capture(*args,**kwargs):Image.new("RGB",(80,45),"gray").save(args[-1])
    monkeypatch.setattr(frame_review,"ffmpeg",capture)
    def predict(paths,descriptions):return [[.02,.03,.55,.3,.1] for _ in paths]
    monkeypatch.setattr(local_style,"predictions",predict)
    class API:
        def request(self,*args,**kwargs):raise TransientAPIUnavailable("Temporary outage")
    timeline=[{"asset_id":"paint-video","scene_id":1,"global_start":0,"global_end":4}]
    catalogue={"assets":[{"id":"paint-video","medium":"video","subject":"Related scene"}],"scenes":{"1":["paint-video"]}}
    script={"title":"A history","scenes":[{"scene_id":1,"narration":"People build a state."}]}
    report=frame_review.review(API(),movie,script,timeline,catalogue,tmp_path)
    assert not report["assessed"] and report["style_fallback"]["assessed"]
    assert report["notes"][0]["asset_id"]=="paint-video"
    updated,changed=frame_review.apply_notes(catalogue,report)
    assert changed==["paint-video"] and len(updated["assets"])==len(catalogue["assets"])
    assert "finished_frame_review" not in catalogue["assets"][0]


def test_successful_general_review_does_not_hide_separate_visual_form_advice(tmp_path,monkeypatch):
    movie=tmp_path/"film.mp4";movie.write_bytes(b"completed movie")
    def capture(*args,**kwargs):Image.new("RGB",(80,45),"gray").save(args[-1])
    monkeypatch.setattr(frame_review,"ffmpeg",capture)
    monkeypatch.setattr(local_style,"predictions",lambda paths,descriptions:[[.01,.01,.6,.3,.08] for _ in paths])
    class API:
        def request(self,*args,**kwargs):
            return {"candidates":[{"content":{"parts":[{"text":'{"notes":[]}'}]}}]}
    timeline=[{"asset_id":"scene","scene_id":1,"global_start":0,"global_end":4}]
    media={"assets":[{"id":"scene","medium":"video","subject":"Historical scene"}],"scenes":{"1":["scene"]}}
    script={"title":"A history","scenes":[{"scene_id":1,"narration":"People built a state."}]}
    report=frame_review.review(API(),movie,script,timeline,media,tmp_path)
    assert report["assessed"] and report["style_fallback"]["assessed"]
    assert report["notes"][0]["asset_id"]=="scene" and report["notes"][0]["role"]=="graphic"
    assert len(media["assets"])==1 and "finished_frame_review" not in media["assets"][0]
