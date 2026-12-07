"""Real picture input and semantic editing regressions from complete topic trials."""
import base64
import hashlib
import json
from history_of_countries import footage_review as review,footage,planning,youtube
from history_of_countries.core import ffmpeg,probe,key,save_json
from history_of_countries.footage_policy import ranked_clips
from history_of_countries.packaging import thumbnail_rank

def passage(ident=1):
    return {"scene_id":ident,"chapter":"Hook","narration":"The investor faces a decision about the company.",
        "date_label":"2016","asset_search_term":"A company and its investor"}

def test_primary_review_sees_muted_source_bytes_once_and_reuses_its_result(tmp_path,monkeypatch):
    monkeypatch.delenv("GEMINI_FOOTAGE_INPUT",raising=False)
    source=tmp_path/"source.mp4"
    ffmpeg("-f","lavfi","-i","testsrc2=size=320x180:rate=15",
        "-f","lavfi","-i","sine=frequency=440:sample_rate=24000","-t","6",
        "-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac",source)
    class API:
        calls=0
        def request(self,model,endpoint,body,kind):
            self.calls+=1
            parts=body["contents"][0]["parts"]
            assert not any("fileData" in part for part in parts)
            videos=[p["inlineData"] for p in parts if p.get("inlineData",{}).get("mimeType")=="video/mp4"]
            pictures=[p for p in parts if p.get("inlineData",{}).get("mimeType")=="image/jpeg"]
            assert len(videos)==len(pictures)==3
            for index,video in enumerate(videos):
                path=tmp_path/("submitted-"+str(index)+".mp4")
                path.write_bytes(base64.b64decode(video["data"]))
                assert all(stream["codec_type"]!="audio" for stream in probe(path)["streams"])
            return {"candidates":[{"content":{"parts":[{"text":json.dumps({"segments":[{
                "scene_id":"1","start":1,"end":4,"timebase":"clip_relative","input_index":0,
                "observed":"A visible source recording.","relation":"related_context"}]})}]}}]}
    api=API();downloads=[]
    def acquire(info,a,b,path,**kwargs):
        downloads.append((a,b))
        return source
    info={"id":"abcdefghijk","title":"Source recording","duration":600}
    first=review.inspect(api,info,[passage()],tmp_path/"review",acquire)
    assert first["mode"]=="Gemini_downloaded_source_video"
    assert first["segments"][0]["start"]==73 and first["segments"][0]["end"]==76
    assert first["inspected_windows"][0]==(72,78)
    assert len(downloads)==3 and api.calls==1
    cached=review.inspect(api,info,[passage()],tmp_path/"review",acquire)
    assert cached["segments"]==first["segments"] and api.calls==1 and len(downloads)==3
    assert source.exists()

def test_narration_context_cannot_turn_an_office_worker_into_the_named_subject():
    script={"title":"Bill Ackman","scenes":[passage()]}
    metadata={"thumbnail_subject":"BILL ACKMAN"}
    generic={"id":"office","subject":"An office worker looks at papers","title":"Bill Ackman documentary","medium":"video",
        "context":"Bill Ackman invests. Supports: Bill Ackman faces the Valeant collapse.",
        "inspection":{"relation":"related_context","narration_anchor":"Bill Ackman invests."}}
    person={"id":"person","subject":"Bill Ackman speaking during an interview","medium":"video",
        "inspection":{"relation":"same_subject"}}
    scene={**passage(),"_topic_title":script["title"]}
    assert ranked_clips([generic,person],scene)[0]["id"]=="person"
    assert thumbnail_rank(person,script,metadata)>thumbnail_rank(generic,script,metadata)

def test_large_catalogue_still_reaches_gemini_and_its_relevant_photo_is_honored(tmp_path):
    scenes=[{**passage(i),"narration":"An investor makes a consequential choice about a company. "*8} for i in range(1,25)]
    speech={"scenes":[{"scene_id":i,"duration":20} for i in range(1,25)]}
    assets=[{"id":"media-"+str(i),"subject":"Visible company office "+str(i),
        "title":"Public footage of an office","medium":"photo","width":1920,"height":1080,
        "context":"DUPLICATED_NARRATION_CONTEXT "*300,
        "inspection":{"narration_anchor":"DUPLICATED_NARRATION_CONTEXT "*300}} for i in range(121)]
    ids=[asset["id"] for asset in assets]
    media={"assets":assets,"scenes":{str(i):ids for i in range(1,25)}}
    class API:
        calls=0
        def text(self,instruction,payload,schema,**kwargs):
            self.calls+=1
            encoded=json.dumps(payload)
            assert len(instruction)+len(encoded)<120000
            assert "DUPLICATED_NARRATION_CONTEXT" not in encoded
            assert len(payload["media"])==121
            chosen=next(item["id"] for item in payload["media"] if item["subject"]=="Visible company office 0")
            assert all(chosen in row["allowed_asset_ids"] for row in payload["scenes"])
            return {"scenes":[{"scene_id":row["scene_id"],
                "asset_ids":[chosen]*len(row["shot_cues"])} for row in payload["scenes"]]}
    api=API()
    shots,board=planning.make(api,{"title":"An investor","scenes":scenes},speech,media,tmp_path)
    assert api.calls>=1 and board["mode"]=="Gemini_spoken_cue_media_order"
    # Honor the initial Gemini anchor, then allow related alternatives in an automatic edit.
    assert shots[0]["asset_id"]=="media-0"
    assert {shot["asset_id"] for shot in shots}<=set(ids)
    assert len({shot["asset_id"] for shot in shots})>1

def test_semantic_photo_choice_is_not_replaced_with_generic_video():
    media={"assets":[{"id":"interview","medium":"video","duration_seconds":30},
        {"id":"company","medium":"photo"}],"scenes":{"1":["interview","company"]}}
    rows=planning.shots({"scenes":[passage()]},{"scenes":[{"scene_id":1,"duration":6}]},
        media,{"1":["company"]},prefer_planned=True)
    assert {row["asset_id"] for row in rows}=={"company"}

def test_exhausted_planned_video_uses_its_still_without_repeating_source_frames():
    media={"assets":[{"id":"interview","medium":"video","duration_seconds":2},
        {"id":"frame","medium":"photo","derived_from_video":"interview"}],
        "scenes":{"1":["interview","frame"]}}
    rows=planning.shots({"scenes":[passage()]},{"scenes":[{"scene_id":1,"duration":6}]},
        media,{"1":["interview"]},prefer_planned=True)
    assert [row["asset_id"] for row in rows]==["interview","frame"]
    assert sum(row["frames"] for row in rows)==180

def test_old_metadata_only_source_cache_is_replaced_without_discarding_search_cache(tmp_path):
    movie=tmp_path/"clip.mp4";movie.write_bytes(b"saved-source")
    script={"title":"Any topic","scenes":[passage()]}
    old={"version":youtube.VERSION,"selection_policy":footage.VERSION,"script_fingerprint":key(script),
        "requested_urls":[],"assets":[{"id":"clip","path":str(movie),
        "sha256":hashlib.sha256(movie.read_bytes()).hexdigest()}],
        "inspection_reports":[{"source_id":"known","segments":[{}]}]}
    assert not youtube.reusable_discovery(old,script,tmp_path)
    fresh,retry,seen=youtube.research_queue([{"id":"known"}],old,script)
    assert fresh==[{"id":"known"}] and not retry and not seen
    save_json(tmp_path/"footage-research.json",old)
    assert footage.cached_research(script,tmp_path) is None

def test_source_window_reuse_cuts_the_right_absolute_time_without_another_download(tmp_path):
    import shutil
    from PIL import Image
    source=tmp_path/"source.mp4"
    ffmpeg("-f","lavfi","-i","color=c=red:s=320x180:r=30:d=2",
        "-f","lavfi","-i","color=c=blue:s=320x180:r=30:d=2",
        "-filter_complex","[0:v][1:v]concat=n=2:v=1:a=0[v]","-map","[v]",
        "-an","-c:v","libx264","-pix_fmt","yuv420p",source)
    calls=[]
    def fetch(info,start,end,target,height=1080):
        calls.append((info["id"],start,end))
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(source,target)
        save_json(target.with_suffix(".acquisition.json"),{"method":"fixture_download",
            "mirror":{"source_url":"https://example.test/original"}})
        return target
    downloads=youtube.WindowDownloads(fetch)
    info={"id":"abcdefghijk"}
    downloads(info,100,104,tmp_path/"preview.mp4")
    clip=downloads(info,102.25,103.25,tmp_path/"selected.mp4")
    assert len(calls)==1
    assert abs(float(probe(clip)["format"]["duration"])-1)<.05
    frame=tmp_path/"selected.jpg"
    ffmpeg("-i",clip,"-frames:v","1",frame)
    with Image.open(frame) as picture:
        red,green,blue=picture.convert("RGB").getpixel((160,90))
        assert blue>red+150 and blue>green+150
    acquisition=json.loads(clip.with_suffix(".acquisition.json").read_text())
    assert acquisition["method"]=="reviewed_source_window_local_cut"
    assert acquisition["mirror"]["source_url"]=="https://example.test/original"
    downloads({"id":"differentid"},102.25,103.25,tmp_path/"other-source.mp4")
    assert len(calls)==2
