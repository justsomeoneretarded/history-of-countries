import pytest
import requests
from history_of_countries import open_footage,footage_review
from history_of_countries.core import ffmpeg,probe

def test_throttled_open_media_waits_and_uses_the_configured_second_route(tmp_path,monkeypatch):
 class Response:
  headers={"Retry-After":"1"}
  def __init__(self,status):self.status_code=status;self.closed=False
  def close(self):self.closed=True
  def raise_for_status(self):
   if self.status_code>=400:raise requests.HTTPError("temporary")
  def iter_content(self,size):yield b"bounded video transport"
 class Session:
  calls=[]
  def get(self,url,**kwargs):
   self.calls.append(kwargs)
   return Response(429 if len(self.calls)==1 else 200)
 session=Session();delays=[]
 monkeypatch.setenv("YTDLP_FALLBACK_PROXY","socks5://127.0.0.1:9999")
 monkeypatch.setattr(open_footage,"_STREAM_FALLBACK",False)
 monkeypatch.setattr(open_footage.time,"sleep",delays.append)
 target=open_footage.stream_file(session,"https://example.test/clip.mp4",tmp_path/"video.mp4")
 assert target.read_bytes()==b"bounded video transport" and delays==[60]
 assert "proxies" not in session.calls[0]
 assert session.calls[1]["proxies"]["https"]=="socks5://127.0.0.1:9999"
 assert not list(tmp_path.glob("*.part"))

def test_three_to_two_archive_previews_encode_with_even_dimensions(tmp_path):
 original=tmp_path/"source.mp4"
 ffmpeg("-f","lavfi","-i","testsrc2=size=810x540:rate=10","-t","6","-an","-c:v","libx264","-pix_fmt","yuv420p",original)
 payload={}
 parts=footage_review.local_video_parts(original,[(0,6)],tmp_path,payload)
 assert len([p for p in parts if p.get("inlineData",{}).get("mimeType")=="video/mp4"])==1
 assert len([p for p in parts if p.get("inlineData",{}).get("mimeType")=="image/jpeg"])==1
 assert payload["local_previews"][0]["source_start"]==0
 assert len(payload["local_previews"][0]["sampled_source_seconds"])==6
 preview=next(tmp_path.glob("local-*.mp4"))
 stream=next(s for s in probe(preview)["streams"] if s["codec_type"]=="video")
 assert stream["width"]%2==0 and stream["height"]%2==0
