"""Realistic cross-topic queries without suffix padding or subject-specific rules."""
from history_of_countries import footage_queries as q,footage_search as search

def script():
    return {"title":"The History of Marova","scenes":[
        {"scene_id":1,"narration":"Commander Selvik takes power in Marova.","date_label":"1917",
         "location":"Marova","asset_search_term":"Commander Selvik political struggle in Marova and the northern provinces"},
        {"scene_id":2,"narration":"Workers strike in Port Ilen.","date_label":"1932",
         "location":"Port Ilen","asset_search_term":"Port Ilen strike"}]}

def test_semantic_duplicates_and_long_script_phrases_do_not_consume_searches():
    assert q.signature("Marova army footage")==q.signature("army Marova archive")
    assert q.clean_query("Marova famine footage footage")=="Marova famine"
    assert q.clean_query("one two three four five six seven eight") is None
    assert q.clean_query("Marova portraits")=="Marova"
    assert q.clean_query("x") is None

def test_model_aliases_and_related_activity_are_used_early_without_padding(tmp_path):
    class API:
        calls=0
        def text(self,instruction,payload,schema,**kwargs):
            self.calls+=1
            assert "2-5 words" in instruction and "original-language" in instruction
            return {"canonical_subject":"Marova","topic_aliases":["Marovija"],
                "scenes":[{"scene_id":"1","queries":["Selvik speech","Marova army footage","army Marova archive"],
                           "aliases":["Selvich"],"related_queries":["Marova soldiers marching","Marova workers"]},
                          {"scene_id":"2","queries":["Port Ilen strike"],"aliases":["Ilen harbour"],
                           "related_queries":["Marova factory workers"]}]}
    api=API()
    rows,note=q.build_plan(api,script(),tmp_path,search.Limits())
    terms=[row["query"] for row in rows]
    assert {"Selvik speech","Selvich","Marovija","Marova soldiers marching","Marova factory workers"}<=set(terms)
    assert terms.index("Selvik speech")<terms.index("Commander Selvik")
    assert len(rows)<search.Limits().max_queries
    assert len({q.signature(term) for term in terms})==len(terms)
    assert all(len(term.split())<=7 for term in terms)
    assert note["scene_aliases"]["1"]==["Selvich"]
    assert "1" in next(row for row in rows if row["query"]=="Marova army")["scene_ids"]
    scenic=[i for i,row in enumerate(rows) if row["search_tier"]=="last_resort"]
    assert scenic and all(row["search_tier"]=="last_resort" for row in rows[min(scenic):])
    assert q.build_plan(api,script(),tmp_path,search.Limits())[0]==rows and api.calls==1

def test_missing_model_still_searches_short_people_places_and_dates(tmp_path):
    rows,note=q.build_plan(None,script(),tmp_path,search.Limits())
    terms={row["query"] for row in rows}
    assert {"Commander Selvik","Marova","Port Ilen strike"}<=terms
    assert not any("struggle in" in term for term in terms)
    assert note["model_expanded_scenes"]==0

def test_malformed_alias_fields_cannot_create_single_character_queries(tmp_path):
    class API:
        def text(self,*args,**kwargs):return {"topic_aliases":"bad","scenes":[]}
    rows,note=q.build_plan(API(),script(),tmp_path,search.Limits())
    assert note["topic_aliases"]==[] and all(len(row["query"])>=2 for row in rows)


def test_model_generated_scenery_is_deferred_even_when_misfiled_as_a_subject(tmp_path):
    class API:
        def text(self,instruction,payload,schema,**kwargs):
            assert "predates camera recording" in instruction
            assert "scenery_queries" in instruction
            return {"scenes":[
                {"scene_id":"1","queries":["Marova landscape","Selvik speech"],
                 "related_queries":["Marova army","Marova city tour"],"scenery_queries":["Marova hills"]},
                {"scene_id":"2","queries":["Port Ilen workers"]}]}
    rows,note=q.build_plan(API(),script(),tmp_path,search.Limits())
    terms=[row["query"] for row in rows]
    for term in ("Marova landscape","Marova city tour","Marova hills"):
        row=next(row for row in rows if row["query"]==term)
        assert row["search_tier"]=="last_resort"
        assert terms.index(term)>terms.index("Marova army")
        assert terms.index(term)>terms.index("Port Ilen workers")
    assert len({q.signature(term) for term in terms})==len(terms)


def test_period_relaxation_finds_broader_activity_without_duplicating_century_and_year(tmp_path):
    assert q.clean_query("Marova soldiers 19th century 1882")=="Marova soldiers 1882"
    assert q.period_free_query("Marova soldiers 19th century")=="Marova soldiers"
    assert q.period_free_query("Marova famine 1932")=="Marova famine"
    class API:
        def text(self,*args,**kwargs):
            return {"scenes":[{"scene_id":"1","queries":["Marova soldiers 19th century 1917"],
                "related_queries":["Marova farms 1930s"]},
                {"scene_id":"2","queries":["Port Ilen workers 1932"]}]}
    rows,note=q.build_plan(API(),script(),tmp_path,search.Limits())
    terms=[row["query"] for row in rows]
    assert {"Marova soldiers 1917","Marova soldiers","Marova farms","Port Ilen workers"}<=set(terms)
    assert not any("century 1917" in term for term in terms)
    first_scenery=next(i for i,row in enumerate(rows) if row["search_tier"]=="last_resort")
    assert terms.index("Marova soldiers")<first_scenery
    assert len({q.signature(term) for term in terms})==len(terms)
