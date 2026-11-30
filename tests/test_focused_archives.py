import hashlib
from history_of_countries import open_footage
from history_of_countries.core import key,save_json

def test_focused_source_review_keeps_verified_clips_and_skips_unrequested_downloads(tmp_path,monkeypatch):
 script={"title":"Ethiopia","scenes":[{"scene_id":1,"chapter":"Roots","narration":"At Lalibela, churches are carved into rock.",
  "asset_search_term":"Lalibela churches","location":"Lalibela","date_label":"12th Century"}]}
 movie=tmp_path/"camera.mp4";movie.write_bytes(b"accepted-fixture")
 asset={"id":"old-camera","path":str(movie),"sha256":hashlib.sha256(movie.read_bytes()).hexdigest(),"duration_seconds":8}
 save_json(tmp_path/"discovery.json",{"fingerprint":key("direct-footage-v2-subject-searches",script,8),
  "assets":[asset],"scenes":{"1":["old-camera"]},"provider_status":[],"inspection_reports":[]})
 monkeypatch.setenv("OPEN_FOOTAGE_SOURCE_IDS","archive-new-source")
 monkeypatch.setattr(open_footage,"archive_candidates",lambda *args:[{"id":"unwanted","title":"Lalibela churches walking tour",
  "provider":"Internet Archive","download_url":"https://example.test/unwanted"}])
 monkeypatch.setattr(open_footage,"commons_candidates",lambda *args:[])
 def no_download(*args,**kwargs):raise AssertionError("Unrequested source must not download")
 monkeypatch.setattr(open_footage,"stream_file",no_download)
 report=open_footage.discover(object(),script,tmp_path)
 assert report["assets"]==[asset] and report["scenes"]=={"1":["old-camera"]}
 assert report["summary"]["focused_source_ids"]==["archive-new-source"]
