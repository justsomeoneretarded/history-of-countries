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
