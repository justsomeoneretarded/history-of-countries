"""Broad visual supply remains available even when literal query wording differs."""
from PIL import Image
from history_of_countries import media

def test_named_source_ranks_first_without_rejecting_a_broader_picture(tmp_path,monkeypatch):
    class Response:
        def raise_for_status(self):pass
        def json(self):
            def page(ident,title,caption,width,height):
                return {"pageid":ident,"title":"File:"+title,"imageinfo":[{"url":"https://example.test/"+str(ident),
                    "width":width,"height":height,"extmetadata":{"ImageDescription":{"value":caption}}}]}
            return {"query":{"pages":[page(2,"Officer_1932.jpg","An officer in a different year.",1920,1080),
                page(1,"Morgan_portrait.jpg","Portrait of Commander Morgan.",400,700)]}}
    class Session:
        headers={}
        def get(self,*args,**kwargs):return Response()
    def download(session,url,path):Image.new("RGB",(320,180),"#997755").save(path)
    monkeypatch.setattr(media,"_download_image",download)
    script={"title":"A campaign","scenes":[{"scene_id":1,"asset_search_term":"Commander Morgan portrait"}]}
    result=media.commons(script,tmp_path,{},session=Session())
    assert [asset["id"] for asset in result["assets"]]==["commons-1","commons-2"]
    assert result["scenes"]["1"]==["commons-1","commons-2"]

def test_topic_and_named_people_searches_supply_every_real_chapter(tmp_path,monkeypatch):
    seen=[]
    def sources(script,*args,**kwargs):
        seen.extend(scene["asset_search_term"] for scene in script["scenes"])
        return {"assets":[{"id":"painting","subject":"A campaign painting"}],
            "scenes":{"topic-0":["painting"]},"provider_status":[]}
    monkeypatch.setattr(media,"commons",sources)
    script={"title":"A campaign","scenes":[{"scene_id":1,"narration":"General Morgan consults Ada Lovelace."},
        {"scene_id":2,"narration":"Ada Lovelace changes the plan."}]}
    result=media.topic_context_images(script,tmp_path)
    assert any("Ada Lovelace" in query for query in seen)
    assert result["scenes"]=={"1":["painting"],"2":["painting"]}
