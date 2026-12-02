"""Keep playable source material when a search duration estimate is too long."""
from pathlib import Path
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
