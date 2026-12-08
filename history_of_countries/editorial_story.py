"""A complete original director's draft, with one bounded Gemini spoken edit."""
from pathlib import Path
import copy,os,re
from .core import ROOT,PipelineError,key,read_json,save_json
from .script import CHAPTERS,validate,normalize_script
from .presentation import REFERENCE_DIRECTION

FILLER=re.compile(r"\b(?:little did they know|a ticking (?:time )?bomb|the answers lie deep|the plan fails|no one coordinates properly|the cycle of power remained unbroken)\b",re.I)

def validate_edit(script,evidence,target):
    validate(script,[s["id"] for s in evidence["sources"]],target)
    words=sum(len(s["narration"].split()) for s in script["scenes"])
    if not .9*target<=words<=1.1*target:raise PipelineError("Spoken edit changed the runtime budget")
    for chapter in CHAPTERS:
        count=sum(len(s["narration"].split()) for s in script["scenes"] if s["chapter"]==chapter)
        if not 1<=count<=450:raise PipelineError("Spoken chapter exceeds the Gemini TTS intake")
    if FILLER.search(" ".join(s["narration"] for s in script["scenes"])):raise PipelineError("Remove repeated summary filler")
    return words

def apply_edit(draft,raw):
    if not isinstance(raw,dict) or not isinstance(raw.get("scenes"),list):raise PipelineError("Editor returned no scenes")
    expected={s["scene_id"] for s in draft["scenes"]};found={}
    for row in raw["scenes"]:
        if not isinstance(row,dict):raise PipelineError("Invalid spoken edit")
        ident=row.get("scene_id")
        if type(ident) is not int or ident not in expected or ident in found:raise PipelineError("Editor changed or duplicated scene IDs")
        text=row.get("narration")
        if not isinstance(text,str) or not text.strip():raise PipelineError("Empty spoken edit")
        found[ident]=" ".join(text.split())
    if set(found)!=expected:raise PipelineError("Editor omitted a narrative scene")
    result=copy.deepcopy(draft)
    for scene in result["scenes"]:
        scene["narration"]=found[scene["scene_id"]]
        if "subtitle_highlights" in scene:
            scene["subtitle_highlights"]=[value for value in scene["subtitle_highlights"]
                if isinstance(value,str) and value.casefold() in scene["narration"].casefold()]
    return result


def available_drafts():
    return sorted(path.stem.removesuffix("-story") for path in (ROOT/"episodes").glob("*-story.json"))

def load_draft(name,title,evidence):
    if not isinstance(name,str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,79}",name) or name not in available_drafts():
        raise PipelineError("Unknown director draft")
    draft=copy.deepcopy(read_json(ROOT/"episodes"/(name+"-story.json")))
    terms=draft.get("accepted_title_terms",[name.split("-")[0]])
    if not any(str(term).casefold() in title.casefold() for term in terms):
        raise PipelineError("This director draft belongs to another topic")
    resolved={}
    for alias,rule in draft.get("evidence_binding",{}).items():
        matches=[source for source in evidence["sources"]
            if (rule.get("title_contains") and rule["title_contains"].casefold() in source.get("title","").casefold())
            or (rule.get("url_contains") and rule["url_contains"] in source.get("url",""))]
        if not matches and rule.get("fallback_to_first"):matches=evidence["sources"][:1]
        if not matches:raise PipelineError("The director draft has no matching source reference")
        resolved[alias]=matches[0]["id"]
    for scene in draft["scenes"]:
        scene["source_ids"]=[resolved.get(ident,ident) for ident in scene["source_ids"]]
    draft["title"]=title
    return draft

def write(api,title,brief,minutes,evidence,directory,name):
    from .director_script import script_metrics,SPEECH_STYLE
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    draft=load_draft(name,title,evidence)
    target=sum(len(s["narration"].split()) for s in draft["scenes"])
    runtime_upper=round(minutes*float(os.getenv("SCRIPT_TARGET_WPM","160"))*1.1)
    if target>runtime_upper:raise PipelineError("The complete director draft exceeds this requested duration; use the title/brief writer for a shorter film")
    signature=key("spoken-director-edit-v4-clear-references",draft,brief,minutes,runtime_upper,SPEECH_STYLE,os.getenv("GEMINI_EDITOR_MODEL","gemini-3.5-flash-lite"))
    path=directory/"script.json"
    if path.exists():
        cached=read_json(path)
        if cached.get("fingerprint")==signature:
            validate_edit(cached,evidence,target);return cached
    validate_edit(draft,evidence,target)
    shape={"type":"object","required":["scenes"],"properties":{"scenes":{"type":"array","items":{
      "type":"object","required":["scene_id","narration"],"properties":{"scene_id":{"type":"integer"},"narration":{"type":"string"}}}}}}
    instruction=(
      "You are a documentary dialogue editor. Polish this ORIGINAL director's draft for an attentive, natural human narrator. "
      "Preserve every scene ID and scene order. Return the entire narration of every scene, even when unchanged. "
        "Preserve supported claims, qualifications, chronology, named people and the specified endpoint. Add no facts or quotations. "
       "Preserve concrete incidents, decisions and material constraints; never replace them with generic summaries. "
      "Keep the opening concrete and immediate: an army's expectation collides with what happens. Raise a question the ending actually answers. "
        "Make the middle escalate through choices, consequences and reversals, with clear transitions through time. "
      "Give each passage a fresh development: someone wants something, meets an obstacle, chooses, and changes another person's situation. "
      "Improve weak passages substantively; returning every sentence unchanged is only appropriate if no better spoken version exists. "
      "Remove repeated statements about unity, legitimacy or authority when the previous passage already made the point. "
      "Keep the wry observations about rulers' contradictions and let concrete reversals provide the entertainment. Never force jokes. "
      "Put understandable stakes before an unfamiliar surname. Deliver the causes promised by the hook and avoid constant teasers. "
      "Prefer language somebody says aloud. Vary sentence length and let difficult events breathe. Understate irony; never joke about suffering. "
      "Delete repetitions and vague summary sentences. Do not make every paragraph end with a dramatic slogan. "
      "Do not force a fixed number of short sentences. Avoid trailers, lectures, breathless hype and fake mysteries. "
      "Keep the final line decisive and specific; no subscription request, channel names, chapter announcements, source codes or 'in conclusion'. "
      f"Keep total length within 8 percent of {target} words and never exceed {runtime_upper} words; each chapter stays below 450. "
      "Return only the JSON narration edit. This is an editorial pass, not a new historical-review workflow.")
    instruction+="\n"+REFERENCE_DIRECTION
    instruction+="\nEpisode direction: "+" ".join(draft.get("editorial_direction",[]))
    accepted=draft;mode="original_director_draft";error=None
    try:
        raw=api.text(instruction,{"brief":brief,"draft":draft},shape,max_output=14000,
          model=os.getenv("GEMINI_EDITOR_MODEL","gemini-3.5-flash-lite"))
        candidate=apply_edit(draft,raw);edited_words=validate_edit(candidate,evidence,target)
        if edited_words>runtime_upper:raise PipelineError("Spoken edit exceeds the runtime word budget")
        accepted=candidate;mode="original_director_draft_with_Gemini_spoken_edit"
    except PipelineError as exc:
        error=str(exc);print("Using the complete original director draft: "+error,flush=True)
    accepted=normalize_script(accepted);metrics=script_metrics(accepted)
    accepted.update(fingerprint=signature,word_count=metrics["words"],target_seconds=minutes*60,
      script_target_words_per_minute=float(os.getenv("SCRIPT_TARGET_WPM","160")),provenance=mode)
    save_json(path,accepted);save_json(directory/"writing-metrics.json",metrics)
    save_json(directory/"editorial-writing.json",{"mode":mode,"model_error":error,
      "opening":accepted["scenes"][0]["narration"],"ending":accepted["scenes"][-1]["narration"],
      "word_count":metrics["words"],"chapters":metrics["chapter_words"],"manual_approval_required":False})
    (directory/"script.txt").write_text("\n\n".join(s["narration"] for s in accepted["scenes"]))
    return accepted
