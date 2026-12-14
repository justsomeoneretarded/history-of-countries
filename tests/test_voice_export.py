"""Real AAC transport checks; synthetic tones do not rate the narrator."""
import numpy as np
import pytest
import soundfile as sf
from history_of_countries.audio_edit import export_narration
from history_of_countries.core import read_json
from history_of_countries.runner import validate_request

def test_verified_voice_master_handles_mixed_sample_rates_without_losing_time(tmp_path):
 source=tmp_path/"speech";source.mkdir();scenes=[]
 for index,rate in enumerate((24000,48000),1):
  t=np.arange(rate*2)/rate
  wave=(.08*np.sin(2*np.pi*(150+index*50)*t)).astype("float32")
  name=f"scene-{index}.wav";sf.write(source/name,wave,rate)
  scenes.append({"scene_id":index,"audio":name,"duration":2.0,"verification":{"accepted":True}})
 speech={"voice":"Charon","provider":"Gemini","models_used":["test-transport"],"scenes":scenes}
 audio,report=export_narration(speech,source,tmp_path/"assembly",tmp_path/"output")
 assert audio.is_file() and report["passed"]
 assert report["encoded_seconds"]==pytest.approx(4.0,abs=.08)
 assert report["integrated_lufs"]==pytest.approx(-16,abs=1)
 assert report["time_stretch_applied"] is False
 assert report["verified_scenes"]==2
 assert read_json(audio.parent/"narration-quality.json")==report
 assert validate_request({"title":"Japan","brief":"Political change.","phase":"voice"})["phase"]=="voice"
