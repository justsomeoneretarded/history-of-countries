"""Avoid accidental flashes from used-up sources without excluding short footage."""
from history_of_countries import planning

def setup_cut(duration=12,with_long=True,with_still=False):
    story={"title":"The campaign","scenes":[{"scene_id":1,"chapter":"Roots","date_label":"1900",
        "narration":"The troops gathered before marching through the town."}]}
    speech={"scenes":[{"scene_id":1,"duration":duration}]}
    assets=[{"id":"short","medium":"video","subject":"Troops gather","duration_seconds":5,
        "inspection":{"relation":"exact_event"}}]
    if with_long:assets.append({"id":"long","medium":"video","subject":"Troops march through a town",
        "duration_seconds":30,"inspection":{"relation":"related_context"}})
    if with_still:assets.append({"id":"photo","medium":"photo","subject":"The troops"})
    media={"assets":assets,"scenes":{"1":[a["id"] for a in assets]}}
    return story,speech,media

def test_a_longer_available_shot_replaces_only_the_used_clips_subsecond_remainder():
    story,speech,media=setup_cut()
    rows=planning.shots(story,speech,media,{"1":["short","short","long"]},
        prefer_planned=True,motion_first=True)
    assert sum(row["frames"] for row in rows)==360
    assert all(row["frames"]>=30 for row in rows)
    assert sum(row["frames"] for row in rows if row["asset_id"]=="short")==132
    assert len(media["assets"])==2

def test_a_short_remainder_is_still_usable_without_another_moving_alternative():
    story,speech,media=setup_cut(duration=8,with_long=False,with_still=True)
    rows=planning.shots(story,speech,media,{"1":["short","short"]},
        prefer_planned=True,motion_first=True)
    assert sum(row["frames"] for row in rows)==240
    assert sum(row["frames"] for row in rows if row["asset_id"]=="short")==150
    assert any(row["frames"]==18 for row in rows)

def test_deliberate_director_choices_keep_their_short_moment():
    story,speech,media=setup_cut()
    rows=planning.shots(story,speech,media,{"1":["short","short","long"]},
        prefer_planned=True,motion_first=True,respect_choices=True)
    assert sum(row["frames"] for row in rows)==360
    assert sum(row["frames"] for row in rows if row["asset_id"]=="short")==150
    assert any(row["frames"]==18 for row in rows)
