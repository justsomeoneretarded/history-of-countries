"""Restore real topic pictures and source bytes without trusting old guessed labels."""
import hashlib,json
from pathlib import Path
import pytest
from PIL import Image
from history_of_countries import media,youtube,footage_review
from history_of_countries.core import ffmpeg,duration

def test_saved_youtube_bytes_receive_one_primary_picture_review_without_redownloading(tmp_path):
    clips=tmp_path/"clips";clips.mkdir()
    source=clips/"youtube-abcdefghijk-100000-104000.mp4"
    ffmpeg("-f","lavfi","-i","testsrc2=size=320x180:rate=15","-t","4","-an",
        "-c:v","libx264","-pix_fmt","yuv420p",source)
    recovered=youtube.cached_source_windows(tmp_path)
    assert recovered["abcdefghijk"][0]["start"]==100
    class API:
        calls=0
        def request(self,model,endpoint,body,kind):
            self.calls+=1
            parts=body["contents"][0]["parts"]
            assert not any("fileData" in p for p in parts)
            assert any(p.get("inlineData",{}).get("mimeType")=="video/mp4" for p in parts)
            return {"candidates":[{"content":{"parts":[{"text":json.dumps({"segments":[{
                "scene_id":"1","start":1,"end":2,"timebase":"clip_relative","input_index":0,
                "observed":"The actual recorded source picture.","relation":"related_context"}]})}]}}]}
    api=API()
    info={"id":"abcdefghijk","title":"An old source title","duration":600,
        "cached_source_windows":recovered["abcdefghijk"]}
    scenes=[{"scene_id":1,"narration":"A related story.","asset_search_term":"A subject","location":"","date_label":"2000"}]
    def offline(*args,**kwargs):raise AssertionError("Cached source bytes must not need another network transfer")
    result=footage_review.inspect(api,info,scenes,tmp_path/"review",offline)
    assert result["mode"]=="Gemini_cached_source_windows"
    assert result["segments"][0]["start"]==101 and result["segments"][0]["end"]==102
    footage_review.inspect(api,info,scenes,tmp_path/"review",offline)
    assert api.calls==1
    downloads=youtube.WindowDownloads(offline)
    downloads.windows=[{"source_id":"abcdefghijk","start":100,"end":104,
        "path":source,"requested_height":1080}]
    clip=downloads(info,101,102,tmp_path/"selected.mp4")
    assert abs(duration(clip)-1)<.05 and source.exists()

@pytest.mark.parametrize("topic",["Bill Ackman","Battle of Adwa"])
def test_person_and_event_get_their_own_article_image_before_generic_searches(tmp_path,monkeypatch,topic):
    class Response:
        def raise_for_status(self):pass
        def json(self):return {"query":{"pages":[{"pageid":123,"title":topic,
            "fullurl":"https://en.wikipedia.org/wiki/Topic",
            "thumbnail":{"source":"https://upload.wikimedia.org/actual-topic.jpg","width":360,"height":640}}]}}
    class Session:
        calls=0
        headers={}
        def get(self,url,**kwargs):
            self.calls+=1
            assert kwargs["params"]["titles"]==topic
            return Response()
    session=Session()
    def acquire(session,url,path):
        Image.new("RGB",(360,640),"#998855").save(path)
    monkeypatch.setattr(media,"_download_image",acquire)
    script={"title":"History of "+topic,"scenes":[{"scene_id":1},{"scene_id":2}]}
    result=media.topic_image(script,tmp_path,session)
    assert len(result["assets"])==1 and topic in result["assets"][0]["subject"]
    assert result["scenes"]["1"]==result["scenes"]["2"]
    with Image.open(result["assets"][0]["path"]) as picture:assert picture.size==(360,640)
    media.topic_image(script,tmp_path,session)
    assert session.calls==1
