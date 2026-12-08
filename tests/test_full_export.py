"""Real encoded export using synthetic transport fixtures, not a Gemini voice test."""
import json
import pytest
import numpy as np
import soundfile as sf
from PIL import Image
from history_of_countries import editing,director_sound
from history_of_countries.core import save_json,read_json,probe,duration
from history_of_countries.runner import render

@pytest.mark.parametrize("profile,seconds,phase,total,require_footage,review_cut,fallback_used,fixed_pictures",[
    ("test",2,"preview",10.0,False,False,False,False),("cinematic",6,"full",31.2,False,False,False,False),
    ("cinematic",6,"full",31.2,True,False,False,False),("cinematic",6,"full",31.2,True,True,False,False),
    ("cinematic",7,"full",36.2,False,False,True,False),("cinematic",6,"full",31.2,False,False,False,True)])
def test_complete_editor_exports_muxed_video_metadata_and_preview_status(tmp_path,monkeypatch,profile,seconds,phase,total,require_footage,review_cut,fallback_used,fixed_pictures):
    monkeypatch.setitem(editing.PROFILES,profile,(320,180,30))
    work=tmp_path/"work";(work/"speech").mkdir(parents=True);output=tmp_path/"output"
    rate=48000;t=np.arange(rate*seconds)/rate
    tone=(.08*np.sin(2*np.pi*180*t)).astype("float32")
    music=tmp_path/"music.wav";sf.write(music,.005*np.sin(2*np.pi*420*np.arange(rate*12)/rate),rate)
    catalogue=tmp_path/"music.json"
    save_json(catalogue,{"aurora":{"file":music.name,"title":"Synthetic encoding fixture","artist":"Test suite",
      "license":"CC0","license_url":"https://creativecommons.org/publicdomain/zero/1.0/","source":"https://example.org/test-fixture"}})
    monkeypatch.setattr(director_sound,"CATALOG",catalogue)
    picture=tmp_path/"image.jpg";Image.new("RGB",(640,400),"#967347").save(picture)
    chapters=["Hook","Roots","Catalyst","Turning Point","Aftermath"]
    script={"title":"Editor integration fixture","summary":"Synthetic transport check.","scenes":[]}
    speech={"voice":"Charon","scenes":[],"selection":{"fallback_used":fallback_used}}
    for index,chapter in enumerate(chapters,1):
        name=f"scene-{index}.wav";sf.write(work/"speech"/name,tone,rate)
        script["scenes"].append({"scene_id":index,"chapter":chapter,"narration":"Synthetic transport fixture.",
          "date_label":str(1900+index),"bg_music_mood":"resolute"})
        speech["scenes"].append({"scene_id":index,"duration":float(seconds),"audio":name,
          "words":[{"word":"Fixture","start":.1,"end":1.8}],
          "captions":[{"start":.1,"end":1.8,"text":"Encoding fixture"}],
          "verification":{"accepted":True,"coverage":1.0,"precision":1.0}})
    assets={"assets":[{"id":"A","path":str(picture),"subject":"Synthetic encoding fixture","medium":"documentary_photo",
      "license":"CC0","license_url":"https://creativecommons.org/publicdomain/zero/1.0/",
      "source_url":"https://example.org/test-fixture","creator":"Test suite"}],
      "scenes":{str(i):["A"] for i in range(1,6)},"provider_status":[]}
    from history_of_countries.core import PipelineError
    timeline=None
    if fixed_pictures:
        def no_new_picture_plan(*args,**kwargs):raise AssertionError("A language-only edit must preserve its pictures")
        monkeypatch.setattr("history_of_countries.runner.picture_plan",no_new_picture_plan)
        timeline=[{"scene_id":i,"asset_id":"A","source_start":0.,"frames":seconds*30,
            "global_start":(i-1)*seconds,"global_end":i*seconds,"year_label":str(1900+i)} for i in range(1,6)]
    video=render(script,speech,assets,work,output,profile,request={"phase":phase,"minutes":.5,"youtube":require_footage,"review_cut":review_cut},picture_timeline=timeline)
    assert video.name==("review.mp4" if review_cut else "final.mp4")
    assert duration(video)==pytest.approx(total,abs=.03)
    streams=probe(video)["streams"]
    assert {s["codec_type"] for s in streams}=={"video","audio"}
    assert next(s for s in streams if s["codec_type"]=="video")["nb_frames"]==str(round(total*30))
    assert read_json(output/"quality.json")["passed"] is True
    assert read_json(output/"delivery.json")["upload_ready"] is (phase=="full" and not review_cut)
    if fallback_used:
        assert read_json(output/"delivery.json")["runtime_within_target"] is False
        assert read_json(output/"delivery.json")["runtime_warning"]
    for name in ("thumbnail.jpg","description.txt","title.txt","captions.srt","sources-and-credits.txt"):
        assert (output/name).stat().st_size>0
