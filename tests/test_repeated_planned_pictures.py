"""Balance repeated planned pictures without removing broadly useful media."""
from history_of_countries import planning

def test_used_planned_camera_prefers_comparable_unused_camera_without_a_reuse_cap():
    script={"title":"Factory workers","scenes":[{"scene_id":i,"chapter":"Roots",
        "date_label":"1900","narration":"Workers at the factory."} for i in (1,2)]}
    speech={"scenes":[{"scene_id":i,"duration":18,"words":[]} for i in (1,2)]}
    media={"assets":[{"id":aid,"medium":"video","subject":"Workers at the factory",
        "duration_seconds":60,"inspection":{"relation":"same_subject"}} for aid in ("one","two")],
        "scenes":{"1":["one","two"],"2":["one","two"]}}
    orders={"1":["one"]*4,"2":["one"]*4}
    rows=planning.shots(script,speech,media,orders,prefer_planned=True,motion_first=True)
    assert {row["asset_id"] for row in rows}=={"one","two"}
    assert len(rows)==8 and sum(row["frames"] for row in rows)==1080
    assert rows[0]["asset_id"]=="one" and rows[1]["asset_id"]=="two"
    starts={"one":[],"two":[]}
    for row in rows:starts[row["asset_id"]].append(row["source_start"])
    assert all(values==sorted(values) and len(values)==len(set(values)) for values in starts.values())
    only={**media,"scenes":{"1":["one"],"2":["one"]}}
    fallback=planning.shots(script,speech,only,orders,prefer_planned=True,motion_first=True)
    assert {row["asset_id"] for row in fallback}=={"one"}
    assert sum(row["frames"] for row in fallback)==1080
    deliberate=planning.shots(script,speech,media,orders,prefer_planned=True,motion_first=True,respect_choices=True)
    assert {row["asset_id"] for row in deliberate}=={"one"}

def test_repeated_still_anchor_can_use_another_related_picture_with_the_same_plan():
    script={"title":"The leader","scenes":[{"scene_id":i,"chapter":"Roots",
        "date_label":"1900","narration":"The leader governs."} for i in (1,2,3)]}
    speech={"scenes":[{"scene_id":i,"duration":4.4,"words":[]} for i in (1,2,3)]}
    media={"assets":[{"id":aid,"medium":"photo","subject":"The leader"} for aid in ("one","two")],
        "scenes":{str(i):["one","two"] for i in (1,2,3)}}
    orders={str(i):["one"] for i in (1,2,3)}
    rows=planning.shots(script,speech,media,orders,prefer_planned=True,motion_first=True)
    assert [row["asset_id"] for row in rows]==["one","two","one"]
    assert sum(row["frames"] for row in rows)==396
    assert len(media["assets"])==2
    deliberate=planning.shots(script,speech,media,orders,prefer_planned=True,motion_first=True,respect_choices=True)
    assert all(row["asset_id"]=="one" for row in deliberate)
