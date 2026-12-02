"""Actual YouTube transfers with production and Top10-style transport settings."""
import json,os,re,shutil
from pathlib import Path
import yt_dlp
from yt_dlp.utils import download_range_func
from history_of_countries import youtube,download_access
from history_of_countries.core import ffmpeg,probe,save_json

class SafeLog:
    def __init__(self):self.flags=set()
    def debug(self,message):pass
    def warning(self,message):
        text=str(message).casefold()
        for name,pattern in {
            "authentication_required":r"sign in|not a bot|login required",
            "challenge_failed":r"challenge.*fail|signature.*fail|nsig.*fail|javascript.*runtime",
            "po_token":r"po.token|proof.of.origin",
            "cookies_invalid":r"cookie.*(?:expired|invalid|no longer)|account.*cookie",
            "client_unsupported":r"client.*(?:unsupported|not support)|skipping.*client",
            "no_formats":r"no video formats|no downloadable|requested format",
            "http_403":r"403|forbidden","rate_limited":r"429|too many requests",
            "proxy_protocol_unsupported":r"does not support SOCKS|unsupported proxy protocol"
        }.items():
            if re.search(pattern,text):self.flags.add(name)
    def error(self,message):self.warning(message)

def run():
    root=Path("work/footage/download-probe");root.mkdir(parents=True,exist_ok=True)
    sources=os.getenv("DOWNLOAD_SOURCE_IDS","BiFLANpidUc,PJnJsHP2bzY").split(",")
    if not all(re.fullmatch(r"[A-Za-z0-9_-]{11}",ident) for ident in sources):
        raise ValueError("Use YouTube video IDs")
    rows=[]
    for ident in sources:
        for route in download_access.routes():
            for profile in ("production","native_session","native_public"):
                logger=SafeLog()
                if profile=="production":
                    settings=youtube._options(route)
                    settings={**settings,"skip_download":False}
                else:
                    settings=download_access.options({"quiet":True,"no_warnings":False,"noplaylist":True,
                        "js_runtimes":{"node":{}}},route)
                    if profile=="native_public":settings.pop("cookiefile",None)
                prefix=root/(ident+"-"+route+"-"+profile)
                settings.pop("max_filesize",None)
                settings.update({"socket_timeout":10,"retries":0,"extractor_retries":0,"fragment_retries":0,
                    "logger":logger,"format":"bv[height<=720]+ba/b[height<=720]",
                    "outtmpl":str(prefix)+".%(ext)s","merge_output_format":"mp4",
                    "download_ranges":download_range_func(None,[(1,8)]),"force_keyframes_at_cuts":True,
                    "postprocessors":[{"key":"FFmpegVideoRemuxer","preferedformat":"mp4"}]})
                row={"source_id":ident,"route":route,"profile":profile,"transfer_mode":"bounded_source_window"}
                try:
                    with yt_dlp.YoutubeDL(settings) as client:
                        info=client.extract_info("https://www.youtube.com/watch?v="+ident,download=True)
                    source=next(p for p in root.glob(prefix.name+".*") if p.suffix in {".mp4",".webm",".mkv"})
                    final=root/(prefix.name+"-excerpt.mp4")
                    ffmpeg("-ss","0","-i",source,"-t","6","-an","-c:v","libx264","-preset","veryfast",final,timeout=90)
                    meta=probe(final);stream=next(s for s in meta["streams"] if s["codec_type"]=="video")
                    row.update(status="downloaded",seconds=float(meta["format"]["duration"]),
                        width=stream["width"],height=stream["height"],bytes=source.stat().st_size)
                    source.unlink(missing_ok=True)
                except Exception as exc:
                    row.update(status="unavailable",reason=youtube.download_failure_reason(exc),error_type=type(exc).__name__)
                row["diagnostics"]=sorted(logger.flags)
                rows.append(row);save_json(root/"transport-profiles.json",{"results":rows})
                print("DOWNLOAD_PROFILE "+json.dumps(row),flush=True)
                for path in root.glob(prefix.name+".*"):path.unlink(missing_ok=True)
                for path in root.glob(prefix.name+"*.part*"):path.unlink(missing_ok=True)
                if row["status"]=="downloaded":break
    success=sum(any(r["source_id"]==ident and r["status"]=="downloaded" for r in rows) for ident in sources)
    print("DOWNLOAD_PROFILE_SUMMARY "+json.dumps({"sources_downloaded":success,"sources_tested":len(sources)}),flush=True)
    if success<len(sources):raise RuntimeError("Some source transfers remain unavailable; see safe per-profile diagnostics")

if __name__=="__main__":run()
