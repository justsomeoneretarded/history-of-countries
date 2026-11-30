"""Generous admission and comparative relevance; ranking never rejects a clip."""
import math
import re

VERSION = "generous-footage-v1"
RELATION = {"exact_event": 4, "same_subject": 3, "related_context": 2, "general_context": 1}

def relation_rank(asset, scene, cue=""):
    """Compare usable alternatives for this passage, without an eligibility cutoff."""
    inspection = asset.get("inspection", {})
    relation = inspection.get("relation")
    if relation not in RELATION:
        relation = "exact_event" if inspection.get("presentation") == "period_event" else "same_subject" if inspection.get("presentation") in {"surviving_object", "present_day_place"} else "related_context"
    terms = set(re.findall(r"[a-z0-9]{3,}", (cue or scene.get("narration", "")).casefold()))
    visible = set(re.findall(r"[a-z0-9]{3,}", " ".join(str(asset.get(k, "")) for k in ("subject", "title", "context")).casefold()))
    overlap = len(terms & visible) / max(1, len(terms))
    score = inspection.get("relevance_score", 50)
    if type(score) not in (int, float) or not math.isfinite(score): score = 50
    shape = float(asset.get("width") or 0) / max(1, float(asset.get("height") or 1))
    return (RELATION[relation], overlap, max(0, min(100, score)), -abs(shape - 16/9))

def ranked_clips(assets, scene, cue=""):
    return sorted(assets, key=lambda asset: relation_rank(asset, scene, cue), reverse=True)
