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


def test_a_full_moving_alternative_avoids_a_tiny_still_tail_at_the_end_of_a_cue():
    story,speech,media=setup_cut(with_still=True)
    media["assets"][0]["duration_seconds"]=4.3
    rows=planning.shots(story,speech,media,{"1":["short","long","long"]},
        prefer_planned=True,motion_first=True)
    assert sum(row["frames"] for row in rows)==360
    assert rows[0]["asset_id"]=="long"
    assert all(row["frames"]>=30 for row in rows)
    assert len(media["assets"])==3

def test_scope_and_stability_advice_rank_pictures_without_losing_broad_camera_context():
    from history_of_countries.footage_policy import preferred_motion
    broad={"id":"related","medium":"video","subject":"Another historical leader reviewing documents",
        "finished_frame_review":{"roles":["unrelated","camera"],"visible_subjects":["A related ruler"],
            "observations":["This historical ruler postdates the narrated timeline."]}}
    assert preferred_motion(broad)
    museum={"id":"tour","medium":"video","subject":"A museum display",
        "finished_frame_review":{"roles":["camera"],"visible_subjects":["A display case"],
            "observations":["Modern shaky handheld tour footage of a museum display."]}}
    assert not preferred_motion(museum)
