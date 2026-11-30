"""A passage gap must not discard usable acquired footage."""
import hashlib
import pytest
from PIL import Image
from history_of_countries import media,planning,footage_policy,youtube
from history_of_countries.core import ffmpeg
from history_of_countries.media_api import json_text

def scene(ident):
    return {"scene_id":ident,"chapter":"Roots","narration":"The investor makes another decision.",
        "date_label":"2016","asset_search_term":"A company discussed in this biography"}

def test_acquired_footage_can_fill_another_passage_without_new_inspection(tmp_path):
    movie=tmp_path/"camera.mp4"
    ffmpeg("-f","lavfi","-i","testsrc2=size=320x180:rate=30","-t","3","-an","-c:v","libx264","-pix_fmt","yuv420p",movie)
    clip={"id":"camera","path":str(movie),"subject":"The biographical subject speaking on camera",
        "title":"Subject interview","medium":"video","duration_seconds":3,
        "source_url":"https://example.test/interview","sha256":hashlib.sha256(movie.read_bytes()).hexdigest(),
        "inspection":{"scene_id":"1","relation":"same_subject"}}
    script={"title":"Subject biography","scenes":[scene(1),scene(17)]}
    pool=media.share_context(script,{"assets":[clip],"scenes":{"1":["camera"],"17":[]},"provider_status":[]},tmp_path)
    assert "camera" in pool["scenes"]["17"]
    photos=[asset for asset in pool["assets"] if asset["medium"]!="video"]
    assert len(photos)==1 and photos[0]["derived_from_video"]=="camera"
    with Image.open(photos[0]["path"]) as image:assert image.size==(320,180)
    speech={"scenes":[{"scene_id":1,"duration":2},{"scene_id":17,"duration":6}]}
    shots=planning.shots(script,speech,pool,{"1":["camera"],"17":["camera"]})
    assert sum(shot["frames"] for shot in shots)==240
    assert any(shot["scene_id"]==17 and shot["asset_id"]==photos[0]["id"] for shot in shots)
    assert pool["routing"]["original_assignments"]["17"]==[]

def test_empty_pool_does_not_invent_a_picture(tmp_path):
    pool=media.share_context({"title":"Any topic","scenes":[scene(1)]},{"assets":[],"scenes":{}},tmp_path)
    assert pool["assets"]==[] and pool["scenes"]["1"]==[]

def test_subject_interview_ranks_before_name_collisions_and_static_podcasts():
    context={**scene(17),"_topic_title":"Bill Ackman"}
    options=[
      {"id":"park","subject":"Pershing Square park in Los Angeles","medium":"photo"},
      {"id":"podcast","subject":"Static Bill Ackman audio podcast screen with a waveform","medium":"video"},
      {"id":"interview","subject":"Bill Ackman speaking at an interview","medium":"video",
       "inspection":{"scene_id":"1","relation":"same_subject"}}]
    ranked=footage_policy.ranked_clips(options,context)
    assert ranked[0]["id"]=="interview" and {a["id"] for a in ranked}=={"park","podcast","interview"}

def test_complete_json_fences_work_without_repairing_truncated_json():
    import json
    fence=chr(96)*3
    assert json.loads(json_text(fence+'json\n{"scenes": []}\n'+fence,"gemini-3.5-flash-lite"))=={"scenes":[]}
    with pytest.raises(ValueError):json.loads(json_text(fence+'json\n{"scenes": [\n'+fence,"gemini-3.5-flash-lite"))

def test_plugin_initialization_precedes_parallel_searches(tmp_path,monkeypatch):
    from dataclasses import replace
    import yt_dlp
    from history_of_countries.footage_search import Limits
    calls=[]
    class Source:
        def __init__(self,settings):calls.append("constructor")
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def extract_info(self,url,download=False):
            calls.append("search")
            assert "/results?" in url
            return {"entries":[]}
    monkeypatch.setattr(yt_dlp,"YoutubeDL",Source)
    monkeypatch.delenv("GEMINI_API",raising=False);monkeypatch.delenv("GEMINI_API_KEY",raising=False)
    youtube.discover({"title":"Any biography","scenes":[scene(1)]},tmp_path,
        limits=replace(Limits(),max_queries=2,workers=2))
    assert calls[0]=="constructor" and calls.count("search")==2
