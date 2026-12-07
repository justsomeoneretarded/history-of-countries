"""Route reuse, private optional cookies and actual SOCKS-path local clipping."""
from pathlib import Path
import pytest
from history_of_countries import download_access,youtube
from history_of_countries.download_auth import prepare_cookies
from history_of_countries.core import PipelineError,ffmpeg,read_json,duration

@pytest.fixture(autouse=True)
def clean_routes():
    download_access.reset()
    yield
    download_access.reset()

def test_public_access_check_chooses_and_remembers_the_working_fallback(monkeypatch):
    monkeypatch.setenv("YTDLP_FALLBACK_PROXY","socks5h://127.0.0.1:40000")
    calls=[]
    class Public:
        def __init__(self,options):self.options=options
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def extract_info(self,*args,**kwargs):
            calls.append(self.options.get("proxy"))
            if not self.options.get("proxy"):
                self.options["logger"].warning("Sign in to confirm you're not a bot")
                return {"formats":[]}
            return {"formats":[{"url":"https://example.org/public-camera.mp4"}]}
    result=youtube.check_access(Public)
    assert result=={"status":"available","route":"fallback"}
    assert calls==[None,"socks5h://127.0.0.1:40000"]
    assert youtube._options()["proxy"]=="socks5h://127.0.0.1:40000"

def test_optional_cookies_are_private_and_invalid_exports_leave_no_file(tmp_path,capsys):
    assert prepare_cookies("",tmp_path) is None
    invalid="private-test-marker"
    with pytest.raises(PipelineError):prepare_cookies(invalid,tmp_path)
    assert not (tmp_path/"youtube-cookies.txt").exists()
    assert invalid not in capsys.readouterr().out
    contents="# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tTRUE\t2147483647\tSID\tfixture\n"
    path=prepare_cookies(contents,tmp_path)
    assert path.stat().st_mode&0o777==0o600
    assert capsys.readouterr().out==""

def test_cookie_options_apply_to_both_routes_without_mutating_callers(monkeypatch):
    monkeypatch.setenv("YOUTUBE_COOKIE_FILE","/tmp/fixture-cookies.txt")
    monkeypatch.setenv("YTDLP_FALLBACK_PROXY","socks5h://127.0.0.1:40000")
    base={"quiet":True}
    assert download_access.options(base,"direct")["cookiefile"]=="/tmp/fixture-cookies.txt"
    assert download_access.options(base,"fallback")["cookiefile"]=="/tmp/fixture-cookies.txt"
    assert base=={"quiet":True}

def test_socks_route_uses_native_download_and_real_local_cut(tmp_path,monkeypatch):
    import shutil
    monkeypatch.setenv("YTDLP_FALLBACK_PROXY","socks5h://127.0.0.1:40000")
    download_access.record_route_success("fallback")
    original=tmp_path/"original.mp4"
    ffmpeg("-f","lavfi","-i","testsrc2=size=640x360:rate=15","-t","20","-an","-c:v","libx264","-pix_fmt","yuv420p",original)
    calls=[]
    class Native:
        def __init__(self,options):self.options=options
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def download(self,urls):
            assert "download_ranges" not in self.options
            assert self.options["proxy"].startswith("socks5h://")
            calls.append(urls[0])
            target=Path(self.options["outtmpl"].replace("%(ext)s","mp4"))
            target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(original,target)
    path=youtube.download_excerpt({"id":"abcdefghijk","duration":20},5,13,tmp_path/"clips/a.mp4",ydl_factory=Native)
    assert len(calls)==1
    assert duration(path)==pytest.approx(8,abs=.1)
    assert read_json(path.with_suffix(".acquisition.json"))["route"]=="fallback"

def test_invalid_private_session_retries_public_and_remembers_it(tmp_path,monkeypatch,capsys):
    import shutil
    monkeypatch.delenv("YTDLP_FALLBACK_PROXY",raising=False)
    monkeypatch.setenv("YOUTUBE_COOKIE_FILE","/private/fixture-cookies.txt")
    source=tmp_path/"original.mp4"
    ffmpeg("-f","lavfi","-i","testsrc2=size=160x90:rate=15","-t","2","-an","-c:v","libx264",source)
    calls=[]
    class Client:
        def __init__(self,options):self.options=options
        def __enter__(self):return self
        def __exit__(self,*args):return False
        def download(self,urls):
            calls.append(self.options.get("cookiefile"))
            if self.options.get("cookiefile"):
                self.options["logger"].warning("Cookies are no longer valid. Sign in to confirm you are not a bot. https://private.test/?token=do-not-log")
                raise PipelineError("Requested format is not available")
            target=Path(self.options["outtmpl"].replace("%(ext)s","mp4"))
            shutil.copyfile(source,target)
    youtube.download_excerpt({"id":"abcdefghijk","duration":2},0,2,tmp_path/"first.mp4",ydl_factory=Client)
    youtube.download_excerpt({"id":"abcdefghijk","duration":2},0,2,tmp_path/"second.mp4",ydl_factory=Client)
    assert calls==["/private/fixture-cookies.txt",None,None]
    assert download_access.prefers_public("direct")
    assert read_json((tmp_path/"first.mp4").with_suffix(".acquisition.json"))["session"]=="public"
    output=capsys.readouterr().out
    assert "cookies_invalid" in output and "authentication_required" in output
    assert "do-not-log" not in output and "/private/fixture-cookies.txt" not in output

def test_production_initializes_plugins_before_search_workers(tmp_path,monkeypatch):
    import threading
    import yt_dlp
    from history_of_countries.footage_search import Limits
    seen=[]
    class Client:
        def __init__(self,options):seen.append(threading.current_thread().name)
        def __enter__(self):return self
        def __exit__(self,*args):return False
        def extract_info(self,*args,**kwargs):return {"entries":[]}
    monkeypatch.setattr(yt_dlp,"YoutubeDL",Client)
    monkeypatch.delenv("GEMINI_API",raising=False);monkeypatch.delenv("GEMINI_API_KEY",raising=False)
    monkeypatch.setattr(youtube,"plan_queries",lambda *args:(
        [{"query":"archive footage","scene_id":"1"}],{"capacity_results":2}))
    youtube.discover({"title":"Any subject","scenes":[{"scene_id":1,"narration":"A story."}]},
        tmp_path,limits=Limits(max_queries=1,results_per_query=2,total_seconds=10),
        reviewer=lambda *args:None)
    assert seen[0]==threading.main_thread().name
    assert len(seen)>1 and any(name!=seen[0] for name in seen[1:])

def test_isolated_worker_retains_playable_eof_and_removes_request_file(tmp_path,monkeypatch):
    import shutil,subprocess
    from history_of_countries.core import save_json
    monkeypatch.setenv("YTDLP_FALLBACK_PROXY","http://127.0.0.1:40001")
    source=tmp_path/"original.mp4"
    ffmpeg("-f","lavfi","-i","testsrc2=size=160x90:rate=15","-t","2","-an","-c:v","libx264",source)
    original_run=subprocess.run;requests=[]
    def execute(command,*args,**kwargs):
        if "--download-request" not in command:return original_run(command,*args,**kwargs)
        request=Path(command[-1]);requests.append(request)
        payload=read_json(request);target=Path(payload["target"])
        assert payload["info"]["id"]=="abcdefghijk" and payload["end"]==210
        shutil.copyfile(source,target)
        save_json(target.with_suffix(".acquisition.json"),{"route":"fallback","session":"public"})
        return subprocess.CompletedProcess(command,0)
    monkeypatch.setattr(subprocess,"run",execute)
    result=youtube.isolated_download_excerpt({"id":"abcdefghijk","duration":210},0,210,tmp_path/"clip.mp4")
    assert duration(result)==pytest.approx(2,abs=.1)
    assert all(not path.exists() for path in requests)
    assert download_access.routes()[0]=="fallback" and download_access.prefers_public("fallback")


def test_public_preference_still_tries_a_working_configured_session_when_needed(tmp_path,monkeypatch):
    import shutil
    monkeypatch.delenv("YTDLP_FALLBACK_PROXY",raising=False)
    monkeypatch.setenv("YOUTUBE_COOKIE_FILE","/private/fixture-cookies.txt")
    download_access.record_public_success("direct")
    source=tmp_path/"original.mp4"
    ffmpeg("-f","lavfi","-i","testsrc2=size=160x90:rate=15","-t","2","-an","-c:v","libx264",source)
    calls=[]
    class Client:
        def __init__(self,options):self.options=options
        def __enter__(self):return self
        def __exit__(self,*args):return False
        def download(self,urls):
            calls.append(self.options.get("cookiefile"))
            if not self.options.get("cookiefile"):
                self.options["logger"].warning("Sign in to confirm you're not a bot")
                raise PipelineError("Login required")
            target=Path(self.options["outtmpl"].replace("%(ext)s","mp4"))
            shutil.copyfile(source,target)
    result=youtube.download_excerpt({"id":"abcdefghijk","duration":2},0,2,tmp_path/"clip.mp4",ydl_factory=Client)
    assert calls==[None,"/private/fixture-cookies.txt"]
    assert duration(result)==pytest.approx(2,abs=.1)
    assert read_json(result.with_suffix(".acquisition.json"))["session"]=="configured"
    assert not download_access.prefers_public("direct")

def test_explicit_session_profiles_remain_distinct_after_a_public_success(monkeypatch):
    monkeypatch.setenv("YOUTUBE_COOKIE_FILE","/private/fixture-cookies.txt")
    download_access.record_public_success("direct")
    assert "cookiefile" not in youtube._options("direct")
    assert "cookiefile" not in youtube._options("direct",True)
    assert youtube._options("direct",False)["cookiefile"]=="/private/fixture-cookies.txt"

def test_direct_transfer_can_replace_an_older_fallback_preference(monkeypatch):
    monkeypatch.setenv("YTDLP_FALLBACK_PROXY","http://127.0.0.1:40001")
    download_access.record_route_success("fallback")
    download_access.record_route_success("direct")
    assert download_access.routes()==["direct","fallback"]
