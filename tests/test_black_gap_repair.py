"""A black-gap repair preserves the finished film's narration and clock."""
from pathlib import Path
import pytest
import subprocess
from PIL import Image
from history_of_countries import editing
from history_of_countries.core import ffmpeg,probe,duration

def audio_packets(path):
    return subprocess.run(["ffmpeg","-v","error","-i",str(path),"-map","0:a","-c:a","copy",
        "-f","adts","pipe:1"],capture_output=True,check=True).stdout

@pytest.mark.parametrize("gap_seconds",[.8,1.5])
def test_real_black_gap_is_filled_without_changing_audio_frames_or_other_shots(tmp_path,gap_seconds):
    original=tmp_path/"original.mp4"
    ffmpeg("-f","lavfi","-i","color=c=orange:s=320x180:r=30:d=1.2",
        "-f","lavfi","-i",f"color=c=black:s=320x180:r=30:d={gap_seconds}",
        "-f","lavfi","-i",f"color=c=blue:s=320x180:r=30:d={2.8-gap_seconds}",
        "-f","lavfi","-i","sine=frequency=430:sample_rate=48000:duration=4",
        "-filter_complex","[0:v][1:v][2:v]concat=n=3:v=1:a=0[v]","-map","[v]","-map","3:a",
        "-t","4","-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac",original)
    repaired,rows=editing.repair_black_intervals(original,[{"start":1.2,"end":1.2+gap_seconds,"seconds":gap_seconds}],tmp_path/"repair")
    assert len(rows)==1 and abs(duration(repaired)-duration(original))<.05
    assert audio_packets(repaired)==audio_packets(original)
    streams=probe(repaired)["streams"]
    assert int(next(row for row in streams if row["codec_type"]=="video")["nb_frames"])==120
    for at,color in ((.3,"orange"),(1.2+gap_seconds/2,"orange"),(3.2,"blue")):
        frame=tmp_path/(str(at)+".png")
        ffmpeg("-ss",str(at),"-i",repaired,"-frames:v","1",frame)
        with Image.open(frame) as image:red,green,blue=image.convert("RGB").getpixel((160,90))
        if color=="blue":assert blue>150 and red<50
        else:assert red>150 and green>70 and blue<50
    scan=subprocess.run(["ffmpeg","-hide_banner","-i",str(repaired),"-vf",
        "blackdetect=d=0.6:pix_th=0.10","-an","-f","null","-"],capture_output=True,text=True,check=True)
    assert "black_duration" not in scan.stderr
