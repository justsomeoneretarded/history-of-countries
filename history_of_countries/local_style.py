"""Local visual-style advice from finished-film frames, used during Gemini outages."""
from pathlib import Path
import os
from .core import ROOT,key,read_json,save_json
VIDEO={"video","archival_video","modern_documentary_video"}
MODEL="open-clip/ViT-B-32/laion2b_s34b_b79k"
LABELS=(
    "a photograph of ",
    "a documentary camera frame of ",
    "an oil painting of ",
    "a digital painting or computer rendering of ",
    "a cartoon or drawn illustration of ")
_LOADED=None

def predictions(paths,descriptions):
    global _LOADED
    import open_clip
    import torch
    from PIL import Image
    if _LOADED is None:
        torch.set_num_threads(min(4,os.cpu_count() or 2))
        model,_,transform=open_clip.create_model_and_transforms("ViT-B-32",
            pretrained="laion2b_s34b_b79k",device="cpu",cache_dir=str(ROOT/"work/models/visual-style"))
        model.eval();tokenizer=open_clip.get_tokenizer("ViT-B-32")
        _LOADED=(model,transform,tokenizer,{})
    model,transform,tokenizer,text_cache=_LOADED;values=[]
    subjects=[" ".join(str(value).split())[:100] or "a scene" for value in descriptions]
    missing=list(dict.fromkeys(subject for subject in subjects if subject not in text_cache))
    with torch.inference_mode():
        if missing:
            prompts=[prefix+subject for subject in missing for prefix in LABELS];encoded=[]
            for start in range(0,len(prompts),32):
                features=model.encode_text(tokenizer(prompts[start:start+32]))
                encoded.append(features/features.norm(dim=-1,keepdim=True))
            features=torch.cat(encoded)
            for index,subject in enumerate(missing):text_cache[subject]=features[index*len(LABELS):(index+1)*len(LABELS)]
        for start in range(0,len(paths),8):
            pictures=[]
            for path in paths[start:start+8]:
                with Image.open(path) as frame:pictures.append(transform(frame.convert("RGB")))
            features=model.encode_image(torch.stack(pictures))
            features=features/features.norm(dim=-1,keepdim=True)
            text=torch.stack([text_cache[subject] for subject in subjects[start:start+8]])
            scores=(100*(features[:,None,:]*text).sum(dim=-1)).softmax(dim=-1)
            values.extend(scores.cpu().tolist())
    return values

def style_notes(samples,scores):
    if len(samples)!=len(scores):raise ValueError("Style predictions omitted finished frames")
    notes=[]
    for row,values in zip(samples,scores):
        if row.get("medium") not in VIDEO:continue
        photo=sum(values[:2])/2;art=sum(values[2:])/3
        art=art/max(1e-9,art+photo);photo=1-art
        # Comparative appearance advice only: no clip is removed or rejected.
        if art>=.65 and art-photo>=.20:
            notes.append({**row,"visible_subject":str(row.get("description",""))[:220],
                "role":"graphic","issue":"The local visual-style model favours an illustrated or rendered appearance in this VIDEO. Prefer related camera footage when available; this is not an assertion of AI provenance.",
                "reviewer":MODEL,"relative_style_score":round(art,4)})
    return notes

def review(samples,directory):
    directory=Path(directory)
    rows=[row for row in samples if row.get("medium") in VIDEO]
    cache=directory/("local-style-"+key(MODEL,LABELS,[(row["shot_id"],row.get("description","")) for row in rows])+".json")
    try:
        if cache.exists():record=read_json(cache)
        else:
            scores=predictions([directory/(row["shot_id"]+".jpg") for row in rows],[row.get("description","") for row in rows]) if rows else []
            record={"model":MODEL,"policy":"matched-content-v2","samples":len(rows),"labels":list(LABELS),"scores":scores,"assessed":True}
            save_json(cache,record)
        notes=style_notes(rows,record["scores"])
        return {**record,"notes":notes,"prediction_file":str(cache),
            "scope":"Relative visual form of finished-film frames only; no source screening, identity/date check or eligibility gate."}
    except Exception as exc:
        return {"model":MODEL,"samples":len(rows),"assessed":False,"notes":[],"error":type(exc).__name__,
            "scope":"Optional local appearance advice unavailable; all media remain usable."}
