"""Broader archive queries and clip reuse without more source inspections."""
import hashlib
from history_of_countries import open_footage,footage,planning,media
from history_of_countries.core import key,save_json,ffmpeg
from history_of_countries.footage_review import REVIEW_POLICY

def script():
    return {"title":"Battle of a river crossing","scenes":[{"scene_id":1,"chapter":"Hook","date_label":"1914",
        "location":"Belgium and France","narration":"The Belgian army advances toward the river.",
        "asset_search_term":"Belgian army soldiers river crossing campaign 1914 documentary footage"}]}

def test_archive_search_uses_short_related_phrases_and_existing_gemini_queries(tmp_path):
    root=tmp_path/"media";directory=root/"open-footage/archive"
    save_json(root/"youtube/query-plan.json",{"queries":[{"scene_id":"1","query":"Belgian cavalry newsreel 1914"}]})
    queries=open_footage.archive_search_queries(script(),directory)
    assert any('collection:universal_newsreels' in query and '"Belgium"' in query for query in queries)
    assert any('"France"' in query for query in queries)
    assert any('"Belgian army"' in query for query in queries)
    assert any('"Belgian cavalry"' in query for query in queries)
    assert all("1914" not in query for query in queries)
    assert not any('"Belgian" AND "army" AND "soldiers" AND "river"' in query for query in queries)

def test_archive_expansion_can_bypass_only_the_combined_cache(tmp_path,monkeypatch):
    movie=tmp_path/"clip.mp4";movie.write_bytes(b"approved")
    story=script();urls=[]
    report={"script_fingerprint":key(story),"requested_urls":urls,"selection_policy":footage.VERSION,
        "source_review_policy":REVIEW_POLICY,"assets":[{"id":"clip","path":str(movie),"sha256":hashlib.sha256(movie.read_bytes()).hexdigest()}]}
    save_json(tmp_path/"footage-research.json",report)
    monkeypatch.delenv("YOUTUBE_FORCE_RESEARCH",raising=False);monkeypatch.delenv("OPEN_FOOTAGE_ALWAYS_RESEARCH",raising=False)
    assert footage.cached_research(story,tmp_path)==report
    monkeypatch.setenv("OPEN_FOOTAGE_ALWAYS_RESEARCH","true")
    assert footage.cached_research(story,tmp_path) is None
    assert "YOUTUBE_FORCE_RESEARCH" not in __import__("os").environ

def test_explicit_retention_skips_an_already_reviewed_source_even_when_guidance_changed(tmp_path,monkeypatch):
    story=script();monkeypatch.setenv("RETAIN_REVIEWED_MEDIA","true")
    previous={"source_id":"archive-known","review_policy":REVIEW_POLICY,"guidance_version":"older",
        "segments":[{"scene_id":"1","start":0,"end":2,"observed":"Soldiers marching"}]}
    save_json(tmp_path/"discovery.json",{"script_fingerprint":key(story),"fingerprint":"older","assets":[],
        "scenes":{},"provider_status":[],"inspection_reports":[previous]})
    info={"id":"archive-known","provider":"Internet Archive","title":"Soldiers marching","source_duration_hint":1000,
        "guided_review_version":"newer","download_url":"https://example.invalid/source.mp4","source_extension":".mp4"}
    monkeypatch.setattr(open_footage,"archive_seeds",lambda *args:{})
    monkeypatch.setattr(open_footage,"archive_candidates",lambda *args,**kwargs:[info])
    monkeypatch.setattr(open_footage,"commons_candidates",lambda *args:[])
    monkeypatch.setattr(open_footage,"context",lambda *args:{"period_conflict":False,"subject_terms":["soldiers"],"contextual_eligible":True,"score":5})
    def forbidden(*args,**kwargs):raise AssertionError("Existing first source observations must be retained")
    monkeypatch.setattr(open_footage,"stream_file",forbidden)
    result=open_footage.discover(object(),story,tmp_path,max_reviews=2)
    assert result["summary"]["video_reviews"]==0 and result["inspection_reports"]==[previous]

def test_legacy_archive_clip_duration_reaches_the_planner_without_an_editorial_review(tmp_path,monkeypatch):
    movie=tmp_path/"legacy.mp4"
    ffmpeg("-f","lavfi","-i","color=c=blue:s=160x90:r=30","-t","2","-an","-c:v","libx264",movie)
    catalogue={"assets":[{"id":"legacy","medium":"archival_video","path":str(movie),"subject":"Soldiers"}],
        "scenes":{"1":["legacy"]},"provider_status":[]}
    monkeypatch.setattr(media,"catalog",lambda *args,**kwargs:catalogue)
    result=media.build(script(),tmp_path,fetch=False)
    asset=next(asset for asset in result["assets"] if asset["id"]=="legacy")
    assert 1.9<=asset["duration_seconds"]<=2.1
    assert planning.compact_media(asset)["duration_seconds"]==asset["duration_seconds"]
