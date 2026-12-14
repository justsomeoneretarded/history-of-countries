"""Topic-independent Gemini writing and direction for layered doodle explainers."""
from __future__ import annotations
import math
import os
import re
from pathlib import Path
from .core import PipelineError, key, read_json, save_json
from .script import CHAPTERS, BANNED
from .voices import target_word_rate

VERSION = "doodle-story-v1"
KINDS = ("person", "crowd", "book", "open_book", "document", "scroll", "church",
         "building", "crown", "globe", "scales", "door", "bridge", "hand", "chain",
         "heart", "cross", "tree", "lightbulb", "clock", "shield", "gear", "coins",
         "question", "mountain", "ballot", "box", "flame", "drawing")
LAYOUTS = ("central", "comparison", "sequence", "radial", "choice")
POSES = ("neutral", "talk", "point", "read", "think", "offer", "reach", "walk", "celebrate", "sad")
EXPRESSIONS = ("neutral", "curious", "happy", "worried", "sad")
ADORNMENTS = ("none", "beard", "cap", "beard_cap", "glasses", "hair", "robe")
def obj(properties):
    return {"type": "object", "required": list(properties), "properties": properties}
def array(item):
    return {"type": "array", "items": item}
S = {"type": "string"}
OUTLINE_SCHEMA = obj({
    "question": S, "promise": S, "youtube_title": S, "description": S,
    "thumbnail_headline": S,
    "chapters": array(obj({"chapter": {"type": "string", "enum": CHAPTERS},
                           "purpose": S, "beats": array(S)}))
})
CHAPTER_SCHEMA = obj({"scenes": array(obj({"narration": S, "visual_concept": S}))})
NODE_SCHEMA = obj({"id": S, "kind": {"type": "string", "enum": KINDS}, "label": S,
    "pose": {"type": "string", "enum": POSES},
    "expression": {"type": "string", "enum": EXPRESSIONS},
    "adornment": {"type": "string", "enum": ADORNMENTS},
    "paths": array(S)})
SHOT_SCHEMA = obj({"beat_id": S, "layout": {"type": "string", "enum": LAYOUTS},
    "visual_reason": S, "nodes": array(NODE_SCHEMA),
    "links": array(obj({"from": S, "to": S, "style": {"type": "string", "enum": ["arrow", "both", "broken"]}}))})
BOARD_SCHEMA = obj({"shots": array(SHOT_SCHEMA)})

DIRECTION = (
    "Write an original, engaging spoken explainer for one curious adult. Begin with a concrete "
    "puzzle, apparent contradiction or choice whose answer matters. Introduce technical terms only "
    "when needed and explain them in ordinary language. Build an argument through examples, "
    "decisions, causes and consequences. Keep the listener oriented without announcing chapters. "
    "Use connected conversational sentences, contractions, varied lengths and understated original wit. "
    "Each passage must advance the explanation; avoid repeated summaries, rhetorical padding, "
    "grand slogans and trailer-style fragments. Treat sincerely held views and human suffering fairly. "
    "Represent competing positions as their informed adherents would recognize them. Distinguish "
    "internal variations and uncertainty where material. No invented quotes, statistics, motives or "
    "claims about what all members of a group believe. No citations, branding, production directions, "
    "subscription requests or headings in narration. The ending answers the opening question. "
    "No manual fact-review stage is requested. Avoid these words or phrases: " + ", ".join(BANNED) + ". "
    "Never copy a reference creator's jokes, wording, characters or visual signature."
)

def write(api, request, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    fingerprint = key(VERSION, request["title"], request["brief"], request["minutes"])
    path = directory / "script.json"
    if path.exists() and read_json(path).get("fingerprint") == fingerprint:
        return read_json(path)
    outline_path = directory / ("outline-" + fingerprint + ".json")
    if outline_path.exists():
        outline = read_json(outline_path)
    else:
        outline = api.text(DIRECTION +
            "\nPlan a five-part explanation using these internal chapter IDs in order: " +
            ", ".join(CHAPTERS) + ". For conceptual subjects, Roots establishes definitions, "
            "Catalyst exposes the disagreement or mechanism, Turning Point tests it with concrete "
            "comparisons, and Aftermath explains the practical difference. Allocate distinct content "
            "to each chapter. Return one strong search-friendly YouTube title, an accurate description "
            "without fabricated sources, and a thumbnail headline of 2–4 words.",
            {"title": request["title"], "brief": request["brief"],
             "target_minutes": request["minutes"]}, OUTLINE_SCHEMA, max_output=5000)
        chapters = outline.get("chapters", [])
        if len(chapters) != 5 or [x.get("chapter") for x in chapters] != CHAPTERS:
            raise PipelineError("Explainer outline must contain the five ordered chapters")
        save_json(outline_path, outline)
    target = round(request["minutes"] * target_word_rate(request["voice"]))
    budgets = [round(target * fraction) for fraction in (.085, .215, .27, .27)]
    budgets.append(target - sum(budgets))
    overflow = sum(max(0, value - 435) for value in budgets)
    budgets = [min(435, value) for value in budgets]
    for position in (1, 4, 0, 2, 3):
        extra = min(overflow, 435 - budgets[position])
        budgets[position] += extra
        overflow -= extra
    merged = []
    for index, (chapter, budget) in enumerate(zip(CHAPTERS, budgets)):
        checkpoint = directory / "chapters" / (fingerprint + "-" + str(index) + ".json")
        count = max(1, round(budget / 43))
        payload = {"title": request["title"], "brief": request["brief"],
                   "opening_question": outline["question"], "ending_promise": outline["promise"],
                   "whole_outline": outline["chapters"], "this_chapter": outline["chapters"][index],
                   "previous_ending": merged[-1]["narration"] if merged else "",
                   "spoken_word_budget": budget, "suggested_passages": count}
        instruction = DIRECTION + (
            "\nWrite ONLY " + chapter + ", about " + str(budget) + " spoken words, in "
            + str(count) + " passages of roughly 25–65 words. Never repeat an earlier introduction. "
            "Do not spend this chapter's words on another chapter's material. "
            "visual_concept is an internal, concrete drawable idea; it is never spoken or displayed. "
            "Stay below 440 spoken words in this chapter."
        )
        if checkpoint.exists():
            part = read_json(checkpoint)
        else:
            part = api.text(instruction, payload, CHAPTER_SCHEMA, max_output=5000)
            save_json(checkpoint, part)
        def problems(value):
            scenes = value.get("scenes", [])
            words = sum(len(x.get("narration", "").split()) for x in scenes)
            banned = [word for word in BANNED if any(re.search(r"\b" + re.escape(word) + r"\b",
                      x.get("narration", ""), re.I) for x in scenes)]
            return (not scenes or words < max(4, budget * .72) or words > min(440, budget * 1.28)
                    or any(not x.get("narration", "").strip() or len(x["narration"].split()) > 110 for x in scenes)
                    or bool(banned))
        if problems(part):
            part = api.text(instruction + "\nRevise this draft once for its word budget, complete "
                "passages and banned phrases. Preserve the argument and supported details.",
                {**payload, "draft": part}, CHAPTER_SCHEMA, max_output=5000)
            if problems(part):
                raise PipelineError("Explainer chapter needs a bounded writing correction: " + chapter)
            save_json(checkpoint, part)
        for scene in part["scenes"]:
            merged.append({"scene_id": len(merged) + 1, "chapter": chapter,
                           "narration": scene["narration"].strip(),
                           "visual_concept": scene.get("visual_concept", ""),
                           "asset_search_term": "", "location": "", "date_label": ""})
        print("EXPLAINER_WRITING " + chapter + " " +
              str(sum(len(s["narration"].split()) for s in part["scenes"])) + " words", flush=True)
    script = {"title": request["title"], "summary": outline["question"], "outline": outline,
              "scenes": merged, "fingerprint": fingerprint,
              "word_count": sum(len(s["narration"].split()) for s in merged),
              "provenance": "Original Gemini explainer; topic and argument supplied at runtime"}
    save_json(path, script)
    return script

def timed_beats(script, speech, fps=30):
    """Split actual aligned narration into whole-frame visual beats of about 3–6 seconds."""
    spoken = {row["scene_id"]: row for row in speech["scenes"]}
    beats = []
    offset = 0.
    previous_frame = 0
    for scene in script["scenes"]:
        row = spoken[scene["scene_id"]]
        end_frame = round((offset + row["duration"]) * fps)
        scene_frames = end_frame - previous_frame
        count = max(1, math.ceil(scene_frames / (5.7 * fps)))
        for index in range(count):
            first = previous_frame + round(index * scene_frames / count)
            last = previous_frame + round((index + 1) * scene_frames / count)
            if last <= first:
                continue
            words = [w["word"] for w in row["words"]
                     if first / fps <= offset + (w["start"] + w["end"]) / 2 < last / fps]
            beats.append({"beat_id": "B" + str(len(beats) + 1).zfill(4),
                "scene_id": scene["scene_id"], "chapter": scene["chapter"],
                "start_frame": first, "frames": last - first, "fps": fps,
                "spoken_excerpt": " ".join(words), "passage": scene["narration"],
                "visual_concept": scene.get("visual_concept", "")})
        offset += row["duration"]
        previous_frame = end_frame
    return beats

def normalize_shot(raw, beat):
    """Validate drawing data; never evaluate model code, HTML, SVG or file references."""
    nodes = []
    for index, value in enumerate(raw.get("nodes", [])[:5]):
        if not isinstance(value, dict):
            continue
        ident = str(value.get("id", index))[:32]
        if any(n["id"] == ident for n in nodes):
            ident = str(index)
        kind = value.get("kind", "question")
        if kind not in KINDS:
            kind = "question"
        label = " ".join(str(value.get("label", "")).split()[:5])[:64]
        nodes.append({"id": ident, "kind": kind, "label": label,
            "pose": value.get("pose") if value.get("pose") in POSES else "talk",
            "expression": value.get("expression") if value.get("expression") in EXPRESSIONS else "neutral",
            "adornment": value.get("adornment") if value.get("adornment") in ADORNMENTS else "none",
            "paths": [s for s in value.get("paths", [])[:24]
                      if isinstance(s, str) and len(s) <= 2500 and
                      re.fullmatch(r"[MLCQZmlcqz0-9eE.,+\s-]+", s)]})
    if not nodes:
        raise PipelineError("Gemini returned an empty drawing for " + beat["beat_id"])
    from .doodle_art import Pen
    for node in nodes:
        if node["kind"] == "drawing":
            if not node["paths"]:
                raise PipelineError("Custom drawing has no safe paths")
            pen = Pen(16, supersample=1)
            try:
                for path in node["paths"]:
                    pen.path(path)
            except (ValueError, OverflowError) as exc:
                raise PipelineError("Invalid custom drawing path") from exc
    ids = {n["id"] for n in nodes}
    links = [x for x in raw.get("links", [])[:8] if isinstance(x, dict)
             and x.get("from") in ids and x.get("to") in ids and x["from"] != x["to"]]
    return {**beat, "layout": raw.get("layout") if raw.get("layout") in LAYOUTS else "central",
            "visual_reason": str(raw.get("visual_reason", ""))[:500],
            "nodes": nodes, "links": links}

def direct(api, script, speech, directory):
    directory = Path(directory)
    beats = timed_beats(script, speech)
    signature = key(VERSION, script["fingerprint"], speech["fingerprint"], beats)
    path = directory / "storyboard.json"
    if path.exists() and read_json(path).get("fingerprint") == signature:
        return read_json(path)
    shots = []
    for start in range(0, len(beats), 12):
        batch = beats[start:start + 12]
        cache = directory / "direction" / (signature + "-" + str(start) + ".json")
        if cache.exists():
            response = read_json(cache)
        else:
            response = api.text(
                "Act as an original whiteboard/doodle explainer director. Illustrate each supplied "
                "spoken_excerpt in its passage context with one clear, concrete composition. The "
                "viewer must understand the relationship, not just see decorations beside text. "
                "Use 1–4 nodes (5 only if essential) with sparse, short labels of 0–4 words. A label "
                "names a person, object, distinction or date; never copy an entire sentence. "
                "Use human decisions, exchanges, doors, books, scales, hands, bridges or other apt "
                "visual metaphors. Choose the metaphor from the actual subject; do not force one "
                "symbol into every shot. Vary layouts and subjects across the sequence. Recurring "
                "named figures must retain the same adornment throughout. Anonymous characters "
                "need not resemble any real person. No on-screen channel name, source code, "
                "citations, scene/chapter title, ornamental words or repeated slogan. "
                "The renderer animates person poses, hands, drawing reveals and arrow flow. "
                "Make those movements express the argument. A comparison layout puts nodes in "
                "two columns; sequence is a left-to-right progression; radial surrounds a center. "
                "Links refer to node IDs. Use arrows only for a meaningful relationship, not for "
                "decoration. Choose book/open_book for texts, document/scroll for statements, and "
                "person for people. Do not reduce a named thinker to a document. "
                "For an object absent from the icon vocabulary, kind=drawing permits original "
                "vector paths in a 0..100 coordinate square, using ONLY M,L,C,Q,Z commands with "
                "absolute numbers. Use 3–16 simple paths; no text or executable SVG. Otherwise paths=[]. "
                "Only choose question for a genuinely posed question. Return one shot for every "
                "beat_id, preserving IDs and order. Do not invent facts or new narration.",
                {"title": script["title"], "argument": script["summary"],
                 "previous_shots": [{"layout": s["layout"],
                     "subjects": [(n["kind"], n["label"]) for n in s["nodes"]]} for s in shots[-3:]],
                 "established_people": {n["label"]: n["adornment"] for s in shots for n in s["nodes"]
                                        if n["kind"] == "person" and n["label"]},
                 "beats": batch}, BOARD_SCHEMA, max_output=11500)
            save_json(cache, response)
        for attempt in range(2):
            try:
                returned = {r.get("beat_id"): r for r in response.get("shots", []) if isinstance(r, dict)}
                missing = [b["beat_id"] for b in batch if b["beat_id"] not in returned]
                if missing:
                    raise PipelineError("Missing beat IDs: " + ", ".join(missing))
                new_shots = [normalize_shot(returned[b["beat_id"]], b) for b in batch]
                break
            except (PipelineError, TypeError, ValueError, KeyError) as exc:
                if attempt:
                    raise PipelineError("Doodle batch still needs correction; other batches remain cached") from exc
                response = api.text(
                    "Repair this doodle direction batch once. Return every requested beat ID exactly "
                    "once, with 1–4 drawable nodes, safe numeric M/L/C/Q/Z paths for custom drawings, "
                    "sparse labels and links referencing existing node IDs. Preserve its relevant "
                    "illustrations and argument. No new narration, citations or branding.",
                    {"beats": batch, "draft": response, "repair": str(exc)},
                    BOARD_SCHEMA, max_output=11500)
                save_json(cache, response)
        established = {n["label"].casefold(): n["adornment"] for shot in shots for n in shot["nodes"]
                       if n["kind"] == "person" and n["label"]}
        for shot in new_shots:
            for node in shot["nodes"]:
                if node["kind"] == "person" and node["label"]:
                    token = node["label"].casefold()
                    node["adornment"] = established.setdefault(token, node["adornment"])
        shots.extend(new_shots)
        print("EXPLAINER_DIRECTION " + str(len(shots)) + "/" + str(len(beats)), flush=True)
    result = {"fingerprint": signature, "shots": shots, "fps": 30,
              "frames": sum(s["frames"] for s in shots),
              "animation": "Layered, independently animated original vector drawings"}
    save_json(path, result)
    return result
