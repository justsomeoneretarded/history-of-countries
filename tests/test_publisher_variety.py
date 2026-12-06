"""Publisher diversity is a preference; fresh source observations advance research."""
from history_of_countries import footage_search as search,footage_triage as triage,youtube
from history_of_countries.core import key

def script():
    return {"title":"Marova","scenes":[{"scene_id":1,"narration":"Marova troops march.",
            "location":"Marova","asset_search_term":"Marova troops","date_label":"1932"}]}

def sources():
    return [{"id":str(i),"title":"Marova troops newsreel","query_scene_ids":["1"],
             "channel_id":"publisher-a" if i<5 else "publisher-b","uploader":"Archive "+str(i//5)}
            for i in range(6)]

def test_equally_related_first_reviews_span_publishers_without_banning_repeats():
    rows=search.fair_shortlist(sources(),script(),6)
    assert len({row["channel_id"] for row in rows[:2]})==2
    assert {row["id"] for row in rows}=={str(i) for i in range(6)}
    assert len(search.fair_shortlist(sources()[:5],script(),5))==5

def test_triage_sees_publishers_and_keeps_broader_metadata_options(tmp_path):
    class API:
        def text(self,instruction,payload,schema,**kwargs):
            assert all("uploader" in row and "channel_id" in row for row in payload["sources"])
            return {"candidates":[{"source_id":"0","scene_ids":["1"],"reason":"Useful camera material"}]}
    rows,note=triage.shortlist(API(),sources(),script(),tmp_path,4)
    assert len(rows)==4 and "0" in {row["id"] for row in rows}
    assert len({row["channel_id"] for row in rows[:2]})==2
    assert triage.shortlist(API(),sources(),script(),tmp_path,4)[0]==rows

def test_query_planner_changes_do_not_discard_completed_source_observations():
    metadata=[{"id":"done"},{"id":"failed"},{"id":"fresh"}]
    previous={"version":"an-old-query-version","script_fingerprint":key(script()),
              "source_review_policy":youtube.REVIEW_POLICY,
              "inspection_reports":[{"source_id":"done","segments":[]}],
              "provider_status":[{"video_id":"failed","status":"unavailable","stage":"video_inspection"}]}
    fresh,retry,reviewed=youtube.research_queue(metadata,previous,script())
    assert [row["id"] for row in fresh]==["fresh"]
    assert [row["id"] for row in retry]==["failed"] and reviewed=={"done"}

def test_semantic_triage_adds_valid_passages_without_erasing_query_associations(tmp_path):
    story=script();story["scenes"].append({**story["scenes"][0],"scene_id":2})
    class API:
        def text(self,*args,**kwargs):
            return {"candidates":[{"source_id":"0","scene_ids":["2"],"reason":"Useful for this additional passage"}]}
    rows,note=triage.shortlist(API(),sources(),story,tmp_path,4)
    assert set(next(row for row in rows if row["id"]=="0")["query_scene_ids"])=={"1","2"}
