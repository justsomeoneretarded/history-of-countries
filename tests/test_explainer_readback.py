"""Independent readback of an actual encoded export; no Gemini requests."""
import shutil
import subprocess
from pathlib import Path
import pytest
from PIL import Image
from history_of_countries.core import read_json, save_json
from history_of_countries.doodle_runner import demo
from scripts.inspect_production import inspect_explainer_video

@pytest.mark.skipif(not shutil.which("ffmpeg"),reason="FFmpeg required for final-file readback")
def test_final_mp4_is_fully_decoded_and_measured(tmp_path,monkeypatch):
    source=tmp_path/"source"
    movie=demo(source,seconds=2.2)
    movie.rename(source/"final.mp4")
    save_json(source/"quality.json",{"complete":True})
    Image.new("RGB",(1280,720),(253,252,248)).save(source/"thumbnail.jpg")
    original=subprocess.run
    def run(args,**kwargs):
        if list(args[:3])==["gh","run","download"]:
            shutil.copytree(source,Path(args[-1]))
            return subprocess.CompletedProcess(args,0)
        return original(args,**kwargs)
    monkeypatch.setattr(subprocess,"run",run)
    monkeypatch.setenv("GITHUB_REPOSITORY","owner/repository")
    output=tmp_path/"inspection"
    inspect_explainer_video("12345",tmp_path/"work",output)
    report=read_json(output/"explainer-video-check.json")
    assert report["full_decode_passed"] is True
    assert report["video_codec"]=="h264" and report["audio_codec"]=="aac"
    assert report["channels"]==2 and report["sample_rate"]=="48000"
    assert report["integrated_lufs"]<0 and report["true_peak_dbfs"]<0
    assert report["thumbnail"]["width"]==1280 and report["thumbnail"]["height"]==720
    assert len(report["sampled_frames"])==12
    assert len(list(output.glob("frame-*.jpg")))==12
    with Image.open(output/"finished-film.jpg") as image:
        assert image.size==(1280,615)


def test_packaging_corrects_thumbnail_without_changing_video_bytes(tmp_path,monkeypatch):
    from scripts.inspect_production import inspect_explainer_package
    source=tmp_path/"package-source";source.mkdir()
    accepted=b"An opaque accepted MP4 payload; packaging must never rewrite it."
    (source/"final.mp4").write_bytes(accepted)
    Image.new("RGB",(1280,720),(253,252,248)).save(source/"thumbnail.jpg")
    def person(ident,label,adornment):
        return {"id":ident,"kind":"person","label":label,"pose":"think","expression":"curious",
                "adornment":adornment,"paths":[]}
    board={"shots":[{"beat_id":"COMPARE","layout":"comparison","links":[],
        "nodes":[person("n","North","beard"),person("s","South","cap")]}]}
    save_json(source/"storyboard.json",board)
    save_json(source/"script.json",{"title":"North vs South","outline":{"thumbnail_headline":"A choice"}})
    def download(args,**kwargs):
        assert list(args[:3])==["gh","run","download"]
        shutil.copytree(source,Path(args[-1]))
        return subprocess.CompletedProcess(args,0)
    monkeypatch.setattr(subprocess,"run",download)
    monkeypatch.setenv("GITHUB_REPOSITORY","owner/repository")
    output=tmp_path/"package"
    inspect_explainer_package("12345",tmp_path/"work",output)
    report=read_json(output/"packaging.json")
    assert report["video_unchanged"] is True
    assert (output/"final.mp4").read_bytes()==accepted
    assert (source/"final.mp4").read_bytes()==accepted
    assert (output/"thumbnail.jpg").read_bytes()!=(source/"thumbnail.jpg").read_bytes()
    assert report["thumbnail"]["headline"]=="North vs South"
    assert report["new_generation_calls"]==report["new_tts_calls"]==0
