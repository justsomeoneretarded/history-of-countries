from history_of_countries import open_footage
from history_of_countries.core import key

def test_refreshed_camera_inspection_replaces_old_label_and_scene_mapping():
    old={"id":"clip","subject":"Old wrong label","sha256":"same-bytes","inspection":{"scene_id":"1"}}
    other={"id":"other"}
    assets=[old,other];mapping={"1":["clip"],"2":["other"]}
    updated={**old,"subject":"Actual camera subject","inspection":{"scene_id":"2"}}
    open_footage.store_excerpt(assets,mapping,updated)
    assert len(assets)==2 and next(row for row in assets if row["id"]=="clip")["subject"]=="Actual camera subject"
    assert mapping=={"2":["other","clip"]}
    assert updated["sha256"]=="same-bytes"

def test_cached_latest_review_can_recover_a_corrected_existing_clip_without_redownloading():
    start,end=38.,48.;aid="commons-video-source-"+key(start,end)
    assets=[{"id":aid,"subject":"Incorrect old object","sha256":"existing-file","inspection":{}}]
    mapping={"1":[aid]}
    segment={"start":start,"end":end,"scene_id":"2","observed":"A camera view of a surviving religious object.",
             "narration_anchor":"Christianity shapes the kingdom.","presentation":"surviving_object"}
    reports=[{"source_id":"commons-video-source","mode":"Gemini_direct_source_video","segments":[segment]}]
    open_footage.reconcile_excerpts(assets,mapping,reports)
    assert assets[0]["subject"]==segment["observed"] and assets[0]["sha256"]=="existing-file"
    assert assets[0]["inspection"]==segment and mapping=={"2":[aid]}
