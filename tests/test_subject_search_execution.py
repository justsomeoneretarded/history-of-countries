from dataclasses import replace
from history_of_countries import youtube,footage_search as search,footage

def test_failed_player_preflight_does_not_cancel_public_search(tmp_path,monkeypatch):
    monkeypatch.setattr(youtube,"check_access",lambda *args:{"status":"authentication_required","route":None})
    monkeypatch.setattr(youtube.download_access,"routes",lambda:["direct"])
    monkeypatch.delenv("GEMINI_API_KEY",raising=False);monkeypatch.delenv("GEMINI_API",raising=False)
    calls=[]
    class PublicSearch:
        def __init__(self,settings):pass
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def extract_info(self,url,download=False):
            calls.append(url)
            assert "/results?" in url
            return {"entries":[]}
    script={"title":"Ethiopia","scenes":[{"scene_id":1,"narration":"Famine spread.","asset_search_term":"Ethiopia famine","date_label":"1984","location":"Ethiopia"}]}
    report=youtube.discover(script,tmp_path,ydl_factory=PublicSearch,
        limits=replace(search.Limits(),max_queries=3,workers=1),api=None)
    assert len(calls)==3 and report["summary"]["attempted_queries"]==3
    assert report["summary"]["preflight_status"]=="authentication_required"
    assert not report["assets"]

def test_duplicate_queries_are_assigned_to_all_relevant_scenes(tmp_path):
    scene={"chapter":"Roots","narration":"The Ethiopian famine spread.","asset_search_term":"Ethiopia famine","date_label":"1984","location":"Ethiopia"}
    script={"title":"Ethiopia","scenes":[{**scene,"scene_id":1},{**scene,"scene_id":2}]}
    queries,note=search.plan_queries(None,script,tmp_path,search.Limits(max_queries=20))
    assert all(row["scene_ids"]==["1","2"] for row in queries)
    assert note["scene_query_counts"]=={"1":len(queries),"2":len(queries)}

def test_overlapping_original_source_intervals_are_not_fresh_footage():
    base={"source_url":"https://example.test/film","source_start_seconds":10,"source_end_seconds":20}
    records=[{**base,"id":"first"},{**base,"id":"duplicate","source_start_seconds":12,"source_end_seconds":18},
             {**base,"id":"next","source_start_seconds":20,"source_end_seconds":25}]
    assert [a["id"] for a in footage.unique_excerpts(records)]==["first","next"]
