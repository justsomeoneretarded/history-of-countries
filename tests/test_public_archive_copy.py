import pytest
from history_of_countries import open_footage,youtube
from history_of_countries.core import PipelineError,ffmpeg,probe,read_json

def test_failed_youtube_transport_can_acquire_an_explicitly_licensed_public_copy(tmp_path,monkeypatch):
    source=tmp_path/"source.mp4"
    ffmpeg("-f","lavfi","-i","testsrc2=size=640x360:rate=10","-t","6","-an","-c:v","libx264","-pix_fmt","yuv420p",source)
    metadata={"metadata":{"title":"Historical camera work","creator":"Original filmmaker","licenseurl":"https://creativecommons.org/licenses/by/4.0/"},
              "files":[{"name":"copy.mp4","size":"100000","width":"640","height":"360","length":"6"}]}
    monkeypatch.setattr(open_footage,"fetch_json",lambda *args:metadata)
    monkeypatch.setattr(open_footage,"stream_file",lambda *args,**kwargs:source)
    monkeypatch.setattr(youtube.download_access,"routes",lambda:["direct","fallback"])
    def unavailable(*args,**kwargs):raise PipelineError("Public player requires authentication")
    monkeypatch.setattr(youtube,"_download_excerpt_route",unavailable)
    target=tmp_path/"clips/shot.mp4"
    result=youtube.download_excerpt({"id":"abcdefghijk","license":"Creative Commons Attribution license (reuse allowed)"},1,4,target)
    assert result==target and abs(float(probe(result)["format"]["duration"])-3)<.1
    acquisition=read_json(target.with_suffix(".acquisition.json"))
    assert acquisition["method"]=="public_archive_copy_then_local_cut"
    assert acquisition["mirror"]["source_url"]=="https://archive.org/details/youtube-abcdefghijk"
    assert acquisition["mirror"]["creator"]=="Original filmmaker"
    assert acquisition["mirror"]["license"]=="CC BY 4.0"

def test_unlicensed_public_copy_cannot_be_used(tmp_path,monkeypatch):
    monkeypatch.setattr(open_footage,"fetch_json",lambda *args:{"metadata":{"title":"A public item"},"files":[]})
    def no_download(*args,**kwargs):raise AssertionError("Missing rights must stop before the movie download")
    monkeypatch.setattr(open_footage,"stream_file",no_download)
    with pytest.raises(PipelineError,match="no explicit reusable rights"):
        open_footage.youtube_archive_excerpt({"id":"abcdefghijk"},0,3,tmp_path/"shot.mp4")
