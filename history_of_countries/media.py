"""Relevant archive selection, Commons discovery and optional YouTube excerpts."""
from pathlib import Path
import os
import html
import hashlib
import re
import time
import requests
from urllib.parse import quote
from PIL import Image
from .core import ROOT,PipelineError,key,read_json,save_json,ffmpeg,duration
from .documentary_assets import catalog,_download_image
from .generic_assets import subject_terms,GENERIC_SUBJECT
from . import youtube,footage

def clean(text):
    return " ".join(html.unescape(re.sub(r"<[^>]+>"," ",str(text))).split())

def allowed_license(label):
    """Keep available source metadata; do not screen licence eligibility."""
    return True

def country_name(title):
    return re.sub(r"^(?:the\s+)?(?:entire\s+)?history\s+of\s+","",title,flags=re.I).split(":")[0].strip()

def topic_image(script,directory,session=None):
    """Acquire the topic article's representative image before broad image searches."""
    directory=Path(directory)/"topic";directory.mkdir(parents=True,exist_ok=True)
    topic=country_name(script["title"]);cache=directory/(key(topic)+".json")
    result={"assets":[],"scenes":{},"provider_status":[]}
    session=session or requests.Session()
    session.headers.update({"User-Agent":"HistoryOfCountries/1.0 (documentary source images)"})
    try:
        if cache.exists():raw=read_json(cache)
        else:
            response=session.get("https://en.wikipedia.org/w/api.php",params={
                "action":"query","format":"json","formatversion":2,"redirects":1,"titles":topic,
                "prop":"pageimages|info","inprop":"url","piprop":"thumbnail|original|name","pithumbsize":1920},
                headers={"User-Agent":"HistoryOfCountries/1.0 (documentary source images)"},timeout=(8,20))
            response.raise_for_status();raw=response.json();save_json(cache,raw)
        for page in raw.get("query",{}).get("pages",[]):
            picture=page.get("thumbnail") or page.get("original") or {}
            if not picture.get("source"):continue
            ident="topic-image-"+key(page.get("pageid"),picture["source"])
            target=directory/(ident+".jpg")
            _download_image(session,picture["source"],target)
            result["assets"].append({"id":ident,"path":str(target.resolve()),
                "subject":page.get("title",topic)+" — article lead image","medium":"documentary_photo",
                "provider":"Wikipedia topic image","creator":"See linked source article","license":"Not screened",
                "source_url":page.get("fullurl") or "https://en.wikipedia.org/wiki/"+quote(page.get("title",topic)),
                "image_url":picture["source"],"context":"Representative source image for the film's topic"})
        if result["assets"]:
            result["scenes"]={str(scene["scene_id"]):[asset["id"] for asset in result["assets"]] for scene in script["scenes"]}
            result["provider_status"].append({"provider":"Topic image","status":"available","topic":topic})
    except (requests.RequestException,OSError,ValueError,KeyError,PipelineError) as exc:
        result["provider_status"].append({"provider":"Topic image","status":"unavailable","reason":type(exc).__name__})
    return result

def commons(script,directory,current,session=None,max_queries=48):
    directory=Path(directory)/"commons";directory.mkdir(parents=True,exist_ok=True)
    session=session or requests.Session()
    session.headers.update({"User-Agent":"HistoryOfCountries/1.0 (licensed documentary media)"})
    assets=[];mapping={};status=[];seen=set();queries=0
    deadline=time.monotonic()+360
    country=country_name(script["title"])
    for scene in script["scenes"]:
        ident=str(scene["scene_id"])
        if len(current.get(ident,[]))>=5:continue
        if queries>=max_queries or time.monotonic()>deadline:break
        query=(scene.get("asset_search_term") or scene.get("location") or country).strip()
        # A named cross-border event must not be over-restricted by the title country.
        params={"action":"query","format":"json","formatversion":2,"generator":"search",
          "gsrsearch":query+" filetype:bitmap","gsrnamespace":6,"gsrlimit":12,
          "prop":"imageinfo","iiprop":"url|size|extmetadata","iiurlwidth":1920}
        cache=directory/(key(params)+".json")
        try:
            if cache.exists():raw=read_json(cache)
            else:
                queries+=1
                response=session.get("https://commons.wikimedia.org/w/api.php",params=params,timeout=(8,20))
                response.raise_for_status();raw=response.json();save_json(cache,raw)
            pages=raw.get("query",{}).get("pages",[])
            def widescreen(page):
                info=(page.get("imageinfo") or [{}])[0]
                w,h=info.get("width",0),info.get("height",0)
                return min(w/h/(16/9),(16/9)/(w/h)) if w and h else 0
            required=subject_terms(scene.get("asset_search_term",""))-GENERIC_SUBJECT
            def preference(page):
                info=(page.get("imageinfo") or [{}])[0];meta=info.get("extmetadata",{})
                caption=clean(page.get("title",""))+" "+clean(meta.get("ImageDescription",{}).get("value",""))
                wanted=subject_terms(caption)
                medium=any(word in query.casefold() and word in caption.casefold() for word in ("portrait","painting"))
                return (int(medium),len(required&wanted),widescreen(page))
            for page in sorted(pages,key=preference,reverse=True):
                info=(page.get("imageinfo") or [{}])[0];meta=info.get("extmetadata",{})
                value=lambda k:clean(meta.get(k,{}).get("value",""))
                license=value("LicenseShortName")
                if not allowed_license(license):continue
                title=clean(page.get("title","")).removeprefix("File:")
                description=value("ImageDescription")
                if re.search(r"\b(?:montage|collage|contact sheet)\b",title,re.I):continue
                matching=subject_terms(title+" "+description)
                required=subject_terms(scene.get("asset_search_term",""))-GENERIC_SUBJECT
                aid="commons-"+str(page["pageid"])
                if aid not in seen:
                    target=directory/(aid+".jpg")
                    _download_image(session,info.get("thumburl") or info["url"],target)
                    record={"id":aid,"path":str(target.resolve()),"subject":title,"title":title,
                      "date":value("DateTimeOriginal") or "Date not supplied",
                      "medium":"historical_artwork" if re.search(r"paint|manuscript|engraving",title+" "+description,re.I) else "documentary_photo",
                      "license":license,"license_url":value("LicenseUrl"),
                      "source_url":"https://commons.wikimedia.org/?curid="+str(page["pageid"]),
                      "creator":value("Artist") or "Creator identified on the source page",
                      "provider":"Wikimedia Commons","context":description[:650],
                      "tags":sorted(required&matching)}
                    assets.append(record);seen.add(aid)
                mapping.setdefault(ident,[]).append(aid)
                if len(mapping[ident])>=5:break
            status.append({"provider":"Wikimedia Commons","query":query,"accepted":len(mapping.get(ident,[]))})
        except (requests.RequestException,ValueError,KeyError,OSError) as exc:
            status.append({"provider":"Wikimedia Commons","query":query,"status":"unavailable","reason":type(exc).__name__})
    return {"assets":assets,"scenes":mapping,"provider_status":status}

def share_context(script,catalogue,directory):
    """Source assignments guide ranking; they never prevent broader reuse."""
    directory=Path(directory)/"video-stills";directory.mkdir(parents=True,exist_ok=True)
    frames=[];known={asset["id"] for asset in catalogue["assets"]}
    for asset in list(catalogue["assets"]):
        if asset.get("medium") not in {"video","archival_video","modern_documentary_video"}:continue
        aid="frame-"+key(asset["id"],asset.get("sha256",""))
        if aid in known:continue
        target=directory/(aid+".jpg")
        try:
            if not target.exists():
                second=max(0.,min(float(asset.get("duration_seconds") or asset.get("duration") or 1)/2,3.))
                ffmpeg("-ss",str(second),"-i",asset["path"],"-frames:v","1",target,timeout=60)
            with Image.open(target) as picture:width,height=picture.size
            frames.append({**asset,"id":aid,"path":str(target.resolve()),"medium":"documentary_photo",
                "subject":asset.get("subject",asset.get("title","Source footage"))+" — still frame",
                "width":width,"height":height,"sha256":hashlib.sha256(target.read_bytes()).hexdigest(),
                "derived_from_video":asset["id"],"provider":asset.get("provider","Video")+" frame","duration_seconds":None})
            known.add(aid)
        except (PipelineError,OSError,ValueError) as exc:
            catalogue.setdefault("provider_status",[]).append({"provider":"Video still fallback","source_id":asset["id"],
                "status":"unavailable","reason":type(exc).__name__})
    catalogue["assets"].extend(frames)
    from .footage_policy import relation_rank
    original={ident:list(ids) for ident,ids in catalogue.get("scenes",{}).items()}
    for scene in script["scenes"]:
        ident=str(scene["scene_id"]);context={**scene,"_topic_title":script.get("title","")}
        ranked=sorted(catalogue["assets"],key=lambda asset:relation_rank(asset,context),reverse=True)
        catalogue.setdefault("scenes",{})[ident]=[asset["id"] for asset in ranked]
    catalogue["routing"]={"policy":"shared_context_ranked_per_passage","original_assignments":original,
        "derived_still_frames":len(frames),"scope":"One source review only; no second clip inspection or sentence/date gate."}
    return catalogue

def topic_context_images(script,directory):
    """Broaden image supply around the topic and named people, after beat searches."""
    from collections import Counter
    topic=country_name(script["title"])
    queries=[topic,topic+" painting",topic+" portrait"]
    text=" ".join(scene.get("narration","") for scene in script["scenes"])
    names=re.findall(r"\b[A-Z][A-Za-z]{2,}(?:\s+(?:(?:of|the|de|van)\s+)?[A-Z][A-Za-z]+|\s+[IVX]{1,4}){1,3}\b",text)
    sentence_words={"The","But","And","His","Her","They","Their","This","That","These","Those",
        "There","Then","When","After","Before","Now","What","Why","Some","One","Two","With",
        "Yet","Instead","Once","Even","Today","During","Without","Most","Despite","For","From"}
    cleaned=[]
    for name in names:
        words=name.strip().split()
        while words and words[0] in sentence_words:words.pop(0)
        if words and len(words)<=5:cleaned.append(" ".join(words))
    names=Counter(cleaned)
    multi=[name for name,count in names.most_common(5)]
    queries.extend(multi)
    included={word for name in multi for word in name.split()}
    single=Counter(re.findall(r"\b[A-Z][A-Za-z]{2,}\b",text))
    single={name:count for name,count in single.items()
        if count>=2 and name not in included and name not in sentence_words}
    for name,count in Counter(single).most_common(5):
        queries.extend([name,name+" logo"])
    queries=list(dict.fromkeys(queries))
    prototype=script["scenes"][0]
    leads={**script,"scenes":[{**prototype,"scene_id":"topic-"+str(index),"asset_search_term":query}
        for index,query in enumerate(queries)]}
    result=commons(leads,Path(directory)/"topic-search",{},max_queries=len(queries))
    result["scenes"]={str(scene["scene_id"]):[asset["id"] for asset in result["assets"]] for scene in script["scenes"]}
    return result

def build(script,directory,use_youtube=True,youtube_urls=(),fetch=True):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    previous=read_json(directory/"media.json") if os.getenv("RETAIN_REVIEWED_MEDIA")=="true" and (directory/"media.json").exists() else None
    result=catalog(script,directory,fetch=fetch)
    if previous:
        retained=[]
        for asset in previous.get("assets",[]):
            # The footage coordinator retains clips and removes overlapping windows.
            if asset.get("medium") in {"video","archival_video","modern_documentary_video"}:continue
            try:
                local=Path(asset["path"]).resolve()
                roots=(directory.resolve(),(ROOT/"assets").resolve())
                if (any(local.is_relative_to(root) for root in roots) and local.is_file()
                    and hashlib.sha256(local.read_bytes()).hexdigest()==asset.get("sha256")):
                    retained.append(asset)
            except (OSError,KeyError,TypeError,ValueError):continue
        _merge(result,{"assets":retained,"scenes":{str(scene["scene_id"]):[a["id"] for a in retained] for scene in script["scenes"]},"provider_status":[]})

    if fetch:
        _merge(result,topic_image(script,directory))
        _merge(result,curated(script,directory))
        extra=commons(script,directory,result["scenes"])
        _merge(result,extra)
        _merge(result,topic_context_images(script,directory))
        missing=[s for s in script["scenes"] if not result["scenes"].get(str(s["scene_id"]))]
        if missing:
            contextual={**script,"scenes":[{**s,"asset_search_term":(s.get("location","").split(" and ")[0] or country_name(script["title"]))} for s in missing]}
            _merge(result,commons(contextual,directory/"context",{},max_queries=8))
        if use_youtube:
            researched=footage.discover(script,directory,youtube_urls)
            _merge(result,researched)
            result["footage_research"]=researched.get("summary",{})
    for asset in result["assets"]:
        if asset.get("medium") not in {"video","archival_video","modern_documentary_video"}:continue
        seconds=asset.get("duration_seconds") or asset.get("duration")
        asset["duration_seconds"]=float(seconds) if type(seconds) in (int,float) and seconds>0 else duration(asset["path"])
    share_context(script,result,directory)
    # Every spoken scene must have real relevant media. No generated placeholder.
    missing=[s["scene_id"] for s in script["scenes"] if not result["scenes"].get(str(s["scene_id"]))]
    for asset in result["assets"]:
        asset["sha256"]=hashlib.sha256(Path(asset["path"]).read_bytes()).hexdigest()
        if asset.get("medium") not in {"video","archival_video","modern_documentary_video"}:
            with Image.open(asset["path"]) as picture:asset["width"],asset["height"]=picture.size
    save_json(directory/"media.json",result)
    if missing:raise PipelineError("No media could be acquired for scenes "+", ".join(map(str,missing))+". See work/media/media.json; add source URLs or refine those searches.")
    return result

def _merge(target,extra):
    known={a["id"] for a in target["assets"]}
    target["assets"].extend(a for a in extra["assets"] if a["id"] not in known)
    for ident,ids in extra["scenes"].items():
        target["scenes"][ident]=list(dict.fromkeys(target["scenes"].get(ident,[])+ids))
    target["provider_status"].extend(extra["provider_status"])
    if extra.get("version","").startswith("deep-footage"):
        target["footage_research"]=extra.get("summary",{})


def commons_image_url(title):
    from urllib.parse import quote
    filename=title.removeprefix("File:").replace(" ","_")
    digest=hashlib.md5(filename.encode("utf-8"),usedforsecurity=False).hexdigest()
    return "https://upload.wikimedia.org/wikipedia/commons/"+digest[0]+"/"+digest[:2]+"/"+quote(filename,safe="")

def curated(script,directory):
    path=ROOT/"assets/curation/extra.json"
    result={"assets":[],"scenes":{},"provider_status":[]}
    if not path.exists():return result
    session=requests.Session()
    session.headers.update({"User-Agent":"HistoryOfCountries/1.0 (https://github.com/justsomeoneretarded/history-of-countries)"})
    for row in read_json(path):
        if row.get("subject_country") and row["subject_country"].casefold() not in country_name(script["title"]).casefold():continue
        matches=[s for s in script["scenes"] if all(t in s["narration"].casefold() for t in row["required_terms"]) and row["required_year"] in s.get("date_label","")]
        if not matches:continue
        try:
            target=Path(directory)/"curated"/(row["id"]+".jpg")
            _download_image(session,row.get("image_url") or commons_image_url(row["commons_title"]),target)
            result["assets"].append({**row,"path":str(target.resolve()),"provider":"Curated reusable historical media"})
            for scene in matches:result["scenes"].setdefault(str(scene["scene_id"]),[]).append(row["id"])
            result["provider_status"].append({"provider":"Curated media","id":row["id"],"status":"available"})
        except (requests.RequestException,ValueError,KeyError,OSError) as exc:
            result["provider_status"].append({"provider":"Curated media","id":row["id"],"status":"unavailable","reason":type(exc).__name__})
    return result
