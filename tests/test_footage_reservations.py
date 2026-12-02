"""Compile generous source choices without forcing irrelevant filler or loops."""
from history_of_countries import planning
from history_of_countries.footage_policy import static_backdrop


def passage(ident):
    return {"scene_id":ident,"chapter":"Roots","date_label":"1896",
        "narration":"The army advances into a dangerous campaign."}


def catalogue(seconds=8.8):
    return {"assets":[
        {"id":"photo","medium":"photo","subject":"The campaign commander"},
        {"id":"army","medium":"video","subject":"Related troops marching in a different decade",
         "duration_seconds":seconds,"inspection":{"relation":"related_context"}},
        {"id":"interview","medium":"video","subject":"An unrelated interview about spiritual transformation",
         "duration_seconds":40}],
        "scenes":{str(i):["photo","army","interview"] for i in (1,2,3)}}


def test_model_choices_do_not_force_an_unrelated_interview_over_available_images():
    media=catalogue(8)
    rows=planning.shots({"scenes":[passage(1)]},{"scenes":[{"scene_id":1,"duration":18}]},
        media,{"1":["photo","army","photo","photo"]},
        prefer_planned=True,motion_first=True,respect_choices=True)
    assert sum(row["frames"] for row in rows)==540
    assert 0<sum(row["frames"] for row in rows if row["asset_id"]=="army")<=240
    assert "interview" not in {row["asset_id"] for row in rows}
    assert {asset["id"] for asset in media["assets"]}=={"photo","army","interview"}


def test_finite_footage_is_reserved_for_later_planned_passages():
    media=catalogue()
    rows=planning.shots({"scenes":[passage(i) for i in (1,2,3)]},
        {"scenes":[{"scene_id":i,"duration":8.8} for i in (1,2,3)]},
        media,{str(i):["photo","army"] for i in (1,2,3)},
        prefer_planned=True,motion_first=True,respect_choices=True)
    moving=[row for row in rows if row["asset_id"]=="army"]
    assert [row["scene_id"] for row in moving]==[1,3]
    assert [row["source_start"] for row in moving]==[0,4.4]
    assert sum(row["frames"] for row in moving)==264
    assert sum(row["frames"] for row in rows)==792
    assert "interview" not in {row["asset_id"] for row in rows}


def test_animated_source_graphics_remain_available_as_a_picture_fallback():
    media=catalogue(4.4)
    media["assets"].extend([
        {"id":"graphic","medium":"video","subject":"Animated map with historical cartoon characters",
         "duration_seconds":30},
        {"id":"graphic-still","medium":"photo","subject":"Map of the campaign",
         "derived_from_video":"graphic"}])
    media["scenes"]["1"].extend(["graphic","graphic-still"])
    assert static_backdrop(media["assets"][-2])
    rows=planning.shots({"scenes":[passage(1)]},{"scenes":[{"scene_id":1,"duration":18}]},
        media,{"1":["photo","army","graphic","photo"]},
        prefer_planned=True,motion_first=True,respect_choices=True)
    assert "graphic-still" in {row["asset_id"] for row in rows}
    assert "graphic" not in {row["asset_id"] for row in rows}
    assert sum(row["frames"] for row in rows)==540


def test_unselected_clips_stay_usable_when_no_picture_alternative_exists():
    media=catalogue(1)
    media["assets"]=[asset for asset in media["assets"] if asset["medium"]=="video"]
    media["scenes"]["1"]=["army","interview"]
    rows=planning.shots({"scenes":[passage(1)]},{"scenes":[{"scene_id":1,"duration":8.8}]},
        media,{"1":["army","army"]},
        prefer_planned=True,motion_first=True,respect_choices=True)
    assert "interview" in {row["asset_id"] for row in rows}
    assert sum(row["frames"] for row in rows)==264
    assert sum(row["frames"] for row in rows if row["asset_id"]=="army")==30


def test_local_fallback_also_preserves_chosen_context_instead_of_forcing_filler(tmp_path):
    media=catalogue()
    rows,board=planning.make(None,{"title":"A campaign","scenes":[passage(1)]},
        {"scenes":[{"scene_id":1,"duration":18}]},media,tmp_path)
    assert board["mode"]=="local_relevant_media"
    assert "interview" not in {row["asset_id"] for row in rows}
    assert sum(row["frames"] for row in rows)==540


def test_picture_cues_are_preserved_even_with_spare_interview_footage():
    media={"assets":[
        {"id":"portrait","medium":"photo","subject":"The founder"},
        {"id":"speaker","medium":"video","subject":"The founder speaking in an interview","duration_seconds":60},
        {"id":"factory","medium":"photo","subject":"The company factory"},
        {"id":"office","medium":"photo","subject":"The company headquarters"}],
        "scenes":{"1":["portrait","speaker","factory","office"]}}
    rows=planning.shots({"scenes":[passage(1)]},{"scenes":[{"scene_id":1,"duration":18}]},
        media,{"1":["portrait","speaker","factory","office"]},
        prefer_planned=True,motion_first=True,respect_choices=True)
    assert [row["asset_id"] for row in rows]==["portrait","speaker","factory","office"]
    assert sum(row["frames"] for row in rows)==540
    assert len(media["assets"])==4
