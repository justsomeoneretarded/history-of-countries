import pytest
import hashlib
from history_of_countries import youtube,open_footage
from history_of_countries.core import key,save_json
from history_of_countries.footage_review import REVIEW_POLICY

def test_next_pass_advances_past_seen_sources_but_keeps_unacquired_promising_retries():
    script={"title":"Ethiopia","scenes":[]}
    sources=[{"id":name} for name in ("new","empty","download_failed","acquired")]
    previous={"version":youtube.VERSION,"source_review_policy":REVIEW_POLICY,"script_fingerprint":key(script),
        "inspection_reports":[{"source_id":"empty","segments":[]},{"source_id":"download_failed","segments":[{}]},
                              {"source_id":"acquired","segments":[{}]}],
        "assets":[{"source_url":"https://www.youtube.com/watch?v=abcdefghijk"}]}
    # Use a real source ID for the acquired candidate.
    sources[-1]["id"]="abcdefghijk";previous["inspection_reports"][-1]["source_id"]="abcdefghijk"
    fresh,retry,seen=youtube.research_queue(sources,previous,script)
    assert [item["id"] for item in fresh]==["new"]
    assert [item["id"] for item in retry]==["download_failed"]
    assert len(seen)==3
    assert youtube.research_queue(sources,previous,{**script,"title":"Japan"})[0]==sources

@pytest.mark.parametrize("has_clip",[False,True])
def test_forced_archive_research_advances_after_a_completed_cached_batch(tmp_path,monkeypatch,has_clip):
    script={"title":"Ethiopia","scenes":[{"scene_id":1,"chapter":"Roots","narration":"Lalibela churches remain.",
        "asset_search_term":"Lalibela churches","location":"Lalibela","date_label":"12th Century"}]}
    monkeypatch.delenv("YOUTUBE_FORCE_RESEARCH",raising=False);monkeypatch.delenv("OPEN_FOOTAGE_SOURCE_IDS",raising=False)
    monkeypatch.setattr(open_footage,"archive_candidates",lambda *args:[])
    monkeypatch.setattr(open_footage,"commons_candidates",lambda *args:[])
    cached=open_footage.discover(object(),script,tmp_path)
    movie=tmp_path/"accepted.mp4";movie.write_bytes(b"previously-reviewed-camera")
    cached.update({"assets":[{"id":"accepted","path":str(movie),"sha256":hashlib.sha256(movie.read_bytes()).hexdigest(),"duration_seconds":5}] if has_clip else [],
                   "scenes":{"1":["accepted"]},"inspection_reports":[{"source_id":"old","review_policy":REVIEW_POLICY,"segments":[]}]})
    save_json(tmp_path/"discovery.json",cached)
    candidates=[{"id":name,"title":"Lalibela churches","provider":"Internet Archive",
                 "download_url":"https://example.test/"+name,"source_extension":".mp4"} for name in ("old","new")]
    monkeypatch.setattr(open_footage,"archive_candidates",lambda *args:candidates)
    calls=[]
    def download(session,url,target):
        calls.append(url)
        raise open_footage.PipelineError("fixture source unavailable")
    monkeypatch.setattr(open_footage,"stream_file",download)
    monkeypatch.setenv("YOUTUBE_FORCE_RESEARCH","true")
    result=open_footage.discover(object(),script,tmp_path)
    assert calls==["https://example.test/new"]
    assert [row["id"] for row in result["assets"]]==(["accepted"] if has_clip else [])
