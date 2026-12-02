"""Keep playable source material when a search duration estimate is too long."""
from pathlib import Path
import json
import shutil
import pytest
from history_of_countries import youtube
from history_of_countries.core import ffmpeg,probe,read_json,PipelineError


@pytest.fixture
def movie(tmp_path):
    path=tmp_path/"original.mp4"
    ffmpeg("-f","lavfi","-i","testsrc2=size=160x90:rate=30","-t","2",
        "-an","-c:v","libx264","-preset","ultrafast",path)
    return path


def copying_client(source,calls):
    class Client:
        def __init__(self,settings):
            self.settings=settings;calls.append(settings)
        def __enter__(self):return self
        def __exit__(self,*args):return False
        def download(self,urls):
            target=Path(self.settings["outtmpl"].replace("%(ext)s","mp4"))
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source,target)
    return Client


def test_valid_short_eof_preview_is_kept_without_a_whole_source_retry(tmp_path,movie,monkeypatch):
    monkeypatch.delenv("YTDLP_FALLBACK_PROXY",raising=False)
    calls=[];target=tmp_path/"preview.mp4"
    youtube.download_excerpt({"id":"abcdefghijk","duration":210},0,210,target,
        ydl_factory=copying_client(movie,calls))
    assert len(calls)==1
    assert 1.9<float(probe(target)["format"]["duration"])<2.1
    acquired=read_json(target.with_suffix(".acquisition.json"))
    assert acquired["method"]=="range_download"
    assert acquired["requested_end"]==210
    assert 1.9<acquired["end"]<2.1


def test_a_playable_short_preview_cache_does_not_get_deleted_for_its_estimated_length(tmp_path,movie):
    target=tmp_path/"preview.mp4";shutil.copyfile(movie,target)
    class NoNetwork:
        def __init__(self,*args,**kwargs):
            raise AssertionError("A valid cached preview should be reused")
    result=youtube._download_excerpt_route({"id":"abcdefghijk","duration":210},0,210,target,
        ydl_factory=NoNetwork)
    assert result==target and float(probe(result)["format"]["duration"])>0


def test_an_empty_download_remains_unusable(tmp_path,monkeypatch):
    monkeypatch.delenv("YTDLP_FALLBACK_PROXY",raising=False)
    source=tmp_path/"empty.mp4";source.write_bytes(b"")
    with pytest.raises(PipelineError):
        youtube._download_excerpt_route({"id":"abcdefghijk","duration":210},0,210,tmp_path/"preview.mp4",
            ydl_factory=copying_client(source,[]))


def test_short_preview_reaches_one_primary_review_and_then_reuses_that_review(tmp_path,movie,monkeypatch):
    from history_of_countries.footage_review import inspect
    monkeypatch.delenv("YTDLP_FALLBACK_PROXY",raising=False)
    calls=[]
    client=copying_client(movie,calls)
    download=youtube.WindowDownloads(lambda info,a,b,target,height=1080:
        youtube.download_excerpt(info,a,b,target,height=height,ydl_factory=client))
    class API:
        calls=0
        def request(self,*args,**kwargs):
            self.calls+=1
            return {"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":json.dumps({
                "segments":[{"scene_id":"1","start":0,"end":210,
                    "observed":"Related source pictures","relation":"related_context"}]})}]}}]}
    api=API()
    info={"id":"abcdefghijk","title":"Related source","duration":210,"duration_is_estimated":True}
    scenes=[{"scene_id":1,"narration":"The army advances.","date_label":"1896","asset_search_term":"troops"}]
    first=inspect(api,info,scenes,tmp_path/"reviews",download)
    second=inspect(api,info,scenes,tmp_path/"reviews",download)
    assert api.calls==1 and len(calls)==1
    assert first["mode"]=="Gemini_downloaded_source_video"
    assert first["inspected_windows"][0][1]==pytest.approx(2,abs=.1)
    assert first["segments"][0]["end"]==pytest.approx(2,abs=.1)
    assert second["segments"]==first["segments"]
