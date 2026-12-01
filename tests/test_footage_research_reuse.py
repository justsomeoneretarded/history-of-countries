import hashlib
import pytest
from history_of_countries import footage
from history_of_countries.core import key,save_json,read_json
from scripts import request

def test_verified_research_reuses_negative_youtube_result_without_searching_again(tmp_path,monkeypatch):
    monkeypatch.delenv("YOUTUBE_FORCE_RESEARCH",raising=False)
    script={"title":"Ethiopia","scenes":[{"scene_id":1,"narration":"The famine spread."}]}
    movie=tmp_path/"clips/camera.mp4";movie.parent.mkdir();movie.write_bytes(b"already-reviewed-camera")
    asset={"id":"clip","path":str(movie),"sha256":hashlib.sha256(movie.read_bytes()).hexdigest(),"width":720,"height":480}
    report={"script_fingerprint":key(script),"requested_urls":[],"assets":[asset],
            "scenes":{"1":["clip"]},"selection_policy":footage.VERSION,"source_review_policy":footage.REVIEW_POLICY,"excerpt_verification":[{"asset_id":"clip","passed":True}]}
    save_json(tmp_path/"footage-research.json",report)
    def provider(*args,**kwargs):raise RuntimeError("provider_called")
    monkeypatch.setattr(footage.youtube,"bounded",provider)
    assert footage.discover(script,tmp_path)==report
    assert footage.cached_research({**script,"title":"Japan"},tmp_path) is None
    assert footage.cached_research(script,tmp_path,["https://www.youtube.com/watch?v=abcdefghijk"]) is None
    monkeypatch.setenv("YOUTUBE_FORCE_RESEARCH","true")
    assert footage.cached_research(script,tmp_path) is None
    monkeypatch.delenv("YOUTUBE_FORCE_RESEARCH")
    movie.write_bytes(b"changed")
    with pytest.raises(RuntimeError,match="provider_called"):footage.discover(script,tmp_path)

@pytest.mark.parametrize("same_script",[True,False])
def test_imported_research_is_stamped_only_for_the_exact_accepted_script(tmp_path,monkeypatch,same_script):
    monkeypatch.chdir(tmp_path);monkeypatch.setenv("RESUME_ARTIFACT","countries-checkpoint")
    original={"title":"Ethiopia","scenes":[{"scene_id":1,"narration":"The famine spread."}]}
    accepted=original if same_script else {**original,"scenes":[{"scene_id":1,"narration":"A different passage."}]}
    save_json("work/input.json",{"title":"Ethiopia"})
    save_json("work/countries/script.json",accepted)
    save_json("work/footage-restore/script.json",original)
    save_json("work/footage-restore/media/footage-research.json",{"assets":[]})
    save_json("work/footage-restore/media/youtube/discovery.json",{"script_fingerprint":key(original),"requested_urls":[]})
    request.restore(media_only=True)
    report=read_json("work/countries/media/footage-research.json")
    assert (report.get("script_fingerprint")==key(original)) is same_script
