"""Regressions found by inspecting the actual Adwa preview."""
import pytest
from history_of_countries import planning
from history_of_countries.voices import target_word_rate

def selection():
    return {"primary":"Orus","fallback":"Kit Laser","ranking":[{"name":"Orus","words_per_minute":155.142},
        {"name":"Kit Laser","words_per_minute":177.642}],"production_word_rates":{"Orus":{"words_per_minute":145.318}}}

def test_long_form_rate_takes_precedence_over_a_short_voice_benchmark():
    assert target_word_rate("Orus",selection=selection())==145
    assert target_word_rate("Kit Laser",selection=selection())==178
    assert target_word_rate("auto",selection=selection())==145

@pytest.mark.parametrize("invalid",[None,0,600,"145"])
def test_invalid_production_rates_do_not_replace_verified_benchmarks(invalid):
    data=selection();data["production_word_rates"]["Orus"]["words_per_minute"]=invalid
    assert target_word_rate("Orus",selection=data)==155

def test_exhausted_short_video_uses_fresh_related_photos_instead_of_repeating_one_frame():
    script={"title":"A campaign","scenes":[{"scene_id":1,"chapter":"Hook","date_label":"1896","narration":"The army advances."}]}
    speech={"scenes":[{"scene_id":1,"duration":13.2}]}
    media={"assets":[{"id":"army","medium":"video","subject":"Army advances","duration_seconds":2},
        {"id":"frame","medium":"photo","subject":"Army advances","derived_from_video":"army"},
        {"id":"photo-a","medium":"photo","subject":"Army advances"},{"id":"photo-b","medium":"photo","subject":"Army advances"}],
        "scenes":{"1":["army","frame","photo-a","photo-b"]}}
    rows=planning.shots(script,speech,media,{"1":["army"]*3},prefer_planned=True)
    assert rows[0]["asset_id"]=="army"
    assert len({row["asset_id"] for row in rows[1:]})>=2
    assert sum(row["frames"] for row in rows if row["asset_id"]=="army")==60
    assert sum(row["frames"] for row in rows)==396
    assert {asset["id"] for asset in media["assets"]}=={"army","frame","photo-a","photo-b"}

def test_tighter_adwa_story_fits_the_measured_long_form_voice_and_chapter_intake():
    from history_of_countries.editorial_story import load_draft,validate_edit
    evidence={"sources":[{"id":"live","title":"Battle of Adwa","url":"https://en.wikipedia.org/wiki/Battle_of_Adwa"}]}
    story=load_draft("adwa-final","Battle of Adwa",evidence)
    words=sum(len(scene["narration"].split()) for scene in story["scenes"])
    assert 1250<=words<=1320
    assert validate_edit(story,evidence,words)==words

def test_director_replacement_cannot_reintroduce_the_old_clips_frozen_frame():
    from history_of_countries.runner import apply_director_replacements
    script={"scenes":[{"scene_id":1,"chapter":"Roots","date_label":"1896","narration":"The army advances."}]}
    speech={"scenes":[{"scene_id":1,"duration":12,"words":[]}]}
    catalogue={"assets":[{"id":"old","medium":"video","duration_seconds":1},
        {"id":"old-frame","medium":"photo","derived_from_video":"old"},
        {"id":"good","medium":"video","duration_seconds":4},{"id":"good-frame","medium":"photo","derived_from_video":"good"}],
        "scenes":{"1":["old","old-frame","good-frame"]}}
    board={"mode":"Gemini_spoken_cue_media_order","scenes":[{"scene_id":"1","asset_ids":["old","old-frame","old"]}]}
    rows,revised=apply_director_replacements(script,speech,catalogue,board,{"old":"good"})
    assert {row["asset_id"] for row in rows}<={"good","good-frame"}
    assert set(catalogue["scenes"]["1"])=={"old","old-frame","good-frame"}

def test_prior_corrections_are_rebound_only_to_assets_present_in_the_new_edit(tmp_path):
    from history_of_countries.runner import director_intent,apply_visual_notes
    from history_of_countries.core import read_json
    catalogue={"assets":[{"id":"old","creator":"Preview source"},{"id":"good","creator":"Archive"}],"scenes":{"1":["old","good"]}}
    request={"prior_shot_replacements":{"old":"good","no-longer-present":"good"}}
    assert director_intent(request,tmp_path,{"title":"A story"},catalogue)=={"old":"good"}
    assert read_json(tmp_path/"director-corrections.json")["shot_replacements"]=={"old":"good"}
    noted=apply_visual_notes(catalogue,[{"creator":"Preview source","observation":"Prefer cleaner alternatives."}])
    assert len(noted["assets"])==2 and noted["scenes"]==catalogue["scenes"]
    assert noted["assets"][0]["editorial_observation"]=="Prefer cleaner alternatives."
