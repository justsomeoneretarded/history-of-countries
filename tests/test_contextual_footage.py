"""Subject-led broadening, honest different-year context, and scene fairness."""
from history_of_countries import footage_search as search,footage_review as review

def scene(ident=1,**extra):
    return {"scene_id":ident,"chapter":"Aftermath","location":"Ethiopia","date_label":"1984",
            "asset_search_term":"Ethiopian famine countryside 1984",
            "narration":"The famine left families hungry. Food relief became a matter of survival.",**extra}

def segment(**extra):
    return {"scene_id":"1","start":5,"end":15,"presentation":"contextual_broll",
            "observed":"People receive sacks of food at a relief distribution in Ethiopia.",
            "anchor_id":"1:1","confidence":.9,"real_moving_footage":True,"clean_frame":True,
            "camera_origin":"recorded_camera","historical_period_supported":False,
            "period_evidence":"Source identifies a different Ethiopian famine, filmed in 1973.",
            "context_category":"related_event",
            "context_relation":"Another Ethiopian famine illustrates hunger and relief, without claiming this is the 1984 event.",
            **extra}

def test_short_subject_queries_include_dates_aliases_and_separate_rulers():
    queries=search.subject_queries(scene(),"The Entire History of Ethiopia")
    assert queries[:3]==["Ethiopia famine","Ethiopia famine 1984","Ethiopia famine footage"]
    assert "Ethiopia famine 1973" in queries
    rulers=scene(asset_search_term="Tewodros II Yohannes IV Ethiopia",narration="Two emperors tried to unite the country.")
    queries=search.subject_queries(rulers,"Ethiopia")
    assert "Tewodros II" in queries and "Yohannes IV" in queries
    assert "Theodore II Ethiopia" in queries and "Magdala Tewodros" in queries
    war=scene(asset_search_term="1935 Italian invasion Ethiopia aircraft mustard gas",narration="The Italian army invaded Ethiopia.")
    queries=search.subject_queries(war,"Ethiopia")
    assert "Ethiopia Italy war 1935" in queries and "Italian army Ethiopia" in queries

def test_different_year_famine_can_be_context_but_never_exact_event_evidence():
    info={"id":"source","title":"Ethiopia famine 1973 archive","duration":120,"documentary_title":"Ethiopia"}
    match=search.context(info,scene(),"Ethiopia")
    assert match["period_conflict"] and match["contextual_eligible"]
    accepted=review.validate_segments({"source_kind":"camera","segments":[segment()]},info,[scene()],[(0,60)])
    assert accepted["segments"][0]["presentation"]=="contextual_broll"
    claim=segment(presentation="period_event",historical_period_supported=True)
    assert not review.validate_segments({"source_kind":"camera","segments":[claim]},info,[scene()],[(0,60)])["segments"]

def test_context_requires_real_subject_geography_and_spoken_relationship():
    info={"id":"source","title":"Ethiopia famine 1973 archive","duration":120,"documentary_title":"Ethiopia"}
    for changes in ({"context_relation":""},{"clean_frame":False},{"camera_origin":"synthetic"},
                    {"context_category":"geography"}):
        report=review.validate_segments({"source_kind":"camera","segments":[segment(**changes)]},info,[scene()],[(0,60)])
        assert not report["segments"]
    foreign={**info,"title":"French famine archive"}
    assert not review.validate_segments({"source_kind":"camera","segments":[segment()]},foreign,[scene()],[(0,60)])["segments"]
    scenic={**info,"title":"Ethiopian highlands drone"}
    assert not review.validate_segments({"source_kind":"camera","segments":[segment(observed="Mountain ridges and green valleys in Ethiopia.")]},
                                       scenic,[scene()],[(0,60)])["segments"]

def test_general_landscape_is_a_late_search_resort_and_all_scenes_get_many_queries(tmp_path):
    script={"title":"Ethiopia","scenes":[scene(1),scene(2,asset_search_term="Tewodros II Yohannes IV Ethiopia",
        narration="Emperor Tewodros and Yohannes fought to keep power.",date_label="1868"),
        scene(3,asset_search_term="1935 Italian invasion Ethiopia aircraft mustard gas",
              narration="The Italian army invaded.",date_label="1935")]}
    queries,note=search.plan_queries(None,script,tmp_path,search.Limits(max_queries=90))
    assert len(queries)==90
    first_scenic=next(i for i,q in enumerate(queries) if q["search_tier"]=="last_resort")
    assert first_scenic>=90-90//8
    assert all(sum(q["scene_id"]==str(i) for q in queries[:first_scenic])>=12 for i in (1,2,3))
    assert note["last_resort_queries"]<=90//8

def test_identified_historical_actor_can_illustrate_a_biography_from_a_different_year():
    passage=scene(location="Ethiopia",date_label="1941",asset_search_term="Haile Selassie return",
                  narration="Haile Selassie returns, and the monarchy is restored.")
    info={"id":"source","title":"Haile Selassie interview 1954","duration":120,"documentary_title":"Ethiopia"}
    row=segment(context_category="historical_actor",anchor_id="1:1",
        observed="The source-identified historical leader sits speaking and looking at papers.",
        context_relation="A neutral later camera portrait illustrates Haile Selassie's leadership, not the exact 1941 return.",
        period_evidence="The source identifies this as a 1954 interview.")
    result=review.validate_segments({"source_kind":"talking_head","segments":[row]},info,[passage],[(0,60)])
    assert result["segments"] and result["segments"][0]["presentation"]=="contextual_broll"
    row["presentation"]="period_event";row["historical_period_supported"]=True
    assert not review.validate_segments({"source_kind":"camera","segments":[row]},info,[passage],[(0,60)])["segments"]
