"""Read public stock catalog metadata and decode sample files without a provider account."""
from pathlib import Path
from urllib.parse import urlparse
import base64
import hashlib
import html
import io
import json
import os
import re
import requests
from PIL import Image,ImageDraw
from history_of_countries.core import PipelineError,probe,ffmpeg,save_json

PAGES=[
 "https://www.pexels.com/search/videos/ethiopia/",
 "https://www.pexels.com/video/14273151/",
 "https://www.pexels.com/video/free-stock-video-14273151/",
 "https://pixabay.com/videos/search/ethiopia/",
 "https://pixabay.com/videos/id-152306/",
]
FILES=[
 ("pexels-14273151","https://videos.pexels.com/video-files/14273151/14273151-hd_1920_1080_25fps.mp4"),
 ("pexels-3845364","https://videos.pexels.com/video-files/3845364/3845364-uhd_3840_2160_24fps.mp4"),
 ("pixabay-152306","https://cdn.pixabay.com/video/2023/02/26/152306-802516384_large.mp4"),
]

def metadata(document):
    values={}
    for key,value in re.findall(r'<meta\s+[^>]*(?:property|name)=["\x27]([^"\x27]+)["\x27][^>]*content=["\x27]([^"\x27]*)',document,re.I):
        if key in {"og:title","og:description","og:url","description"}:values[key]=html.unescape(value)[:1200]
    links=re.findall(r'(?:https?://(?:www\.)?(?:pexels|pixabay)\.com)?/(?:video|videos)/[^\s"<>\\]{3,180}',document)
    values["video_pages"]=list(dict.fromkeys(html.unescape(link) for link in links))[:40]
    ld=re.findall(r'<script[^>]*type=["\x27]application/ld\+json["\x27][^>]*>(.*?)</script>',document,re.I|re.S)
    def walk(value):
        if isinstance(value,list):
            for child in value:yield from walk(child)
        elif isinstance(value,dict):
            if value.get("@type") in ("VideoObject","ImageObject"):
                yield {k:value.get(k) for k in ("@type","name","description","url","contentUrl","author","uploadDate","duration")}
            for child in value.values():yield from walk(child)
    found=[]
    for value in ld:
        try:found.extend(walk(json.loads(value)))
        except (ValueError,TypeError):pass
    values["structured_media"]=found[:30]
    return values

def archive_inventory(session,root):
    query=os.getenv("DOWNLOAD_ARCHIVE_QUERY") or 'mediatype:movies AND (collection:universal_newsreels OR collection:prelinger) AND (Ethiopia OR Abyssinia OR "Haile Selassie")'
    response=session.get("https://archive.org/advancedsearch.php",params={
        "q":query,"output":"json","rows":24,"fl[]":["identifier","title","licenseurl","rights","date"]},timeout=(8,25))
    response.raise_for_status();docs=response.json().get("response",{}).get("docs",[])
    rows=[]
    for item in docs:
        ident=item.get("identifier","")
        if not re.fullmatch(r"[A-Za-z0-9_.-]+",ident):continue
        try:
            result=session.get("https://archive.org/metadata/"+ident,timeout=(8,25));result.raise_for_status()
            raw=result.json();meta=raw.get("metadata",{})
            movies=[{k:file.get(k) for k in ("name","format","size","width","height","length","source")}
                    for file in raw.get("files",[]) if re.search(r"\.(?:mp4|mpeg|mpg|m4v|ogv|webm|mov)$",str(file.get("name","")),re.I)]
            row={"id":ident,"metadata":{k:meta.get(k) for k in ("title","date","creator","description","licenseurl","rights","license","usage","copyright")},
                 "files":movies[:12]}
            if isinstance(row["metadata"].get("description"),str):row["metadata"]["description"]=row["metadata"]["description"][:1600]
            rows.append(row);print("PUBLIC_ARCHIVE_ITEM "+json.dumps(row,ensure_ascii=False),flush=True)
        except (requests.RequestException,ValueError) as exc:
            rows.append({"id":ident,"error":type(exc).__name__})
    save_json(root/"archive-inventory.json",{"query":query,"items":rows,"upload_ready":False})
    return rows

def main(work):
    root=Path(work)/"download-probe/public";root.mkdir(parents=True,exist_ok=True)
    session=requests.Session();session.headers["User-Agent"]="HistoryOfCountries/2.0 (public licensed media research)"
    if os.getenv("DOWNLOAD_ARCHIVE_PROBE")=="true":
        archive_inventory(session,root)
        return
    pages=[];downloads=[];frames=[]
    for url in PAGES:
        try:
            response=session.get(url,timeout=(8,20));row={"url":url,"status":response.status_code}
            if response.ok and "text/html" in response.headers.get("Content-Type",""):
                row["metadata"]=metadata(response.text[:5_000_000])
            pages.append(row)
        except requests.RequestException as exc:pages.append({"url":url,"error":type(exc).__name__})
        print("PUBLIC_PROVIDER_PAGE "+json.dumps(pages[-1],ensure_ascii=False),flush=True)
    for ident,url in FILES:
        path=root/(ident+".mp4");row={"id":ident,"download_url":url}
        try:
            response=session.get(url,stream=True,timeout=(8,25));response.raise_for_status()
            if not response.headers.get("Content-Type","").startswith(("video/","application/octet-stream")):
                raise ValueError("Not a public video response")
            size=0
            with path.open("wb") as stream:
                for chunk in response.iter_content(65536):
                    size+=len(chunk)
                    if size>100_000_000:raise ValueError("Probe byte budget reached")
                    stream.write(chunk)
            measured=probe(path)
            video=next(item for item in measured["streams"] if item.get("codec_type")=="video")
            seconds=float(measured["format"]["duration"])
            row.update(status="downloaded",bytes=size,width=video["width"],height=video["height"],seconds=seconds,
                       sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            for index,point in enumerate((min(1.,seconds/4),min(seconds*.6,seconds-1))):
                still=root/(ident+"-"+str(index)+".jpg")
                ffmpeg("-ss",str(max(0,point)),"-i",path,"-frames:v","1",
                    "-vf","scale=640:360:force_original_aspect_ratio=decrease,pad=640:360:(ow-iw)/2:(oh-ih)/2:color=0x111a20",still,timeout=60)
                with Image.open(still) as picture:frames.append((ident,picture.convert("RGB").copy()))
        except (requests.RequestException,ValueError,KeyError,StopIteration,PipelineError,RuntimeError) as exc:
            row.update(status="unavailable",reason=type(exc).__name__);path.unlink(missing_ok=True)
        downloads.append(row);print("PUBLIC_PROVIDER_DOWNLOAD "+json.dumps(row),flush=True)
    save_json(root/"report.json",{"pages":pages,"downloads":downloads,"upload_ready":False,
        "scope":"Public download and catalog compatibility only. No material accepted for the documentary."})
    if frames:
        sheet=Image.new("RGB",(1280,390*((len(frames)+1)//2)),"#111a20");draw=ImageDraw.Draw(sheet)
        for index,(label,frame) in enumerate(frames):
            x=index%2*640;y=index//2*390;sheet.paste(frame,(x,y));draw.text((x+8,y+367),label,fill="white")
        buf=io.BytesIO();sheet.save(buf,format="JPEG",quality=80);encoded=base64.b64encode(buf.getvalue()).decode()
        print("PUBLIC_PROVIDER_SHEET_START")
        for start in range(0,len(encoded),8000):print("PUBLIC_PROVIDER_SHEET_CHUNK "+encoded[start:start+8000])
        print("PUBLIC_PROVIDER_SHEET_END")
