import pytest
from history_of_countries.media import commons_image_url
from history_of_countries import open_footage
from history_of_countries.core import PipelineError

def test_curated_files_use_the_original_public_cdn_without_a_fragile_search():
 assert commons_image_url("File:Opbushel.jpg")=="https://upload.wikimedia.org/wikipedia/commons/b/b9/Opbushel.jpg"
 assert commons_image_url("File:Famine help (3524682551).jpg").startswith("https://upload.wikimedia.org/wikipedia/commons/8/8b/")

def test_long_source_is_usable_within_the_transfer_budget():
 short={"name":"source.mp4","width":"640","height":"480","size":"300000000","length":"3000"}
 long={**short,"name":"too-long.mp4","width":"1920","height":"1080","length":"5000"}
 assert open_footage.archive_video_file([long,short])==long

def test_server_requested_hour_is_deferred_without_retrying_early(tmp_path,monkeypatch):
 class Response:
  status_code=429;headers={"Retry-After":"3600"}
  def close(self):pass
 class Session:
  calls=0
  def get(self,*args,**kwargs):self.calls+=1;return Response()
 session=Session()
 monkeypatch.setattr(open_footage,"_STREAM_COOLDOWN",{})
 monkeypatch.setattr(open_footage.time,"sleep",lambda seconds:pytest.fail("Must defer a long server cooldown"))
 with pytest.raises(PipelineError,match="longer cooldown"):
  open_footage.stream_file(session,"https://slow.example.test/movie.mp4",tmp_path/"movie.mp4")
 assert session.calls==1


def test_non_square_pixel_archive_preserves_its_display_proportions(tmp_path,monkeypatch):
 from PIL import Image
 from history_of_countries import editing
 from history_of_countries.core import ffmpeg
 monkeypatch.setitem(editing.PROFILES,"transport",(320,180,30))
 source=tmp_path/"anamorphic.mp4"
 ffmpeg("-f","lavfi","-i","color=c=0x22cc66:s=720x480:r=30","-vf","setsar=8/9",
  "-t","1","-an","-c:v","libx264","-pix_fmt","yuv420p",source)
 movie=editing.render_shot({"id":"nonsquare","path":str(source),"medium":"video","sha256":"fixture"},
  {"frames":30,"source_start":0,"year_label":""},tmp_path/"render","transport")
 still=tmp_path/"frame.png";ffmpeg("-i",movie,"-frames:v","1",still)
 with Image.open(still) as image:
  assert image.getpixel((30,90))[1]<80
  assert image.getpixel((50,90))[1]>150
