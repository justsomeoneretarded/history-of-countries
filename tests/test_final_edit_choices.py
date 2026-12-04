"""Regressions from the actual exported-film cleanup."""
import pytest
from history_of_countries.core import PipelineError
from history_of_countries import planning
from history_of_countries.runner import apply_scene_orders

def inputs():
    script={"title":"The army","scenes":[{"scene_id":1,"chapter":"Hook","date_label":"1896","narration":"The army advances."}]}
    speech={"scenes":[{"scene_id":1,"duration":13.2}]}
    catalog={"assets":[{"id":"clip","medium":"video","subject":"Army advances","duration_seconds":2},
        {"id":"chosen","medium":"photo","subject":"Commander portrait"},
        {"id":"unplanned","medium":"photo","subject":"The army advances army camp supply uniforms"}],
        "scenes":{"1":["clip","chosen","unplanned"]}}
    return script,speech,catalog

def test_exhausted_video_keeps_the_chosen_picture_context_instead_of_injecting_an_unused_keyword_match():
    script,speech,catalog=inputs()
    rows=planning.shots(script,speech,catalog,{"1":["clip","chosen","clip"]},
        prefer_planned=True,motion_first=True,respect_choices=True)
    assert {row["asset_id"] for row in rows}=={"clip","chosen"}
    assert sum(row["frames"] for row in rows)==396
    assert sum(row["frames"] for row in rows if row["asset_id"]=="clip")==60
    assert len(catalog["assets"])==3

def test_director_scene_order_controls_the_cut_while_leaving_the_whole_source_library_available():
    script,speech,catalog=inputs()
    board={"mode":"Gemini_spoken_cue_media_order","scenes":[{"scene_id":"1","asset_ids":["unplanned"]*3}]}
    rows,revised=apply_scene_orders(script,speech,catalog,board,{"1":["chosen","clip","chosen"]})
    assert rows[0]["asset_id"]=="chosen" and rows[-1]["asset_id"]=="chosen"
    assert {row["asset_id"] for row in rows}<={"chosen","clip"}
    assert revised["directed_scenes"]==["1"] and revised["mode"].endswith("directed_scene_orders")
    assert board["scenes"][0]["asset_ids"]==["unplanned"]*3 and len(catalog["assets"])==3
    assert sum(row["frames"] for row in rows)==396

@pytest.mark.parametrize("overrides",[{"missing":["chosen"]},{"1":["missing"]}])
def test_directed_orders_reject_typographical_scene_or_asset_ids(overrides):
    script,speech,catalog=inputs()
    board={"mode":"Gemini","scenes":[{"scene_id":"1","asset_ids":["chosen"]*3}]}
    with pytest.raises(PipelineError,match="unknown"):
        apply_scene_orders(script,speech,catalog,board,overrides)

def test_exhausted_camera_clip_uses_other_chosen_pictures_before_its_own_frozen_frame():
    script,speech,catalog=inputs()
    script["scenes"].append({**script["scenes"][0],"scene_id":2})
    speech["scenes"].append({"scene_id":2,"duration":4.4})
    catalog["assets"].append({"id":"frame","medium":"photo","subject":"The army advances","derived_from_video":"clip"})
    catalog["scenes"]["1"].append("frame")
    catalog["scenes"]["2"]=["chosen"]
    rows=planning.shots(script,speech,catalog,{"1":["clip"]*3,"2":["chosen"]},
        prefer_planned=True,motion_first=True,respect_choices=True)
    assert {row["asset_id"] for row in rows}<={"clip","chosen"}
    assert sum(row["frames"] for row in rows)==528
