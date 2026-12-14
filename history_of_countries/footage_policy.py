"""Broad availability; compare relevance without rejecting lower-ranked material."""
import math
import re
VERSION="generous-footage-v2-local-source-recovery"
RELATION={"exact_event":4,"same_subject":3,"related_context":2,"general_context":1}
TOPIC_STOP={"the","entire","history","story","rise","fall","and","of","battle","war","explained","documentary"}
def terms(value):
    return set(re.findall(r"[a-z0-9]{3,}",str(value).casefold()))
def visible_label(asset):
    """Use the corrected visible subject without mixing in source-title keywords."""
    observed=asset.get("finished_frame_review",{}).get("visible_subjects",[])
    return (" ".join(observed) if observed else str(asset.get("subject") or asset.get("title") or "")).strip()

def subject_text(asset):
    return (visible_label(asset)+" "+" ".join((asset.get("tags") or []))).strip()

def context_only_observation(text):
    """Different-year/person context is allowed; it is not an appearance defect."""
    text=str(text)
    context=bool(re.search(r"anachron|postdates?|predates?|timeline|out[- ]of[- ]period|appears instead of",text,re.I))
    visible_problem=bool(re.search(
        r"\b(?:presenter|vlogger|host|shaky|overlay|subtitles?|watermarks?|intertitles?|graphics?|animation|illustrat(?:ion|ed)|painted|CGI|montage|decorative|filler|staged)\b|incorrect description|wrong description",text,re.I))
    return context and not visible_problem

def appearance_caution(asset):
    """Lower presentation priority without removing a source or imposing a gate."""
    if asset.get("inspection",{}).get("presentation_class") in {"modern_presenter","source_graphics","ambient_backdrop"}:return True
    review=asset.get("finished_frame_review",{});roles=set(review.get("roles",[]))
    observations=review.get("observations",[])
    if observations and all(context_only_observation(text) for text in observations) and not roles&{"presenter","graphic","source_text","decorative","mixed"}:return False
    if any(re.search(r"\bshaky\b.{0,80}\b(?:tour|museum|display|showcase)\b|\b(?:tour|museum|display|showcase)\b.{0,80}\bshaky\b",text,re.I) for text in observations):return True
    repeat_only=bool(observations) and all(
        re.search(r"\b(?:repeat|repeated|duplicate|identical)\b",text,re.I) and not
        re.search(r"\b(?:filler|unrelated|host|presenter|overlay|burned|incorrect|mismatch)\b|does not match|instead of|rather than",text,re.I)
        for text in observations)
    if repeat_only and not roles&{"presenter","source_text"} and all(repetition_only(text) for text in observations):return False
    if roles&{"presenter","graphic","source_text","decorative","unrelated","mixed"}:return True
    return any(re.search(r"does not match|rather than .{0,80}describ|instead of .{0,80}describ|incorrect description",text,re.I)
               for text in observations)

def repetition_only(text):
    return bool(re.search(r"\b(?:repeat(?:ed)?|duplicate|identical)\b",str(text),re.I)) and not bool(
        re.search(r"overlay|watermark|subtitle|presenter|illustrat|painted|rendered|staged|unrelated|filler",str(text),re.I))

def observation_summary(asset):
    """Old cut numbers and repeat judgements are not current pixel evidence."""
    text=str(asset.get("editorial_observation") or "").replace("Finished-film samples:","")
    parts=[part for part in re.split(r"(?<=[.!?])\s+",text) if not repetition_only(part)]
    return re.sub(r"\b(?:Q[0-9]{3,}|[Ss]hot\s+[0-9]+|scene\s+[0-9]+)\b","previous sample"," ".join(parts)).strip()[:240]

def topic_overlap(asset,title):
    primary=terms(title)-TOPIC_STOP
    return len(primary&terms(subject_text(asset)))/max(1,len(primary))
def static_backdrop(asset):
    roles=set(asset.get("finished_frame_review",{}).get("roles",[]))
    repeated=asset.get("finished_frame_review",{}).get("observations",[])
    only_repeat=bool(repeated) and all(repetition_only(text) for text in repeated)
    if roles&{"source_text"} or ("graphic" in roles and not only_repeat):return True
    if asset.get("inspection",{}).get("presentation_class") in {"source_graphics","static_montage"}:return True
    description=str(asset.get("subject",""))+" "+str(asset.get("inspection",{}).get("presentation",""))+" "+str(asset.get("footage_presentation",""))
    return bool(re.search(r"static.{0,55}(?:screen|podcast|graphic|image|chart|display)|audio.{0,35}(?:podcast|backdrop)|waveform|\b(?:intertitle|title[ -]?card|slideshow|still[ -]montage)\b|\b(?:animated|animation|cartoon)\b|^(?:a |an )?(?:historical |archival )?(?:map|sketch|portrait|photo(?:graph)?|painting)\b",description,re.I))

def preferred_motion(asset):
    """A motion preference, never a source-eligibility or licence rule."""
    roles=set(asset.get("finished_frame_review",{}).get("roles",[]))
    if appearance_caution(asset):return False
    declared=asset.get("inspection",{}).get("presentation_class")
    if declared in {"modern_presenter","source_graphics","static_montage","mixed_sequence","ambient_backdrop"}:return False
    if static_backdrop(asset):return False
    text=" ".join(str(asset.get(k) or "") for k in ("subject","footage_presentation","editorial_observation"))
    text+=" "+str(asset.get("inspection",{}).get("presentation",""))
    return not bool(re.search(
        r"\b(?:host[- ]presented|host speaking|host presenting|presenter speaking|guide presenting|ambient backdrop|historical illustration)\b|"
        r"\b(?:overlaid with|with).{0,24}(?:map graphics|graphic quote|subtitles|lower third)|"
        r"\b(?:large|prominent|obtrusive|conspicuous)\s+(?:central\s+)?(?:stock[- ]preview\s+)?(?:watermark|logo|branding)\b",
        text,re.I))

def relation_rank(asset,scene,cue=""):
    inspection=asset.get("inspection",{});relation=inspection.get("relation")
    if relation not in RELATION:
        relation="related_context"
    primary=topic_overlap(asset,scene.get("_topic_title",""));origin=inspection.get("scene_id")
    if origin is not None and str(origin)!=str(scene.get("scene_id")) and relation=="exact_event":
        relation="same_subject" if primary else "related_context"
    elif relation=="related_context" and primary:relation="same_subject"
    # A podcast's static backdrop stays available as a lower-ranked picture.
    if not preferred_motion(asset):relation="general_context"
    wanted=terms(cue or scene.get("narration",""));visible=terms(subject_text(asset))
    geography={"landscape","scenery","mountain","mountains","highland","highlands","aerial","drone","valley","valleys","skyline","cityscape","streets"}
    activity={"people","person","man","woman","crowd","soldier","soldiers","troops","army","warriors","worker","workers","farmers","interview","speaker","ruins","explosion","eruption"}
    if relation!="exact_event" and geography&visible and not geography&wanted and not activity&visible:
        relation="general_context"
    overlap=len(wanted&visible)/max(1,len(wanted))
    score=inspection.get("relevance_score",50)
    if type(score) not in (int,float) or not math.isfinite(score):score=50
    shape=float(asset.get("width") or 0)/max(1,float(asset.get("height") or 1))
    return (RELATION[relation],primary,overlap,max(0,min(100,score)),-abs(shape-16/9))
def ranked_clips(assets,scene,cue=""):
    return sorted(assets,key=lambda asset:relation_rank(asset,scene,cue),reverse=True)


# --- Named-subject and date-label matching -------------------------------------
_SENTENCE_WORDS={"a","an","and","as","at","but","by","during","each","even","for","from","he","her","his",
 "how","if","in","it","its","later","meanwhile","no","not","now","of","on","once","one","only","or","so",
 "soon","she","still","that","the","their","then","there","these","they","this","those","to","under","until",
 "we","what","when","where","while","who","why","with","within","without","yet","after","before","across",
 "against","among","around","because","between","both","despite","inside","instead","january","february",
 "march","april","may","june","july","august","september","october","november","december"}


def cue_names(text):
    """Proper names spoken in a narration cue: capitalised words that are not
    just the first word of a sentence, e.g. {"menelik", "adwa"}."""
    found=set()
    for sentence in re.split(r"(?<=[.!?])\s+",str(text or "")):
        words=re.findall(r"[A-Za-z][A-Za-z'’\-]*",sentence)
        for index,word in enumerate(words):
            if not word[0].isupper() or len(word)<3 or word.casefold() in _SENTENCE_WORDS:continue
            if index==0 and not (len(words)>1 and words[1][0].isupper()):continue
            found.add(word.casefold().strip("'’-"))
    return found


def names_match(asset,names):
    """True when what the asset visibly shows names one of the spoken names."""
    if not names:return False
    label=terms(subject_text(asset)+" "+str(asset.get("inspection",{}).get("narration_anchor","")))
    return bool(names&label)


def date_label_fits(asset,scene,cue=""):
    """Show the scene's on-screen date only over pictures that belong to it:
    stills chosen for the passage, footage of the same event or subject, or
    footage whose own evidence mentions the date. Broad context footage from
    another period plays without a date that would misdate it."""
    if asset.get("medium") not in {"video","archival_video"}:return True
    if relation_rank(asset,scene,cue)[0]>=RELATION["same_subject"]:return True
    wanted=set(re.findall(r"\b\d{3,4}\b",str(scene.get("date_label",""))))
    if not wanted:return True
    inspection=asset.get("inspection",{})
    evidence=" ".join([str(inspection.get("period_evidence","")),visible_label(asset),
        " ".join(str(y) for y in asset.get("depicted_years",[]) or inspection.get("depicted_years",[]) or [])])
    return bool(wanted&set(re.findall(r"\b\d{3,4}\b",evidence)))
