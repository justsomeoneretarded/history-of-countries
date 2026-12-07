"""Local visual-style advice from finished-film frames, used during Gemini outages."""
from pathlib import Path
import os
from .core import ROOT,key,read_json,save_json
VIDEO={"video","archival_video","modern_documentary_video"}
MODEL="open-clip/ViT-B-32/laion2b_s34b_b79k"
LABELS=(
    "a frame from real live action archival film",
    "a camera photograph of real people or a real place",
    "an oil painting or historical illustration",
    "a cinematic digital painting or computer rendered historical scene",
    "a cartoon, animated illustration, map graphic or title card")
_LOADED=None

def predictions(paths):
    global _LOADED
    import open_clip
    import torch
    from PIL import Image
    if _LOADED is None:
        torch.set_num_threads(min(4,os.cpu_count() or 2))
        model,_,transform=open_clip.create_model_and_transforms("ViT-B-32",
            pretrained="laion2b_s34b_b79k",device="cpu",cache_dir=str(ROOT/"work/models/visual-style"))
        model.eval();tokenizer=open_clip.get_tokenizer("ViT-B-32")
        with torch.inference_mode():
            text=model.encode_text(tokenizer(list(LABELS)))
            text=text/text.norm(dim=-1,keepdim=True)
        _LOADED=(model,transform,text)
    model,transform,text=_LOADED;values=[]
    with torch.inference_mode():
        for start in range(0,len(paths),8):
            pictures=[]
            for path in paths[start:start+8]:
                with Image.open(path) as frame:pictures.append(transform(frame.convert("RGB")))
            features=model.encode_image(torch.stack(pictures))
            features=features/features.norm(dim=-1,keepdim=True)
            scores=(100*features@text.T).softmax(dim=-1)
            values.extend(scores.cpu().tolist())
    return values

def style_notes(samples,scores):
    if len(samples)!=len(scores):raise ValueError("Style predictions omitted finished frames")
    notes=[]
    for row,values in zip(samples,scores):
        if row.get("medium") not in VIDEO:continue
        photo=sum(values[:2]);art=sum(values[2:])
        # Comparative appearance advice only: no clip is removed or rejected.
        if art>=.65 and art-photo>=.20:
            notes.append({**row,"visible_subject":str(row.get("description",""))[:220],
                "role":"graphic","issue":"The local visual-style model favours an illustrated or rendered appearance in this VIDEO. Prefer related camera footage when available; this is not an assertion of AI provenance.",
                "reviewer":MODEL,"relative_style_score":round(art,4)})
    return notes

def review(samples,directory):
    directory=Path(directory)
    rows=[row for row in samples if row.get("medium") in VIDEO]
    cache=directory/("local-style-"+key(MODEL,LABELS,[row["shot_id"] for row in rows])+".json")
    try:
        if cache.exists():record=read_json(cache)
        else:
            scores=predictions([directory/(row["shot_id"]+".jpg") for row in rows]) if rows else []
            record={"model":MODEL,"samples":len(rows),"labels":list(LABELS),"scores":scores,"assessed":True}
            save_json(cache,record)
        notes=style_notes(rows,record["scores"])
        return {**record,"notes":notes,"prediction_file":str(cache),
            "scope":"Relative visual form of finished-film frames only; no source screening, identity/date check or eligibility gate."}
    except Exception as exc:
        return {"model":MODEL,"samples":len(rows),"assessed":False,"notes":[],"error":type(exc).__name__,
            "scope":"Optional local appearance advice unavailable; all media remain usable."}
