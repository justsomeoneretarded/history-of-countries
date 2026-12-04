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
