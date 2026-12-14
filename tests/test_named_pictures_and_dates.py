"""Pictures should show what the narration names; dates should not misdate footage."""
from history_of_countries import planning
from history_of_countries.footage_policy import cue_names, names_match, date_label_fits


def inputs(narration="Then Menelik waits at Entoto. Menelik signs the treaty."):
    script = {"title": "Menelik", "scenes": [{"scene_id": 1, "chapter": "Catalyst", "date_label": "1889",
                                               "narration": narration}]}
    speech = {"scenes": [{"scene_id": 1, "duration": 13.2}]}
    catalog = {"assets": [
        {"id": "portrait", "medium": "photo", "subject": "Menelik II portrait"},
        {"id": "scenery", "medium": "video", "subject": "Highland village market crowd", "duration_seconds": 30,
         "inspection": {"relation": "related_context", "relevance_score": 60}},
    ], "scenes": {"1": ["portrait", "scenery"]}}
    return script, speech, catalog


def test_spoken_names_skip_sentence_openers():
    assert cue_names("Then Menelik waits. The army of Italy advances.") == {"menelik", "italy"}
    assert cue_names("Haile Selassie returned.") == {"haile", "selassie"}
    assert cue_names("") == set()


def test_name_match_reads_what_the_picture_shows():
    assert names_match({"subject": "Menelik II portrait"}, {"menelik"})
    assert not names_match({"subject": "Highland village market"}, {"menelik"})
    assert not names_match({"subject": "Menelik II portrait"}, set())


def test_named_subject_still_is_not_swapped_for_unrelated_footage():
    script, speech, catalog = inputs()
    rows = planning.shots(script, speech, catalog, {"1": ["portrait"] * 3}, motion_first=True)
    assert rows and all(row["asset_id"] == "portrait" for row in rows)


def test_unnamed_passages_still_prefer_footage():
    script, speech, catalog = inputs("The army waits in the highlands. The market reopens.")
    rows = planning.shots(script, speech, catalog, {"1": ["portrait"] * 3}, motion_first=True)
    assert "scenery" in {row["asset_id"] for row in rows}


def test_footage_showing_the_name_wins_within_its_tier():
    script, speech, catalog = inputs()
    catalog["assets"].append({"id": "named", "medium": "video", "subject": "Menelik with his court",
                              "duration_seconds": 30, "inspection": {"relation": "related_context", "relevance_score": 40}})
    catalog["scenes"]["1"].append("named")
    rows = planning.shots(script, speech, catalog, {"1": ["named"] * 3}, motion_first=True)
    assert "scenery" not in {row["asset_id"] for row in rows}


def test_date_label_only_over_pictures_that_belong_to_the_date():
    scene = {"scene_id": 1, "date_label": "1889", "narration": "The treaty is signed."}
    assert date_label_fits({"medium": "photo", "subject": "anything"}, scene)
    exact = {"medium": "video", "subject": "Treaty signing", "inspection": {"relation": "exact_event", "scene_id": 1}}
    assert date_label_fits(exact, scene)
    broad = {"medium": "video", "subject": "Addis Ababa street 1960s", "inspection": {"relation": "related_context"}}
    assert not date_label_fits(broad, scene)
    dated = {"medium": "video", "subject": "Court ceremony", "inspection": {"relation": "related_context",
                                                                             "period_evidence": "Filmed in 1889"}}
    assert date_label_fits(dated, scene)
    assert date_label_fits(broad, {**scene, "date_label": ""})


def test_editor_blanks_the_date_over_broad_context_footage():
    script, speech, catalog = inputs("The army waits in the highlands. The market reopens.")
    rows = planning.shots(script, speech, catalog, {"1": ["portrait"] * 3}, motion_first=True)
    for row in rows:
        assert row["year_label"] == ("1889" if row["asset_id"] == "portrait" else "")
