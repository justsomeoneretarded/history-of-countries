"""Actual YouTube transfers with production and Top10-style transport settings."""
import json,os,re,shutil
from pathlib import Path
import yt_dlp
from yt_dlp.utils import download_range_func
from history_of_countries import youtube,download_access
from history_of_countries.core import ffmpeg,probe,save_json,read_json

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
    if os.getenv("DOWNLOAD_DISCOVERY_INTEGRATION")=="true":return discovery_transfers()
    if os.getenv("DOWNLOAD_COLD_PRODUCTION_ONLY")=="true":return cold_production()
    root=Path("work/footage/download-probe");root.mkdir(parents=True,exist_ok=True)
    sources=os.getenv("DOWNLOAD_SOURCE_IDS","BiFLANpidUc,PJnJsHP2bzY").split(",")
    if not all(re.fullmatch(r"[A-Za-z0-9_-]{11}",ident) for ident in sources):
        raise ValueError("Use YouTube video IDs")
    rows=[];production=[]
    for ident in sources:
        source_info=None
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
                    source_info={k:info.get(k) for k in ("id","title","duration")}
                except Exception as exc:
                    row.update(status="unavailable",reason=youtube.download_failure_reason(exc),error_type=type(exc).__name__)
                row["diagnostics"]=sorted(logger.flags)
                rows.append(row);save_json(root/"transport-profiles.json",{"results":rows})
                print("DOWNLOAD_PROFILE "+json.dumps(row),flush=True)
                for path in root.glob(prefix.name+".*"):path.unlink(missing_ok=True)
                for path in root.glob(prefix.name+"*.part*"):path.unlink(missing_ok=True)
                if row["status"]=="downloaded":break
        if source_info:
            cases=[("production_download_excerpt",min(20.,float(source_info["duration"])))]
            if os.getenv("DOWNLOAD_ESTIMATED_PREVIEW")=="true":cases.append(("estimated_length_preview",210.))
            for label,end in cases:
                row={"source_id":ident,"method":label,"requested_seconds":end,
                     "source_duration":source_info.get("duration")}
                try:
                    final=root/(ident+"-"+label+".mp4")
                    supplied={**source_info,"duration":210.,"duration_is_estimated":True} if label=="estimated_length_preview" else source_info
                    height=360 if float(source_info["duration"])>3600 else 1080
                    youtube.download_excerpt(supplied,0.,end,final,height=height,ydl_factory=yt_dlp.YoutubeDL)
                    meta=probe(final);stream=next(s for s in meta["streams"] if s["codec_type"]=="video")
                    acquisition=read_json(final.with_suffix(".acquisition.json"))
                    row.update(status="downloaded",seconds=float(meta["format"]["duration"]),
                        width=stream["width"],height=stream["height"],
                        acquisition={k:acquisition.get(k) for k in ("method","route","range_error","end","requested_end")})
                except Exception as exc:
                    row.update(status="unavailable",reason=youtube.download_failure_reason(exc),error_type=type(exc).__name__)
                production.append(row);save_json(root/"production-excerpts.json",{"results":production})
                print("PRODUCTION_EXCERPT "+json.dumps(row),flush=True)
    success=sum(any(r["source_id"]==ident and r["status"]=="downloaded" for r in rows) for ident in sources)
    print("DOWNLOAD_PROFILE_SUMMARY "+json.dumps({"sources_downloaded":success,"sources_tested":len(sources)}),flush=True)
    production_success=sum(row["status"]=="downloaded" for row in production)
    production_expected=len(sources)*(2 if os.getenv("DOWNLOAD_ESTIMATED_PREVIEW")=="true" else 1)
    print("PRODUCTION_EXCERPT_SUMMARY "+json.dumps({"downloaded":production_success,"tested":production_expected,"sources_tested":len(sources)}),flush=True)
    if success<len(sources) or production_success<production_expected:raise RuntimeError("Some source or production excerpt transfers remain unavailable; see safe diagnostics")

def cold_production():
    """Exercise the real downloader before any profile/metadata warm-up."""
    root=Path("work/footage/download-probe");root.mkdir(parents=True,exist_ok=True)
    sources=os.getenv("DOWNLOAD_SOURCE_IDS","").split(",")
    if not sources or not all(re.fullmatch(r"[A-Za-z0-9_-]{11}",ident) for ident in sources):
        raise ValueError("Use source video IDs")
    rows=[]
    for ident in sources:
        end=210. if os.getenv("DOWNLOAD_ESTIMATED_PREVIEW")=="true" else 20.
        row={"source_id":ident,"method":"cold_production_download_excerpt","requested_seconds":end}
        try:
            target=root/(ident+"-cold.mp4")
            youtube.download_excerpt({"id":ident,"duration":end,"duration_is_estimated":True},
                0.,end,target,ydl_factory=yt_dlp.YoutubeDL)
            meta=probe(target)
            row.update(status="downloaded",seconds=float(meta["format"]["duration"]),
                acquisition=read_json(target.with_suffix(".acquisition.json")))
        except Exception as exc:
            row.update(status="unavailable",reason=youtube.download_failure_reason(exc),error_type=type(exc).__name__)
        rows.append(row);save_json(root/"cold-production.json",{"results":rows})
        print("COLD_PRODUCTION_EXCERPT "+json.dumps(row),flush=True)
    passed=sum(row["status"]=="downloaded" for row in rows)
    print("COLD_PRODUCTION_SUMMARY "+json.dumps({"downloaded":passed,"tested":len(sources)}),flush=True)
    if passed!=len(sources):raise RuntimeError("Cold production transfers failed; see safe diagnostics")

def discovery_transfers():
    """Live search-to-acquisition plumbing; no editorial AI decision or final film."""
    from history_of_countries.footage_search import Limits
    root=Path("work/footage/download-probe");root.mkdir(parents=True,exist_ok=True)
    sources=os.getenv("DOWNLOAD_SOURCE_IDS","").split(",")
    if not sources or not all(re.fullmatch(r"[A-Za-z0-9_-]{11}",ident) for ident in sources):
        raise ValueError("Use source video IDs")
    script={"title":"Historical documentary footage","scenes":[{
        "scene_id":1,"narration":"Historical people, armies and places provide context for this documentary.",
        "date_label":"Historical context","location":"","asset_search_term":"historical archive footage"}]}
    def transport_only(api,info,scenes,directory,download):
        preview=download(info,0.,210.,Path(directory)/(info["id"]+"-transport-preview.mp4"))
        seconds=float(probe(preview)["format"]["duration"])
        return {"source_id":info["id"],"mode":"transport_test_only_no_editorial_inspection",
            "segments":[{"scene_id":"1","start":0.,"end":min(210.,seconds),
                "observed":"Unreviewed source acquired only to verify transport plumbing",
                "narration_anchor":"","presentation":"transport_test_only","relation":"general_context"}]}
    report=youtube.discover(script,root/"discovery",urls=[
        "https://www.youtube.com/watch?v="+ident for ident in sources],
        limits=Limits(max_queries=1,results_per_query=2,metadata_limit=len(sources),
            review_limit=len(sources),max_clips=len(sources),search_seconds=60,total_seconds=600),
        reviewer=transport_only)
    rows=[{"source_id":a["acquisition"].get("source_id"),"seconds":a["duration_seconds"],
        "acquisition":a["acquisition"]} for a in report["assets"]]
    result={"scope":"Actual production discovery, one public search, route retries and acquired video; no Gemini or editorial inspection",
        "results":rows,"summary":report["summary"]}
    save_json(root/"discovery-transfers.json",result)
    print("DISCOVERY_TRANSFER_SUMMARY "+json.dumps(result),flush=True)
    if {r["source_id"] for r in rows}!=set(sources):
        raise RuntimeError("Search-to-download production transfer failed; see safe diagnostics")

if __name__=="__main__":run()
