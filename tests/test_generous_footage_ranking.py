"""Acceptance is broad; relevance only orders usable alternatives."""
import pytest
from history_of_countries import planning,footage_review,youtube
from history_of_countries.footage_policy import ranked_clips

def passage():
    return {"scene_id":1,"chapter":"Roots","narration":"A revolution changed the country's government.",
        "date_label":"1830","location":"Brussels","asset_search_term":"Belgian independence"}

def clip(ident,relation,seconds=4):
    return {"id":ident,"medium":"video","subject":ident,"duration_seconds":seconds,
        "inspection":{"relation":relation,"relevance_score":10}}

def test_comparative_rank_keeps_every_usable_option():
    options=[clip("scenery","general_context"),clip("related","related_context"),
        clip("event","exact_event"),clip("person","same_subject")]
    assert [a["id"] for a in ranked_clips(options,passage())]==["event","person","related","scenery"]
    assert len(ranked_clips([clip("only","general_context")],passage()))==1

def test_editor_uses_best_remaining_alternative_then_broader_footage():
    assets=[clip("broad","related_context"),clip("exact","exact_event"),
        {"id":"still","medium":"photo"}]
    media={"assets":assets,"scenes":{"1":["broad","exact","still"]}}
    speech={"scenes":[{"scene_id":1,"duration":12}]}
    shots=planning.shots({"scenes":[passage()]},speech,media,{"1":["broad","still","exact"]})
    assert shots[0]["asset_id"]=="exact"
    assert next(shot["asset_id"] for shot in shots if shot["asset_id"]!="exact")=="broad"
    assert shots[-1]["asset_id"]=="still"
    assert sum(shot["frames"] for shot in shots)==360

def test_unmatched_words_dates_and_low_confidence_do_not_reject_selected_footage():
    row={"scene_id":"1","start":1,"end":91,"observed":"A source recording of people gathered outdoors.",
        "confidence":.1,"clean_frame":False,"real_moving_footage":False,
        "historical_period_supported":False,"narration_anchor":"Broad context, not a verbatim sentence.",
        "presentation":"period_event"}
    source={"duration":100,"title":"A recording from a different decade"}
    result=footage_review.validate_segments({"segments":[row]},source,[passage()],[(0,100)])
    assert len(result["segments"])==1 and result["segments"][0]["end"]==91

def test_search_and_candidate_admission_do_not_filter_licence_or_access():
    assert "sp=" not in youtube.search_url("Belgium history footage")
    for info in ({"id":"source"},{"id":"source","license":"Standard YouTube License"},
        {"id":"source","availability":"private","has_drm":True}):
        assert youtube.reusable(info)

def test_ranked_choices_encode_into_actual_video_in_the_selected_order(tmp_path,monkeypatch):
    from history_of_countries import editing
    from history_of_countries.core import ffmpeg,duration
    from PIL import Image
    monkeypatch.setitem(editing.PROFILES,"test",(320,180,30))
    assets=[]
    for ident,color,relation in (("context","red","related_context"),("event","blue","exact_event")):
        movie=tmp_path/(ident+".mp4")
        ffmpeg("-f","lavfi","-i","color=c="+color+":s=320x180:r=30","-t","2",
            "-an","-c:v","libx264","-pix_fmt","yuv420p",movie)
        assets.append({**clip(ident,relation,2),"path":str(movie)})
    still=tmp_path/"still.png";Image.new("RGB",(320,180),"green").save(still)
    assets.append({"id":"still","path":str(still),"medium":"photo"})
    media={"assets":assets,"scenes":{"1":["context","event","still"]}}
    scene=passage();scene["date_label"]=""
    shots=planning.shots({"scenes":[scene]},{"scenes":[{"scene_id":1,"duration":6}]},media,{"1":["context","event","still"]})
    records={asset["id"]:asset for asset in assets}
    encoded=[editing.render_shot(records[shot["asset_id"]],shot,tmp_path/"shots","test") for shot in shots]
    movie=tmp_path/"ranked.mp4";editing.concat(encoded,movie)
    assert duration(movie)==pytest.approx(6,abs=.04)
    for second,channel in ((.5,2),(2.5,0),(4.5,1)):
        frame=tmp_path/(str(second)+".png")
        ffmpeg("-ss",str(second),"-i",movie,"-frames:v","1",frame)
        with Image.open(frame) as picture:
            pixel=picture.convert("RGB").getpixel((160,90))
            assert pixel[channel]>max(value for i,value in enumerate(pixel) if i!=channel)+60
