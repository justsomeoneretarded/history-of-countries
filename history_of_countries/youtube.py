"""Broad YouTube discovery with one source review and comparative ranking."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from dataclasses import replace
import hashlib
import json
import traceback
import os
import re
import shutil
import time
from itertools import islice
from urllib.parse import urlparse,parse_qs,urlencode
from .core import PipelineError,key,read_json,save_json,probe,ffmpeg
from .footage_search import Limits,VERSION,context,related,plan_queries,fair_shortlist
from .gemini import QuotaDeferred
from .footage_review import REVIEW_POLICY
from . import download_access

def video_id(url):
    parsed=urlparse(url)
    host=(parsed.hostname or "").casefold()
    ident=parsed.path.strip("/") if host=="youtu.be" else parse_qs(parsed.query).get("v",[""])[0] if host in {"youtube.com","www.youtube.com","m.youtube.com"} else ""
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}",ident):raise PipelineError("Supply a public YouTube watch URL")
    return ident

def search_url(query):
    # Search all candidate footage without a licence filter.
    return "https://www.youtube.com/results?"+urlencode({"search_query":query})

def reusable(info):
    """Compatibility helper: admission does not screen rights or access."""
    return bool(info.get("id"))

class AccessLog:
    def __init__(self):self.auth_required=False;self.flags=set()
    def debug(self,message):pass
    def warning(self,message):
        text=str(message).casefold()
        for name,pattern in {
            "authentication_required":r"sign in|not a bot|authentication required|login required",
            "cookies_invalid":r"cookie.*(?:expired|invalid|no longer)|account.*cookie",
            "challenge_failed":r"challenge.*fail|signature.*fail|nsig.*fail|javascript.*runtime",
            "po_token":r"po.token|proof.of.origin",
            "client_unsupported":r"client.*(?:unsupported|not support)|skipping.*client",
            "no_formats":r"no video formats|no downloadable|requested format",
            "http_403":r"403|forbidden","rate_limited":r"429|too many requests"
        }.items():
            if re.search(pattern,text):self.flags.add(name)
        self.auth_required="authentication_required" in self.flags
    def error(self,message):self.warning(message)

def _options(route=None,anonymous=None):
    result={"quiet":True,"no_warnings":True,"noplaylist":True,"socket_timeout":30,
            "retries":3,"extractor_retries":1,"format_sort":["res","vcodec:h264"],"skip_download":True,"ignoreerrors":False,
            "ignore_no_formats_error":True,"lazy_playlist":True}
    node=shutil.which("node")
    if node:result["js_runtimes"]={"node":{"path":node}}
    result=download_access.options(result,route or download_access.routes()[0])
    if anonymous is True:result.pop("cookiefile",None)
    elif anonymous is False and os.getenv("YOUTUBE_COOKIE_FILE"):result["cookiefile"]=os.environ["YOUTUBE_COOKIE_FILE"]
    return result

def download_failure_reason(exc):
    """Useful diagnostics without echoing signed URLs, proxies or cookie contents."""
    message=str(exc).casefold()
    if re.search(r"sign in|not a bot|authentication|login required|captcha",message):return "authentication_required"
    if re.search(r"403|forbidden",message):return "http_403"
    if re.search(r"429|too many requests",message):return "rate_limited"
    if re.search(r"requested format|no video formats|no downloadable",message):return "format_unavailable"
    if re.search(r"source exceeds.*duration",message):return "source_duration_budget"
    if re.search(r"byte/time budget|size budget|bounded media|too large|larger than",message):return "source_size_or_time_budget"
    if re.search(r"timed out|timeout",message):return "network_timeout"
    if re.search(r"truncated",message):return "truncated_media"
    if re.search(r"resolution",message):return "resolution_too_low"
    return type(exc).__name__


def transfer_diagnostic(info,route,stage,exc,diagnostics=()):
    """Print categories and code locations, never signed URLs or session values."""
    frames=traceback.extract_tb(exc.__traceback__)
    last=frames[-1] if frames else None
    row={"source_id":info.get("id"),"route":route,"stage":stage,
         "reason":download_failure_reason(exc),"error_type":type(exc).__name__}
    if diagnostics:row["diagnostics"]=sorted(diagnostics)
    if last:row["site"]={"file":Path(last.filename).name,"line":last.lineno,"function":last.name}
    missing=getattr(exc,"name",None)
    if isinstance(missing,str) and re.fullmatch(r"[A-Za-z_]\w*",missing):row["missing_name"]=missing
    print("YOUTUBE_TRANSFER_FAILURE "+json.dumps(row),flush=True)


def download_excerpt(info,start,end,target,height=1080,ydl_factory=None):
    """Retry configured routes and retain safe reasons for each failed attempt."""
    failures=[]
    for route in download_access.routes():
        profiles=([True,False] if download_access.prefers_public(route) else [False,True]) if os.getenv("YOUTUBE_COOKIE_FILE") else [True]
        for anonymous in profiles:
            try:
                path=_download_excerpt_route(info,start,end,target,height,ydl_factory,route,anonymous=anonymous)
                download_access.record_route_success(route)
                if anonymous:download_access.record_public_success(route)
                else:download_access.record_configured_success(route)
                return path
            except Exception as exc:
                transfer_diagnostic(info,route,"public_source_download" if anonymous else "source_download",exc)
                failures.append(route+("/public" if anonymous else "")+":"+download_failure_reason(exc))
    if reusable(info):
        try:
            from .open_footage import youtube_archive_excerpt
            return youtube_archive_excerpt(info,start,end,target)
        except Exception as exc:failures.append("public_archive_copy:"+download_failure_reason(exc))
    raise PipelineError("Public footage download failed ("+", ".join(failures)+")") from None

def _download_excerpt_route(info,start,end,target,height=1080,ydl_factory=None,route="direct",anonymous=False):
    from yt_dlp import YoutubeDL
    from yt_dlp.utils import download_range_func
    from .core import ffmpeg
    target=Path(target);target.parent.mkdir(parents=True,exist_ok=True)
    if target.exists():
        try:
            meta=probe(target)
            stream=next((row for row in meta["streams"] if row.get("codec_type")=="video"),None)
            if float(meta["format"]["duration"])>0 and stream is not None:return target
        except (PipelineError,ValueError,KeyError):pass
        target.unlink(missing_ok=True)
    factory=ydl_factory or YoutubeDL
    if ydl_factory is None:
        # Register providers once before parallel searches; plugin loading is not thread-safe.
        with factory(_options()):
            pass  # Constructor initializes plugins; no source or access request.
    # Only source pictures are used; avoid downloading audio that editing discards.
    selector=lambda cap:f"bv[height<={cap}]/b[height<={cap}]"
    settings={**_options(route,anonymous),"skip_download":False,"no_warnings":False,"format":selector(height),
              "outtmpl":str(target.with_suffix(".%(ext)s")),"merge_output_format":"mp4",
              "download_ranges":download_range_func(None,[(start,end)]),"force_keyframes_at_cuts":True,
              "external_downloader_args":{"ffmpeg_i":["-rw_timeout","15000000"]}}
    access=AccessLog();settings["logger"]=access
    method="range_download";range_error=None
    try:
        if str(settings.get("proxy","")).startswith(("socks5://","socks5h://")):
            raise PipelineError("SOCKS routes use native downloading followed by local cutting")
        with factory(settings) as ydl:ydl.download(["https://www.youtube.com/watch?v="+info["id"]])
        actual=next((p for p in target.parent.glob(target.stem+".*") if p.suffix in {".mp4",".webm",".mkv"} and p.stat().st_size>0),None)
        if actual is None:raise PipelineError("YouTube did not produce an excerpt")
        if actual.stat().st_size>180*1024*1024:raise PipelineError("Excerpt exceeded the local size budget")
        if actual!=target:
            ffmpeg("-i",actual,"-an","-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p",target,timeout=180)
            actual.unlink()
        meta=probe(target)
        if float(meta["format"]["duration"])<=0:raise PipelineError("Range excerpt has no playable duration")
    except Exception as exc:
        transfer_diagnostic(info,route,"range_download",exc,access.flags)
        if access.auth_required:raise PipelineError("YouTube requested authentication on this runner; download not attempted further") from None
        range_error=type(exc).__name__
        # yt-dlp's native whole-file path can work when FFmpeg HTTP range requests fail.
        # Bound duration, bytes and elapsed download time independently.
        if not float(info.get("duration") or 0)>0:
            raise PipelineError("Range download unavailable; source exceeds whole-file fallback duration") from None
        target.unlink(missing_ok=True)
        cache=target.parent.parent/"source-cache";cache.mkdir(parents=True,exist_ok=True)
        source=next((p for p in cache.glob(info["id"]+".*") if p.suffix in {".mp4",".webm",".mkv"} and p.stat().st_size>0),None)
        if source is None:
            begun=time.monotonic()
            def bounded_progress(event):
                if event.get("downloaded_bytes",0)>800_000_000 or time.monotonic()-begun>300:
                    raise PipelineError("Whole-source fallback exceeded its byte/time budget")
            whole={**_options(route,anonymous),"skip_download":False,"no_warnings":False,"logger":access,"format":selector(min(height,1080)),
                   "outtmpl":str(cache/(info["id"]+".%(ext)s")),"merge_output_format":"mp4",
                   "max_filesize":800_000_000,"progress_hooks":[bounded_progress],
                   "postprocessors":[{"key":"FFmpegVideoRemuxer","preferedformat":"mp4"}],
                   "fragment_retries":3,"concurrent_fragment_downloads":1}
            with factory(whole) as ydl:ydl.download(["https://www.youtube.com/watch?v="+info["id"]])
            source=next((p for p in cache.glob(info["id"]+".*") if p.suffix in {".mp4",".webm",".mkv"} and p.stat().st_size>0),None)
        if source is None or source.stat().st_size>800_000_000:
            raise PipelineError("Whole-source fallback did not produce bounded media")
        ffmpeg("-ss",str(start),"-i",source,"-t",str(end-start),"-an","-c:v","libx264",
               "-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-movflags","+faststart",target,timeout=180)
        method="native_whole_download_then_local_cut"
    meta=probe(target)
    stream=next((s for s in meta["streams"] if s.get("codec_type")=="video"),None)
    if stream is None:raise PipelineError("Excerpt has no decodable video")
    if float(meta["format"]["duration"])<=0:raise PipelineError("Downloaded excerpt has no playable duration")
    if int(stream.get("width",0))<=0 or int(stream.get("height",0))<=0:raise PipelineError("Excerpt has no decodable video frames")
    save_json(target.with_suffix(".acquisition.json"),{"method":method,"range_error":range_error,
              "source_id":info["id"],"start":start,"end":min(end,start+float(meta["format"]["duration"])),
              "requested_end":end,"route":route,"session":"configured" if settings.get("cookiefile") else "public"})
    return target

def isolated_download_excerpt(info,start,end,target,height=1080):
    """Keep hundreds of public searches out of each source's player/session state."""
    import subprocess,sys,uuid
    target=Path(target);target.parent.mkdir(parents=True,exist_ok=True)
    request=target.parent/("download-"+uuid.uuid4().hex+".json")
    save_json(request,{"info":{k:info.get(k) for k in ("id","title","duration")},
        "start":start,"end":end,"target":str(target.resolve()),"height":height,
        "preferred_route":download_access.routes()[0],
        "public_routes":[route for route in download_access.routes() if download_access.prefers_public(route)]})
    try:
        try:
            result=subprocess.run([sys.executable,"-m","history_of_countries.youtube","--download-request",str(request)],
                timeout=min(900,max(240,(end-start)*3+120)))
        except subprocess.TimeoutExpired:
            raise PipelineError("Isolated source download exceeded its time budget") from None
        if result.returncode or not target.is_file():
            raise PipelineError("Isolated source download failed; see safe transfer diagnostics")
        metadata=probe(target)
        if float(metadata["format"]["duration"])<=0 or not any(s.get("codec_type")=="video" for s in metadata["streams"]):
            raise PipelineError("Isolated source download produced no playable frames")
        acquisition=read_json(target.with_suffix(".acquisition.json"))
        download_access.record_route_success(acquisition["route"])
        if acquisition.get("session")=="public":download_access.record_public_success(acquisition["route"])
        else:download_access.record_configured_success(acquisition["route"])
        return target
    finally:
        request.unlink(missing_ok=True)

def download_worker(request):
    """Fresh yt-dlp/player state and a private copy of the configured session."""
    import tempfile
    from yt_dlp import YoutubeDL
    with tempfile.TemporaryDirectory(prefix="countries-download-",dir=os.getenv("RUNNER_TEMP")) as directory:
        cookie=os.getenv("YOUTUBE_COOKIE_FILE")
        if cookie:
            private=Path(directory)/"cookies.txt";shutil.copy2(cookie,private)
            os.environ["YOUTUBE_COOKIE_FILE"]=str(private)
        if request.get("preferred_route")=="fallback":download_access.record_route_success("fallback")
        for route in request.get("public_routes",[]):download_access.record_public_success(route)
        return download_excerpt(request["info"],request["start"],request["end"],request["target"],
            height=request["height"],ydl_factory=YoutubeDL)

class WindowDownloads:
    """Reuse acquired source windows; this performs no additional editorial review."""
    def __init__(self,fetch):
        self.fetch=fetch;self.windows=[]

    def __call__(self,info,start,end,target,height=1080):
        target=Path(target)
        for row in self.windows:
            if (row["source_id"]!=info["id"] or row["requested_height"]<height
                or start<row["start"]-.001 or end>row["end"]+.001 or not row["path"].is_file()):continue
            source=row["path"]
            if source.resolve()==target.resolve():return source
            target.parent.mkdir(parents=True,exist_ok=True)
            try:
                ffmpeg("-ss",str(max(0,start-row["start"])),"-i",source,"-t",str(end-start),
                    "-map","0:v:0","-an","-c:v","libx264","-preset","veryfast","-crf","18",
                    "-pix_fmt","yuv420p","-movflags","+faststart",target,timeout=180)
                measured_length=float(probe(target)["format"]["duration"])
                if measured_length<=0:raise PipelineError("Saved source interval has no playable duration")
                sidecar=source.with_suffix(".acquisition.json")
                acquisition=read_json(sidecar) if sidecar.exists() else {}
                save_json(target.with_suffix(".acquisition.json"),{**acquisition,
                    "method":"reviewed_source_window_local_cut","original_method":acquisition.get("method"),
                    "source_id":info["id"],"start":start,"end":min(end,start+measured_length),"requested_end":end,
                    "window_start":row["start"],"window_end":row["end"]})
                return target
            except (PipelineError,OSError,ValueError,KeyError):
                target.unlink(missing_ok=True)
        result=Path(self.fetch(info,start,end,target,height=height))
        length=float(probe(result)["format"]["duration"])
        self.windows.append({"source_id":info["id"],"start":start,"end":min(end,start+length),
            "path":result,"requested_height":height})
        return result

def check_access(factory,urls=()):
    """Test several actual public sources; one video cannot establish a route-wide block."""
    blocked=False
    probes=list(dict.fromkeys(urls))[:3] or ["https://www.youtube.com/watch?v=aqz-KE-bpKQ"]
    for route in download_access.routes():
        for test_url in probes:
            log=AccessLog();raw=None
            try:
                with factory({**_options(route),"logger":log}) as ydl:raw=ydl.extract_info(test_url,download=False)
            except Exception as exc:
                blocked=blocked or bool(re.search(r"confirm you.re not a bot|sign in",str(exc),re.I))
            blocked=blocked or log.auth_required
            if not log.auth_required and isinstance(raw,dict) and any(f.get("url") for f in (raw.get("formats") or [])):
                download_access.record_route_success(route)
                return {"status":"available","route":route}
    return {"status":"authentication_required" if blocked else "unknown","route":None}

def cached_source_windows(directory):
    """Recover local source bytes independently of any old editorial labels."""
    found={}
    for path in sorted((Path(directory)/"clips").glob("youtube-*.mp4")):
        match=re.fullmatch(r"youtube-([A-Za-z0-9_-]{11})-(\d+)-(\d+)",path.stem)
        if not match:continue
        ident,a,b=match.groups();a,b=int(a)/1000,int(b)/1000
        try:
            measured=probe(path);length=float(measured["format"]["duration"])
            if b<=a or length<=0:continue
            row={"path":str(path.resolve()),"start":a,"end":min(b,a+length),
                 "sha256":hashlib.sha256(path.read_bytes()).hexdigest()}
            found.setdefault(ident,[]).append(row)
        except (PipelineError,OSError,ValueError,KeyError,TypeError):continue
    return found

def research_queue(metadata,previous,script):
    """Advance through a restored research pool rather than its same top sources."""
    if not isinstance(previous,dict) or previous.get("script_fingerprint")!=key(script) or previous.get("source_review_policy")!=REVIEW_POLICY:
        return list(metadata),[],set()
    reports={row.get("source_id"):row for row in previous.get("inspection_reports",[]) if isinstance(row,dict)}
    acquired=set()
    for asset in previous.get("assets",[]):
        try:acquired.add(video_id(asset.get("original_source_url") or asset["source_url"]))
        except (KeyError,TypeError,PipelineError):pass
    failed={row.get("video_id") for row in previous.get("provider_status",[]) if row.get("status")=="unavailable" and row.get("stage")=="video_inspection"}
    fresh=[item for item in metadata if item["id"] not in reports and item["id"] not in failed]
    retry=[item for item in metadata if (item["id"] in failed) or (item["id"] in reports and item["id"] not in acquired and reports[item["id"]].get("segments"))]
    return fresh,retry,set(reports)

def discover(script,directory,urls=(),max_queries=None,max_clips=None,ydl_factory=None,api=None,limits=None,reviewer=None,access_urls=(),previous=None):
    from yt_dlp import YoutubeDL
    from .footage_review import inspect
    from .media_api import MediaAPI
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    limits=limits or Limits.environment()
    if max_queries is not None:limits=replace(limits,max_queries=max_queries)
    if max_clips is not None:limits=replace(limits,max_clips=max_clips)
    factory=ydl_factory or YoutubeDL
    if api is None and (os.getenv("GEMINI_API") or os.getenv("GEMINI_API_KEY")):
        api=MediaAPI(directory.parent.parent/"gemini")
    recovered=cached_source_windows(directory)
    started=time.monotonic();deadline=started+limits.total_seconds
    route_check={"status":"not_run","route":"per_candidate_download"}
    queries,plan=plan_queries(api,script,directory,limits)
    assets=[];assignments={};status=[];candidates={};metadata=[];reviews=[]
    counters={"planned_queries":len(queries),"attempted_queries":0,"cached_queries":0,"search_result_rows":0,
              "unique_candidates":0,"metadata_inspected":0,"preflight_status":route_check["status"],"access_route":route_check.get("route"),"eligible_candidates":0,
              "video_reviews_started":0,"video_reviews_completed":0,
              "cached_source_windows":sum(len(rows) for rows in recovered.values())}
    def checkpoint():
        summary={**counters,"accepted_clips":len(assets),
                 "accepted_seconds":round(sum(a.get("duration_seconds",0) for a in assets),2),
                 "scenes_with_footage":len(assignments),"total_scenes":len(script["scenes"]),
                 "capacity_results":plan["capacity_results"],"legacy_capacity_results":15,
                 "elapsed_seconds":round(time.monotonic()-started,1),
                 "uncovered_scene_ids":[str(s["scene_id"]) for s in script["scenes"] if not assignments.get(str(s["scene_id"]))],
                 "error_counts":dict(Counter(row.get("reason","") for row in status if row.get("status")=="unavailable"))}
        result={"version":VERSION,"source_review_policy":REVIEW_POLICY,"script_fingerprint":key(script),"requested_urls":list(urls),"assets":assets,"scenes":assignments,"provider_status":status,"summary":summary,
                "inspection_reports":reviews,
                "note":"One generous source review selects useful intervals. No licence/access preflight, exact-claim gate or second clip inspection."}
        save_json(directory/"discovery.json",result)
        return result
    options=_options(anonymous=True)
    if ydl_factory is None:
        # yt-dlp plugin loading is process-global. Initialize on the main thread
        # before any public search constructor runs inside the worker pool.
        with factory(options):pass
    def search(row):
        path=directory/"search"/(key(VERSION,row["query"],limits.results_per_query)+".json")
        if path.exists():
            try:
                cached=read_json(path)
                if isinstance(cached,list) and cached and all(isinstance(item,dict) and item.get("id") for item in cached):
                    return row,cached,True,None
            except (OSError,ValueError,TypeError):pass
        last_error=None
        for route in download_access.routes():
            try:
                settings={**_options(route,anonymous=True),"extract_flat":"in_playlist","playlistend":limits.results_per_query}
                with factory(settings) as ydl:
                    raw=ydl.extract_info(search_url(row["query"]),download=False)
                    entries=list(islice((raw or {}).get("entries") or [],limits.results_per_query))
                values=[{k:e.get(k) for k in ("id","title","description","duration","url","channel","uploader")}
                        for e in entries if isinstance(e,dict) and re.fullmatch(r"[A-Za-z0-9_-]{11}",str(e.get("id","")))]
                if values:save_json(path,values)
                else:path.unlink(missing_ok=True)
                return row,values,False,None
            except Exception as exc:last_error=type(exc).__name__
        return row,[],False,last_error
    # Small batches retain scene fairness, checkpoint every response and avoid a request burst.
    failed_streak=0
    with ThreadPoolExecutor(max_workers=limits.workers) as pool:
        for index in range(0,len(queries),limits.workers):
            if time.monotonic()-started>limits.search_seconds or time.monotonic()>deadline:break
            batch=queries[index:index+limits.workers]
            for row,values,cached,error in pool.map(search,batch):
                counters["attempted_queries"]+=1;counters["cached_queries"]+=int(cached)
                counters["search_result_rows"]+=len(values)
                if error:
                    failed_streak+=1
                    status.append({"provider":"YouTube","query":row["query"],"scene_id":row["scene_id"],
                                   "status":"unavailable","reason":error})
                else:
                    failed_streak=0
                    status.append({"provider":"YouTube","query":row["query"],"scene_id":row["scene_id"],
                                   "search_tier":row.get("search_tier","specific"),"query_family":row.get("query_family","subject"),"scene_ids":row.get("scene_ids",[row["scene_id"]]),
                                   "status":"searched","candidate_count":len(values),"cached":cached})
                for item in values:
                    old=candidates.setdefault(item["id"],{**item,"query_scene_ids":[]})
                    for scene_id in row.get("scene_ids",[row["scene_id"]]):
                        if scene_id not in old["query_scene_ids"]:old["query_scene_ids"].append(scene_id)
                counters["unique_candidates"]=len(candidates);checkpoint()
            print(f'YouTube research: {counters["attempted_queries"]}/{len(queries)} queries, {len(candidates)} unique candidates',flush=True)
            if failed_streak>=12:
                status.append({"provider":"YouTube","status":"unavailable","reason":"persistent_search_failure_circuit_breaker"})
                break
    for url in list(urls)[:8]:
        ident=video_id(url)
        candidates.setdefault(ident,{"id":ident,"title":"","query_scene_ids":[str(s["scene_id"]) for s in script["scenes"]]})
    for ident,windows in recovered.items():
        saved=directory/"metadata"/(ident+".json")
        metadata_hint=read_json(saved).get("info",{}) if saved.exists() else {}
        candidates.setdefault(ident,{**metadata_hint,"id":ident,
            "title":metadata_hint.get("title") or "Saved source footage",
            "query_scene_ids":[str(scene["scene_id"]) for scene in script["scenes"]]})
    manual_ids={video_id(url) for url in list(urls)[:8]}
    counters["unique_candidates"]=len(candidates)
    shortlist=fair_shortlist(list(candidates.values()),script,limits.metadata_limit)
    priority_ids=manual_ids|set(recovered)
    shortlist=([candidates[i] for i in sorted(priority_ids)]+[item for item in shortlist if item["id"] not in priority_ids])[:limits.metadata_limit]
    def metadata_for(item):
        # Search metadata is sufficient for source selection. Do not probe players,
        # licensing or formats before trying the actual selected download.
        path=directory/"metadata"/(item["id"]+".json")
        cached=read_json(path).get("info",{}) if path.exists() else {}
        info={**cached,**item}
        info["duration_is_estimated"]=not bool(item.get("duration"))
        info["duration"]=info.get("duration") or cached.get("duration") or 210.
        if item["id"] in recovered:
            info["cached_source_windows"]=recovered[item["id"]]
            info["duration"]=max(float(info["duration"]),max(row["end"] for row in recovered[item["id"]]))
        info["metadata_origin"]="saved_or_public_search"
        save_json(path,{"checked_at":time.time(),"info":info})
        return info,None
    blocked=0;blocked_streak=0
    metadata_started=time.monotonic()
    reserve=min(2100.,max(0.,deadline-metadata_started)*.6)
    metadata_deadline=min(metadata_started+limits.metadata_seconds,deadline-reserve)
    counters["metadata_budget_seconds"]=round(max(0.,metadata_deadline-metadata_started),1)
    with ThreadPoolExecutor(max_workers=limits.workers) as pool:
        for index in range(0,len(shortlist),limits.workers):
            if time.monotonic()>metadata_deadline:
                counters["metadata_stopped_for_review_reserve"]=True
                break
            for info,error in pool.map(metadata_for,shortlist[index:index+limits.workers]):
                counters["metadata_inspected"]+=1
                info["documentary_title"]=script["title"]
                metadata.append(info);counters["eligible_candidates"]+=1
                checkpoint()
    counters["authentication_blocked_candidates"]=0
    if not metadata:return checkpoint()
    from .footage_triage import shortlist as camera_shortlist
    fresh,retry,seen_sources=research_queue(metadata,previous,script)
    counters["previously_reviewed_sources"]=len(seen_sources)
    try:
        ordered,triage=camera_shortlist(api,fresh,script,directory/"triage",limits.review_limit)
    except QuotaDeferred as exc:
        status.append({"provider":"Gemini","status":"unavailable","reason":"local_request_budget_deferred" if exc.source=="local_budget" else "Gemini_free_quota_deferred"})
        return checkpoint()
    # Explicit source URLs are useful curated leads. Inspect their real video
    # even when a metadata-only model omitted them; all visual checks still apply.
    retry=retry[:min(4,limits.review_limit)]
    pinned=[item for item in fresh+retry if item["id"] in manual_ids or item["id"] in recovered]
    chosen=[];chosen_ids=set()
    for item in pinned+ordered+retry:
        if item["id"] not in chosen_ids:chosen.append(item);chosen_ids.add(item["id"])
    ordered=chosen[:limits.review_limit]
    counters["camera_shortlist_count"]=len(ordered)
    counters["camera_shortlist_mode"]=triage.get("mode")
    checkpoint()
    download=WindowDownloads(lambda info,a,b,path,height=1080:
        download_excerpt(info,a,b,path,height,ydl_factory=factory) if ydl_factory is not None
        else isolated_download_excerpt(info,a,b,path,height))
    for ident,windows in recovered.items():
        for row in windows:
            download.windows.append({"source_id":ident,"start":row["start"],"end":row["end"],
                "path":Path(row["path"]),"requested_height":1080})
    review_function=reviewer or inspect
    for info in ordered:
        if len(assets)>=limits.max_clips or time.monotonic()>deadline:break
        shutil.rmtree(directory/"source-cache",ignore_errors=True)
        queried=set(info.get("query_scene_ids",[]))
        matches=[s for s in script["scenes"] if str(s["scene_id"]) in queried or
                 context(info,s,script["title"])["subject_terms"] or context(info,s,script["title"])["contextual_eligible"]]
        matches=sorted(matches,key=lambda s:(
            -int(str(s["scene_id"]) in queried),-context(info,s,script["title"])["score"]))
        if api is None and reviewer is None:
            status.append({"video_id":info["id"],"status":"unavailable","reason":"Gemini video inspection unavailable"});continue
        counters["video_reviews_started"]+=1;checkpoint()
        try:
            reviewed=review_function(api,info,matches,directory/"reviews",download)
            counters["video_reviews_completed"]+=1
            reviews.append(reviewed);checkpoint()
        except QuotaDeferred as exc:
            status.append({"video_id":info["id"],"status":"unavailable","reason":"local_request_budget_deferred" if exc.source=="local_budget" else "Gemini_free_quota_deferred"})
            print("Footage inspection paused; accepted clips and searches preserved: "+str(exc),flush=True);break
        except (PipelineError,ValueError,KeyError,TypeError,OSError) as exc:
            status.append({"video_id":info["id"],"status":"unavailable","reason":type(exc).__name__,"stage":"video_inspection"})
            print("Candidate video inspection failed: "+str(exc)[:240],flush=True);continue
        for segment in reviewed["segments"]:
            if len(assets)>=limits.max_clips or time.monotonic()>deadline:break
            a,b=segment["start"],segment["end"]
            ident="youtube-"+info["id"]+"-"+str(round(a*1000))+"-"+str(round(b*1000))
            try:
                path=download(info,a,b,directory/"clips"/(ident+".mp4"))
                meta=probe(path);stream=next(s for s in meta["streams"] if s["codec_type"]=="video")
                record={"id":ident,"path":str(path.resolve()),"subject":segment["observed"],"title":info["title"],
                        "date":"Historical period and filming date distinguished in inspection metadata",
                        "medium":"video","provider":"YouTube","discovered_via":"YouTube","license":info.get("license") or "Not screened",
                        "license_url":info.get("license_url") or "",
                        "source_url":"https://www.youtube.com/watch?v="+info["id"],
                        "creator":info.get("uploader") or info.get("channel") or "YouTube uploader",
                        "context":segment["observed"]+" Supports: "+segment["narration_anchor"],
                        "source_start_seconds":a,"source_end_seconds":min(b,a+float(meta["format"]["duration"])),"filming_or_upload_date":info.get("upload_date"),
                        "footage_presentation":segment["presentation"],"inspection":segment,"inspection_mode":reviewed["mode"],
                        "width":int(stream["width"]),"height":int(stream["height"]),
                        "acquisition":read_json(path.with_suffix(".acquisition.json")) if path.with_suffix(".acquisition.json").exists() else {},
                        "duration_seconds":min(b-a,float(meta["format"]["duration"])),
                        "sha256":hashlib.sha256(path.read_bytes()).hexdigest()}
                mirror=record["acquisition"].get("mirror")
                if mirror:
                    record["original_source_url"]=record["source_url"]
                    record.update({k:mirror[k] for k in ("source_url","title","creator","license","license_url")})
                    record["provider"]="YouTube source / Internet Archive copy"
                    record["discovered_via"]="YouTube"
                assets.append(record);assignments.setdefault(str(segment["scene_id"]),[]).append(ident)
                status.append({"video_id":info["id"],"status":"available","scene_id":segment["scene_id"],
                               "source_start":a,"source_end":b,"presentation":segment["presentation"]})
                checkpoint()
            except Exception as exc:
                status.append({"video_id":info["id"],"status":"unavailable","reason":type(exc).__name__,"stage":"excerpt_download"})
                print("Selected footage download unavailable: "+str(exc)[:180],flush=True)
    # Keep selected excerpts, not large complete source movies, in Actions artifacts.
    shutil.rmtree(directory/"source-cache",ignore_errors=True)
    result=checkpoint()
    print("YOUTUBE_DEEP_SEARCH "+__import__("json").dumps(result["summary"]),flush=True)
    return result

def reusable_discovery(previous,script,directory):
    """Reuse only this exact script's inspected, unchanged camera excerpts."""
    if previous.get("source_review_policy")!=REVIEW_POLICY:return False
    if previous.get("script_fingerprint")!=key(script) or not previous.get("assets"):return False
    reports={r.get("source_id"):r for r in previous.get("inspection_reports",[])}
    root=Path(directory).resolve()
    try:
        for asset in previous["assets"]:
            path=Path(asset["path"]).resolve()
            if not path.is_relative_to(root) or not path.is_file():return False
            if hashlib.sha256(path.read_bytes()).hexdigest()!=asset.get("sha256"):return False
        return True
    except (KeyError,ValueError,TypeError,OSError,PipelineError):return False

def merge_cached_discovery(current,previous,script,directory):
    """A blocked research retry must not erase previously inspected local clips."""
    if not previous or not reusable_discovery(previous,script,directory):return current
    if current.get("script_fingerprint")!=key(script):return current
    new_ids={asset["id"] for asset in current.get("assets",[])}
    retained=[asset for asset in previous["assets"] if asset["id"] not in new_ids]
    if not retained:return current
    merged={**current,"source_review_policy":REVIEW_POLICY,"assets":list(current.get("assets",[]))+retained,
            "scenes":{ident:list(ids) for ident,ids in current.get("scenes",{}).items()}}
    retained_ids={asset["id"] for asset in retained}
    for ident,ids in previous.get("scenes",{}).items():
        kept=[aid for aid in ids if aid in retained_ids]
        if kept:merged["scenes"][ident]=list(dict.fromkeys(merged["scenes"].get(ident,[])+kept))
    reports={row.get("source_id"):row for row in previous.get("inspection_reports",[])}
    reports.update({row.get("source_id"):row for row in current.get("inspection_reports",[])})
    merged["inspection_reports"]=list(reports.values())
    summary=current.get("summary",{})
    merged["summary"]={**summary,"reused_clips":len(retained),"accepted_clips":len(merged["assets"]),
        "accepted_seconds":round(sum(asset.get("duration_seconds",0) for asset in merged["assets"]),2),
        "scenes_with_footage":len(merged["scenes"]),"total_scenes":len(script["scenes"]),
        "uncovered_scene_ids":[str(scene["scene_id"]) for scene in script["scenes"] if str(scene["scene_id"]) not in merged["scenes"]]}
    print("Preserved "+str(len(retained))+" inspected local excerpts from the same script after research retry.",flush=True)
    return merged


def bounded(script,directory,urls=(),timeout=None):
    """Whole-process deadline includes search, Gemini pacing and download children."""
    import signal,subprocess,sys
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    previous=None
    cached=directory/"discovery.json"
    if cached.exists():
        previous=read_json(cached)
        if os.getenv("YOUTUBE_FORCE_RESEARCH")!="true" and reusable_discovery(previous,script,directory) and previous.get("requested_urls",[])==list(urls):
            print("Reusing inspected camera footage for the same script; hashes and paths verified.",flush=True)
            return previous
    request=directory/"request.json"
    probes=[asset.get("original_source_url") or asset["source_url"] for asset in (previous or {}).get("assets",[])] if previous and reusable_discovery(previous,script,directory) else []
    history=previous if previous and previous.get("script_fingerprint")==key(script) else None
    save_json(request,{"script":script,"urls":list(urls),"access_urls":list(dict.fromkeys(probes))[:3],"previous":history})
    # A failed new attempt must never publish an old country/script discovery.
    save_json(directory/"discovery.json",{"version":VERSION,"script_fingerprint":key(script),
              "assets":[],"scenes":{},"provider_status":[]})
    timeout=timeout or Limits.environment().total_seconds+120
    process=subprocess.Popen([sys.executable,"-m","history_of_countries.youtube","--request",str(request),"--output",str(directory)],
                             start_new_session=True)
    try:
        code=process.wait(timeout=timeout)
        if code==0 and (directory/"discovery.json").exists():
            result=merge_cached_discovery(read_json(directory/"discovery.json"),previous,script,directory)
            save_json(directory/"discovery.json",result)
            return result
        reason="extractor_process_failed"
    except subprocess.TimeoutExpired:
        os.killpg(process.pid,signal.SIGTERM)
        try:process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid,signal.SIGKILL);process.wait()
        reason="whole_discovery_deadline"
    shutil.rmtree(directory/"source-cache",ignore_errors=True)
    path=directory/"discovery.json"
    result=read_json(path) if path.exists() else {"assets":[],"scenes":{},"provider_status":[]}
    result["provider_status"].append({"provider":"YouTube","status":"unavailable","reason":reason})
    result=merge_cached_discovery(result,previous,script,directory)
    save_json(path,result);return result

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--download-request",type=Path)
    parser.add_argument("--request",type=Path)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    if args.download_request:
        try:download_worker(read_json(args.download_request))
        except (PipelineError,OSError,ValueError,KeyError) as exc:
            print("Isolated transfer stopped: "+type(exc).__name__+"; see safe transfer diagnostics.",flush=True)
            raise SystemExit(1) from None
    else:
        if not args.request or not args.output:parser.error("--request and --output are required for discovery")
        request=read_json(args.request);discover(request["script"],args.output,request.get("urls",[]),access_urls=request.get("access_urls",[]),previous=request.get("previous"))
