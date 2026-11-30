"""Direct reusable archive movies and Commons videos; inspect actual camera footage."""
from pathlib import Path
from urllib.parse import quote,urlparse,urlsplit,urlunsplit,parse_qsl,urlencode
import hashlib
import os
import html
import re
import time
import requests
from .core import ROOT,PipelineError,key,read_json,save_json,probe,ffmpeg
from .footage_search import context,source_priority,scene_review_order,words,PLACE_WORDS,country,dated_event_evidence,subject_queries,contextual_queries
from .footage_review import inspect,validate_segments,REVIEW_POLICY
from .gemini import QuotaDeferred

MAX_BYTES=800_000_000
UA="HistoryOfCountries/2.1 (https://github.com/justsomeoneretarded/history-of-countries; documentary media)"

def clean(value):
    return " ".join(html.unescape(re.sub(r"<[^>]+>"," ",str(value))).split())

def license_record(value):
    text=" ".join(map(str,value)) if isinstance(value,list) else str(value or "")
    if re.search(r"creativecommons\.org/(?:publicdomain/(?:mark|zero)|licenses/publicdomain)",text,re.I):
        return {"license":"Public domain","license_url":text.split()[0]}
    match=re.search(r"https?://creativecommons\.org/licenses/by/(\d\.\d)/?",text,re.I)
    if match:return {"license":"CC BY "+match[1],"license_url":match[0]}
    return None

def archive_rights(metadata):
    """Accept explicit rights declarations even when the archive omitted a URL."""
    for field in ("licenseurl","license","rights","usage"):
        value=metadata.get(field)
        if not value:continue
        rights=license_record(value)
        if rights:return {**rights,"rights_evidence":{"field":field,"value":value}}
        text=" ".join(str(value).strip().casefold().replace("_"," ").split())
        if text in {"public domain","public-domain","publicdomain"}:
            return {"license":"Public domain","license_url":"https://creativecommons.org/publicdomain/mark/1.0/",
                    "rights_evidence":{"field":field,"value":value}}
        if text in {"cc0","cc0 1.0"}:
            return {"license":"CC0","license_url":"https://creativecommons.org/publicdomain/zero/1.0/",
                    "rights_evidence":{"field":field,"value":value}}
        match=re.fullmatch(r"(?:cc by|creative commons attribution)\s+(\d\.\d)",text)
        if match:return {"license":"CC BY "+match[1],"license_url":"https://creativecommons.org/licenses/by/"+match[1]+"/",
                         "rights_evidence":{"field":field,"value":value}}
    return None

def fetch_json(session,url,params,cache):
    if cache.exists():return read_json(cache)
    result=session.get(url,params=params,timeout=(8,25));result.raise_for_status()
    data=result.json();save_json(cache,data);return data

_STREAM_FALLBACK=False
_STREAM_COOLDOWN={}

def stream_file(session,url,target,maximum_bytes=MAX_BYTES,seconds=300):
    global _STREAM_FALLBACK
    from .download_access import fallback_proxy
    if target.exists() and target.stat().st_size:return target
    parsed=urlsplit(url)
    if parsed.hostname in {"upload.wikimedia.org","thumb.wikimedia.org"}:
        query=urlencode([(k,v) for k,v in parse_qsl(parsed.query) if not k.startswith("utm_")])
        url=urlunsplit((parsed.scheme,parsed.netloc,parsed.path,query,parsed.fragment))
    hostname=urlparse(url).hostname
    if time.monotonic()<_STREAM_COOLDOWN.get(hostname,0):
        raise PipelineError("Public media host is cooling down after throttling; retained sources remain usable")
    proxy=fallback_proxy()
    routes=["direct","fallback"] if proxy else ["direct","direct"]
    if proxy and _STREAM_FALLBACK:routes.reverse()
    target.parent.mkdir(parents=True,exist_ok=True);temporary=target.with_suffix(target.suffix+".part")
    for attempt,route in enumerate(routes):
        response=None
        try:
            options={"proxies":{"http":proxy,"https":proxy}} if route=="fallback" else {}
            response=session.get(url,timeout=(8,25),stream=True,**options)
            if response.status_code==429:
                try:delay=max(60,int(response.headers.get("Retry-After","60")))
                except (ValueError,TypeError):delay=60
                if attempt+1==len(routes) or delay>180:
                    _STREAM_COOLDOWN[hostname]=time.monotonic()+delay
                    raise PipelineError("Public media host requested a longer cooldown; this source is deferred")
                response.close()
                print("Open source throttled; respecting a "+str(delay)+" second retry delay.",flush=True)
                time.sleep(delay);continue
            response.raise_for_status()
            if int(response.headers.get("Content-Length","0"))>maximum_bytes:raise PipelineError("Open footage source exceeds byte budget")
            started=time.monotonic();size=0
            with temporary.open("wb") as out:
                for chunk in response.iter_content(65536):
                    size+=len(chunk)
                    if size>maximum_bytes or time.monotonic()-started>seconds:raise PipelineError("Open source download exceeded byte/time budget")
                    out.write(chunk)
            if not size:raise PipelineError("Open source returned an empty video")
            temporary.replace(target)
            if route=="fallback":_STREAM_FALLBACK=True
            return target
        except requests.RequestException:
            if attempt+1==len(routes):raise
        finally:
            if response is not None:response.close()
            temporary.unlink(missing_ok=True)
    raise PipelineError("Open source remained throttled after the bounded retry")

def archive_video_file(files):
    candidates=[]
    for item in files:
        name=str(item.get("name",""))
        if not re.search(r"\.(?:mp4|mpeg|mpg|m4v|ogv|webm|mov)$",name,re.I):continue
        try:size=int(item.get("size") or 0);width=int(item.get("width") or 0);height=int(item.get("height") or 0)
        except (ValueError,TypeError):continue
        if not 0<size<=MAX_BYTES:continue
        try:hint=float(item.get("length") or 0)
        except (ValueError,TypeError):hint=0
        if hint and not 6<=hint<=3600:continue
        efficient=name.casefold().endswith(".mp4") and "512" not in str(item.get("format",""))
        candidates.append(((width*height,height,efficient,-size),item))
    return max(candidates,key=lambda row:row[0])[1] if candidates else None

def youtube_archive_excerpt(info,start,end,target):
    """Use a separately public, explicitly reusable archive copy of the same work."""
    ident=str(info.get("id",""))
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}",ident):raise PipelineError("Invalid public source ID")
    target=Path(target);target.parent.mkdir(parents=True,exist_ok=True)
    root=target.parent.parent/"source-cache";root.mkdir(parents=True,exist_ok=True)
    archive_id="youtube-"+ident
    session=requests.Session();session.headers.update({"User-Agent":UA})
    data=fetch_json(session,"https://archive.org/metadata/"+archive_id,None,root/(archive_id+".json"))
    metadata=data.get("metadata",{});rights=archive_rights(metadata)
    if not rights:raise PipelineError("Public archive copy has no explicit reusable rights declaration")
    chosen=archive_video_file(data.get("files",[]))
    if not chosen:raise PipelineError("Public archive copy has no movie within byte/time limits")
    source=stream_file(session,"https://archive.org/download/"+archive_id+"/"+quote(chosen["name"],safe="/"),
        root/(archive_id+Path(chosen["name"]).suffix))
    measured=probe(source);stream=next((s for s in measured["streams"] if s.get("codec_type")=="video"),{})
    if int(stream.get("width",0))<480 or int(stream.get("height",0))<270:
        raise PipelineError("Public archive copy resolution is below 480 by 270")
    if float(measured["format"]["duration"])+.05<end:raise PipelineError("Public archive copy does not contain the requested interval")
    ffmpeg("-ss",str(start),"-i",source,"-t",str(end-start),"-an","-c:v","libx264",
           "-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-movflags","+faststart",target,timeout=180)
    creator=metadata.get("creator") or "Creator identified on archive page"
    if isinstance(creator,list):creator=" / ".join(map(str,creator))
    record={"method":"public_archive_copy_then_local_cut","source_id":ident,"start":start,"end":end,
            "mirror":{"source_url":"https://archive.org/details/"+archive_id,"title":clean(metadata.get("title",info.get("title",ident))),
                      "creator":clean(creator),**rights}}
    save_json(target.with_suffix(".acquisition.json"),record)
    return target

def archive_seeds(script):
    if "ethiop" not in script["title"].casefold():return {}
    path=ROOT/"assets/footage/catalog.json";result={}
    if not path.exists():return result
    for row in read_json(path):
        parsed=urlparse(row.get("source_url",""))
        if parsed.hostname!="archive.org" or not parsed.path.startswith("/details/"):continue
        ident=parsed.path.split("/")[2]
        item=result.setdefault(ident,{"context":[],"years":set()})
        item["context"].append(row.get("title","")+" "+row.get("context",""))
        item["years"].update(dated_event_evidence({"title":row.get("date","")}))
    leads=ROOT/"assets/footage/archive-leads.json"
    if leads.exists():
        for row in read_json(leads):
            item=result.setdefault(row["identifier"],{"context":[],"years":set()})
            item["context"].append(row["context"])
            item["years"].update(y for y in row.get("depicted_years",[]) if type(y) is int and 1<=y<=2100)
            if row.get("review_windows"):item["review_windows"]=row["review_windows"]
    return {ident:{"context":" ".join(v["context"]),"years":sorted(v["years"]),"review_windows":v.get("review_windows",[])} for ident,v in result.items()}

def archive_candidates(session,script,directory,status,limit=72):
    seeds=archive_seeds(script);rows={ident:{"identifier":ident} for ident in seeds}
    name=country(script["title"])
    aliases=[name]+(["Abyssinia"] if "ethiop" in name.casefold() else [])
    aliases_query=" OR ".join('"'+alias.replace('"',"")+'"' for alias in aliases)
    # Start with primary film collections, before broad results such as modern
    # reposted explainers whose descriptions happen to mention the country.
    queries=[
        "mediatype:movies AND (collection:universal_newsreels OR collection:prelinger) AND ("+aliases_query+")",
        "mediatype:movies AND licenseurl:* AND ("+" OR ".join('title:"'+alias.replace('"',"")+'"' for alias in aliases)+")",
        "mediatype:movies AND licenseurl:* AND ("+aliases_query+")",
    ]
    order=scene_review_order(script);by_id={str(s["scene_id"]):s for s in script["scenes"]}
    # Short subject aliases rather than conjunctions of unrelated names.
    for ident in order:
        for term in subject_queries(by_id[ident],script["title"])[:2]:
            tokens=re.findall(r"[A-Za-z0-9]+",term)
            query="mediatype:movies AND "+" AND ".join('"'+token+'"' for token in tokens if len(token)>2 or token.isdigit())
            if query not in queries:queries.append(query)
        if len(queries)>=28:break
    search_groups=[]
    for query in queries:
        try:
            data=fetch_json(session,"https://archive.org/advancedsearch.php",
                {"q":query,"output":"json","rows":12,"fl[]":["identifier","title","description","licenseurl","date"]},
                directory/"search"/(key(query)+".json"))
            found=data.get("response",{}).get("docs",[])
            search_groups.append(found)
            for row in found:
                ident=row.get("identifier")
                if isinstance(ident,str) and re.fullmatch(r"[A-Za-z0-9_.-]+",ident):rows.setdefault(ident,row)
            status.append({"provider":"Internet Archive","status":"searched","query":query,"candidates":len(found)})
        except (requests.RequestException,ValueError) as exc:
            status.append({"provider":"Internet Archive","status":"unavailable","reason":type(exc).__name__})
    # Preserve curated leads, then spread metadata access across search groups.
    # A long general-country result page must not consume every subject's slots.
    ordered=list(seeds);seen=set(ordered)
    for index in range(max((len(group) for group in search_groups),default=0)):
        for group in search_groups:
            if index>=len(group):continue
            ident=group[index].get("identifier")
            if ident in rows and ident not in seen:ordered.append(ident);seen.add(ident)
    ordered.extend(ident for ident in rows if ident not in seen)
    result=[]
    for ident in ordered[:limit]:
        row=rows[ident]
        try:
            data=fetch_json(session,"https://archive.org/metadata/"+quote(ident,safe=""),None,directory/"metadata"/(ident+".json"))
            meta=data.get("metadata",{});rights=archive_rights(meta)
            if not rights:continue
            title=clean(meta.get("title",ident));description=clean(meta.get("description",""))
            if source_priority({"title":title,"description":description})<=-100:continue
            chosen=archive_video_file(data.get("files",[]))
            if not chosen:continue
            years=seeds.get(ident,{}).get("years",[])
            # Explicit retrospective titles distinguish publication year from the event.
            retro=re.search(r"\b(\d{1,3}) years ago\b",title,re.I)
            dates=dated_event_evidence({"title":title})
            if not years and retro and dates:years=[max(dates)-int(retro[1])]
            description=seeds.get(ident,{}).get("context","")+" "+description
            result.append({"id":"archive-"+ident,"provider":"Internet Archive","title":title,"description":description,
                "source_url":"https://archive.org/details/"+ident,
                "download_url":"https://archive.org/download/"+quote(ident,safe="")+"/"+quote(chosen["name"],safe="/"),
                "original_source_url":"https://www.youtube.com/watch?v="+ident.removeprefix("youtube-") if re.fullmatch(r"youtube-[A-Za-z0-9_-]{11}",ident) else None,
                "curated_source":ident in seeds,"creator":clean(meta.get("creator") or meta.get("collection") or "Creator identified on source page"),
                "upload_date":meta.get("date"),"depicted_years":years,"source_extension":Path(chosen["name"]).suffix,
                "source_duration_hint":chosen.get("length"),
                "guided_windows":seeds.get(ident,{}).get("review_windows",[]),
                "guidance_version":key("curated-source-windows-v2",seeds.get(ident)) if seeds.get(ident,{}).get("review_windows") else None,
                "guided_review_version":key("curated-source-windows-v2",seeds.get(ident)) if seeds.get(ident,{}).get("review_windows") else "archive-audio-guidance-v1",**rights})
        except (requests.RequestException,ValueError,KeyError,TypeError) as exc:
            status.append({"provider":"Internet Archive","source_id":ident,"status":"unavailable","reason":type(exc).__name__})
    return result

def commons_candidates(session,script,directory,status):
    result={};order=scene_review_order(script);by_id={str(s["scene_id"]):s for s in script["scenes"]}
    used=set();queries=[]
    # Search every chapter's subject before allowing scenery to fill the list.
    for index in range(2):
        for ident in order:
            terms=subject_queries(by_id[ident],script["title"])
            if index<len(terms):queries.append(terms[index])
    scenic=[]
    for ident in order:
        scenic.extend(contextual_queries(by_id[ident],script["title"])[:1])
    primary=list(dict.fromkeys(queries))[:28]
    planned=primary+list(dict.fromkeys(scenic))[:8]
    for term in planned:
        query=" ".join(term.split())+" filetype:video"
        if query in used:continue
        used.add(query)
        params={"action":"query","format":"json","formatversion":2,"generator":"search","gsrsearch":query,
                "gsrnamespace":6,"gsrlimit":5,"prop":"imageinfo","iiprop":"url|size|mime|extmetadata"}
        try:
            raw=fetch_json(session,"https://commons.wikimedia.org/w/api.php",params,directory/"search"/(key(params)+".json"))
            pages=raw.get("query",{}).get("pages",[])
            for page in pages:
                info=(page.get("imageinfo") or [{}])[0];meta=info.get("extmetadata",{})
                value=lambda k:clean(meta.get(k,{}).get("value",""))
                rights=license_record(value("LicenseUrl"))
                if not rights and ("public domain" in value("LicenseShortName").casefold() or value("LicenseShortName").casefold()=="cc0"):
                    rights={"license":"Public domain","license_url":value("LicenseUrl")}
                if not rights or not str(info.get("mime","")).startswith(("video/","application/ogg")):continue
                if int(info.get("size") or 0)>MAX_BYTES:continue
                url=info.get("url","")
                if urlparse(url).hostname!="upload.wikimedia.org":continue
                aid="commons-video-"+str(page["pageid"])
                result[aid]={"id":aid,"provider":"Wikimedia Commons video","title":clean(page["title"]).removeprefix("File:"),
                    "description":value("ImageDescription"),"source_url":"https://commons.wikimedia.org/?curid="+str(page["pageid"]),
                    "download_url":url,"creator":value("Artist"),"upload_date":value("DateTimeOriginal"),
                    "source_extension":Path(urlparse(url).path).suffix,**rights}
            status.append({"provider":"Wikimedia Commons video","query":query,"status":"searched","candidates":len(pages)})
        except (requests.RequestException,ValueError,KeyError,TypeError) as exc:
            status.append({"provider":"Wikimedia Commons video","query":query,"status":"unavailable","reason":type(exc).__name__})
    return list(result.values())

def store_excerpt(assets,mapping,record):
    """A refreshed inspection replaces the old description of the same bytes."""
    aid=record["id"]
    assets[:]=[asset for asset in assets if asset["id"]!=aid]
    assets.append(record)
    for ident in list(mapping):
        mapping[ident]=[item for item in mapping[ident] if item!=aid]
        if not mapping[ident]:del mapping[ident]
    mapping.setdefault(str(record["inspection"]["scene_id"]),[]).append(aid)

def reconcile_excerpts(assets,mapping,reports):
    """Recover corrected metadata if an earlier cache kept the old clip record."""
    by_id={asset["id"]:asset for asset in assets}
    for report in reports:
        source=report.get("source_id")
        if not isinstance(source,str):continue
        for segment in report.get("segments",[]):
            if not all(field in segment for field in ("start","end","scene_id","observed","narration_anchor","presentation")):continue
            aid=source+"-"+key(segment["start"],segment["end"])
            old=by_id.get(aid)
            if old is None or (old.get("inspection")==segment and old.get("subject")==segment["observed"]):continue
            record={**old,"subject":segment["observed"],"context":segment["observed"]+" Supports: "+segment["narration_anchor"],
                    "footage_presentation":segment["presentation"],"inspection":segment,
                    "inspection_mode":report.get("mode",old.get("inspection_mode"))}
            store_excerpt(assets,mapping,record);by_id[aid]=record

def discover(api,script,directory,max_reviews=8):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    focus=tuple(x.strip() for x in os.getenv("OPEN_FOOTAGE_SOURCE_IDS","").split(",") if x.strip())
    if any(not re.fullmatch(r"[A-Za-z0-9_.-]+",x) for x in focus):raise PipelineError("Invalid focused source ID")
    leads_path=ROOT/"assets/footage/archive-leads.json"
    leads=read_json(leads_path) if "ethiop" in script["title"].casefold() and leads_path.exists() else []
    signature=key("direct-footage-v7-related-event-context",script,max_reviews,leads,focus)
    script_id=key(script)
    restored=None
    previous=directory/"discovery.json"
    if previous.exists():
        cached=read_json(previous)
        verified=isinstance(cached.get("assets",[]),list) and all(
            Path(a["path"]).exists() and Path(a["path"]).resolve().is_relative_to(directory.resolve()) and
            hashlib.sha256(Path(a["path"]).read_bytes()).hexdigest()==a.get("sha256") for a in cached["assets"])
        if cached.get("fingerprint")==signature and verified and cached.get("assets") and os.getenv("YOUTUBE_FORCE_RESEARCH")!="true":return cached
        legacy=key("direct-footage-v2-subject-searches",script,max_reviews)
        if verified and (cached.get("script_fingerprint")==script_id or cached.get("fingerprint")==legacy):
            restored=cached
    session=requests.Session();session.headers.update({"User-Agent":UA})
    status=list((restored or {}).get("provider_status",[]))
    assets=list((restored or {}).get("assets",[]))
    mapping={k:list(v) for k,v in (restored or {}).get("scenes",{}).items()}
    reports=list((restored or {}).get("inspection_reports",[]))
    reconcile_excerpts(assets,mapping,reports)
    already_reviewed={row.get("source_id"):row for row in reports}
    started=time.monotonic()
    candidates=archive_candidates(session,script,directory/"archive",status)
    candidates+=commons_candidates(session,script,directory/"commons",status)
    ranked=[]
    for item in candidates:
        item["documentary_title"]=script["title"]
        scored=[(context(item,s,script["title"]),s) for s in script["scenes"]]
        matches=[s for m,s in scored if (not m["period_conflict"] and (m["subject_terms"] or item.get("depicted_years"))) or m["contextual_eligible"]]
        if not matches:continue
        value=max((m["score"] for m,s in scored if s in matches),default=0)+source_priority(item)+(50 if item.get("curated_source") else 0)
        ranked.append((value,item,matches))
    ranked.sort(key=lambda row:-row[0])
    reviewed=0
    def checkpoint():
        result={"fingerprint":signature,"script_fingerprint":script_id,"assets":assets,"scenes":mapping,"provider_status":status,"inspection_reports":reports,
                "summary":{"candidate_sources":len(candidates),"video_reviews":reviewed,"reused_clips":len((restored or {}).get("assets",[])),"accepted_clips":len(assets),
                           "accepted_seconds":round(sum(a["duration_seconds"] for a in assets),2),
                           "scenes_with_footage":len(mapping),"focused_source_ids":list(focus),"elapsed_seconds":round(time.monotonic()-started,1)}}
        save_json(directory/"discovery.json",result);return result
    checkpoint()
    for score,info,matches in ranked:
        if focus and info["id"] not in focus:continue
        old=already_reviewed.get(info["id"])
        try:needs_guidance=info.get("provider")=="Internet Archive" and float(info.get("source_duration_hint") or 0)>210
        except (ValueError,TypeError):needs_guidance=False
        if old and old.get("review_policy")==REVIEW_POLICY and (not needs_guidance or old.get("guidance_version")==info.get("guided_review_version")):continue
        if reviewed>=max_reviews or time.monotonic()-started>1500:break
        source=None
        try:
            source=stream_file(session,info["download_url"],directory/"sources"/(key(info["id"])+info["source_extension"]))
            measured=probe(source);info={**info,"local_path":str(source.resolve()),"duration":float(measured["format"]["duration"])}
            if not 6<=info["duration"]<=3600:continue
            matches=sorted(matches,key=lambda s:-context(info,s,script["title"])["score"])[:5]
            if info.get("provider")=="Internet Archive" and info["duration"]>210 and not info.get("guided_windows"):
                from .archive_index import prepare
                try:info=prepare(info,matches,script["title"],directory/"audio-index")
                except (PipelineError,RuntimeError,ValueError,OSError) as exc:
                    status.append({"provider":info["provider"],"source_id":info["id"],"status":"audio_index_unavailable","reason":type(exc).__name__})
            reviewed+=1
            def unused(*args,**kwargs):raise PipelineError("Local source should not invoke YouTube downloading")
            report=inspect(api,info,matches,directory/"reviews",unused)
            report["guidance_version"]=info.get("guidance_version")
            report["review_policy"]=REVIEW_POLICY
            reports.append(report);checkpoint()
            for segment in report["segments"]:
                a,b=segment["start"],segment["end"];aid=info["id"]+"-"+key(a,b)
                target=directory/"clips"/(aid+".mp4");target.parent.mkdir(parents=True,exist_ok=True)
                if not target.exists():
                    ffmpeg("-ss",str(a),"-i",source,"-t",str(b-a),"-an","-c:v","libx264",
                           "-preset","veryfast","-crf","19","-pix_fmt","yuv420p","-movflags","+faststart",target,timeout=180)
                data=probe(target);stream=next(s for s in data["streams"] if s["codec_type"]=="video")
                if int(stream.get("width",0))<480 or int(stream.get("height",0))<270:
                    raise PipelineError("Direct archive excerpt resolution is below 480 by 270")
                record={"id":aid,"path":str(target.resolve()),"title":info["title"],"subject":segment["observed"],
                    "provider":info["provider"],"source_url":info["source_url"],"original_source_url":info.get("original_source_url"),"creator":info["creator"],
                    "license":info["license"],"license_url":info["license_url"],"medium":"video",
                    "date":"Source filming/depicted date retained in inspection evidence","context":segment["observed"]+" Supports: "+segment["narration_anchor"],
                    "footage_presentation":segment["presentation"],"inspection":segment,"inspection_mode":report["mode"],
                    "source_start_seconds":a,"source_end_seconds":b,"duration_seconds":min(b-a,float(data["format"]["duration"])),
                    "width":int(stream["width"]),"height":int(stream["height"]),"sha256":hashlib.sha256(target.read_bytes()).hexdigest()}
                store_excerpt(assets,mapping,record)
                status.append({"provider":info["provider"],"source_id":info["id"],"status":"available","scene_id":segment["scene_id"]})
                checkpoint()
        except QuotaDeferred:
            status.append({"provider":"Gemini","status":"unavailable","reason":"free_quota_deferred"});break
        except (PipelineError,requests.RequestException,ValueError,KeyError,TypeError,OSError) as exc:
            status.append({"provider":info["provider"],"source_id":info["id"],"status":"unavailable","reason":type(exc).__name__,"detail":str(exc)[:250]})
            print("Open footage candidate unavailable: "+str(exc)[:250],flush=True)
        finally:
            if source is not None:source.unlink(missing_ok=True)
    result=checkpoint()
    print("OPEN_FOOTAGE_SEARCH "+__import__("json").dumps(result["summary"]),flush=True)
    return result
