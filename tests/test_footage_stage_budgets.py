from dataclasses import replace
from history_of_countries import youtube,footage_search as search

def test_metadata_budget_leaves_time_for_actual_video_inspection(tmp_path,monkeypatch):
    now=[0.]
    monkeypatch.delenv("GEMINI_API_KEY",raising=False);monkeypatch.delenv("GEMINI_API",raising=False)
    monkeypatch.setattr(youtube.time,"monotonic",lambda:now[0])
    monkeypatch.setattr(youtube,"check_access",lambda *args:{"status":"available","route":"direct"})
    monkeypatch.setattr(youtube.download_access,"routes",lambda:["direct"])
    class Source:
        def __init__(self,settings):pass
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def extract_info(self,url,download=False):
            if "/results?" in url:
                return {"entries":[{"id":f"video{i:06d}","title":"Ethiopian troops 1941 raw footage"} for i in range(8)]}
            now[0]+=6
            return {"id":url.split("v=")[-1],"title":"Ethiopian troops 1941 raw footage","description":"Ethiopian soldiers",
                    "license":"Creative Commons Attribution license","duration":60,"formats":[{"url":"https://example.test/movie"}]}
    watched=[]
    def inspect(api,info,scenes,directory,download):
        watched.append(info["id"])
        return {"source_id":info["id"],"source_kind":"camera","segments":[],"mode":"fixture"}
    script={"title":"Ethiopia","scenes":[{"scene_id":1,"chapter":"Turning Point","date_label":"1941","location":"Ethiopia",
        "asset_search_term":"Ethiopian troops 1941","narration":"Ethiopian troops advance."}]}
    limits=replace(search.Limits(),max_queries=1,metadata_limit=8,metadata_seconds=10,total_seconds=100,review_limit=2,workers=1)
    result=youtube.discover(script,tmp_path,ydl_factory=Source,reviewer=inspect,limits=limits)
    assert result["summary"]["metadata_inspected"]==8
    assert not result["summary"].get("metadata_stopped_for_review_reserve",False)
    assert len(watched)==2 and result["summary"]["video_reviews_completed"]==2
