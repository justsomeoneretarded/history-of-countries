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
