"""Topic-independent Gemini writing and direction for layered doodle explainers."""
from __future__ import annotations
import json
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

EXPANSION_SCHEMA = obj({"insertions": array(obj({
    "after_passage": {"type": "integer"}, "narration": S, "visual_concept": S}))})

def chapter_schema(budget, count):
    """Small, explicit passage budgets; word counts remain locally measured."""
    per_passage = budget / max(1, count)
    schema = obj({"scenes": array(obj({
        "narration": {"type": "string", "minLength": max(18, round(per_passage * 4)),
                      "maxLength": max(90, round(per_passage * 7.5))},
        "visual_concept": S}))})
    schema["properties"]["scenes"].update(minItems=count, maxItems=count)
    return schema

def split_passages(value, maximum=90):
    """Change scene boundaries only; never change, remove or summarize spoken words."""
    if not isinstance(value, dict) or not isinstance(value.get("scenes"), list):
        return value
    result = []
    for scene in value["scenes"]:
        if not isinstance(scene, dict) or not isinstance(scene.get("narration"), str):
            result.append(scene)
            continue
        text = scene["narration"].strip()
        if len(text.split()) <= maximum:
            result.append({**scene, "narration": text})
            continue
        current = []
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            words = sentence.split()
            if current and len(current) + len(words) > maximum:
                result.append({**scene, "narration": " ".join(current)})
                current = []
            while len(words) > maximum:
                result.append({**scene, "narration": " ".join(words[:maximum])})
                words = words[maximum:]
            current.extend(words)
        if current:
            result.append({**scene, "narration": " ".join(current)})
    return {**value, "scenes": result}

def chapter_diagnostics(value, budget):
    scenes = value.get("scenes", []) if isinstance(value, dict) else []
    if not isinstance(scenes, list):
        scenes = []
    texts = [scene.get("narration", "") if isinstance(scene, dict) else "" for scene in scenes]
    texts = [text if isinstance(text, str) else "" for text in texts]
    lengths = [len(text.split()) for text in texts]
    words = sum(lengths)
    minimum = max(4, math.ceil(budget * .72))
    maximum = min(440, math.floor(budget * 1.28))
    banned = [word for word in BANNED if any(
        re.search(r"\b" + re.escape(word) + r"\b", text, re.I) for text in texts)]
    issues = []
    if not scenes or any(not text.strip() for text in texts):
        issues.append("empty_passage")
    if words < minimum:
        issues.append("too_short")
    if words > maximum:
        issues.append("too_long")
    if any(length > 110 for length in lengths):
        issues.append("long_passage")
    if banned:
        issues.append("banned_phrase")
    return {"words": words, "target_words": budget, "minimum_words": minimum,
            "maximum_words": maximum, "passage_words": lengths,
            "banned_phrases": banned, "issues": issues}

def insert_passages(part, patch):
    """Apply additions between saved passages, preserving every original passage."""
    from .core import normalized
    scenes = part.get("scenes", [])
    additions = {}
    seen = {normalized(scene["narration"]) for scene in scenes}
    for addition in patch.get("insertions", []):
        if not isinstance(addition, dict):
            continue
        text = addition.get("narration")
        if not isinstance(text, str) or not text.strip() or normalized(text) in seen:
            continue
        after = addition.get("after_passage")
        if not isinstance(after, int) or isinstance(after, bool):
            continue
        after = max(-1, min(len(scenes)-1, after))
        additions.setdefault(after, []).append({
            "narration": text.strip(), "visual_concept": str(addition.get("visual_concept", ""))})
        seen.add(normalized(text))
    result = list(additions.get(-1, []))
    for index, scene in enumerate(scenes):
        result.append(scene)
        result.extend(additions.get(index, []))
    return split_passages({**part, "scenes": result})

def repair_chapter(api, part, instruction, payload, budget, checkpoint, directory, chapter):
    """Repair the measured defect, cache all additions, and retain useful partial writing."""
    part = split_passages(part)
    report = {"chapter": chapter, "initial": chapter_diagnostics(part, budget), "attempts": []}
    report_path = Path(directory) / "writing-checks" / (checkpoint.stem + ".json")
    save_json(checkpoint, part)
    save_json(report_path, report)
    previous_attempt = None
    for attempt in range(3):
        measured = chapter_diagnostics(part, budget)
        print("EXPLAINER_CHAPTER_CHECK " + json.dumps(
            {"chapter": chapter, **measured}), flush=True)
        if not measured["issues"]:
            report["accepted"] = measured
            save_json(report_path, report)
            return part
        short_only = set(measured["issues"]) == {"too_short"}
        if short_only:
            missing = max(1, budget - measured["words"])
            count = max(1, math.ceil(missing / 45))
            repair_instruction = (
                "Complete this existing chapter by ADDING new explanatory passages. Do not rewrite, "
                "shorten, repeat or summarize its existing passages. The measured word counts below "
                "are actual counts, not estimates. Supply about " + str(missing) + " NEW spoken words "
                "across " + str(count) + " additions, about " + str(round(missing / count)) +
                " words EACH. Return insertions, each with after_passage equal to the zero-based "
                "existing passage index after which it belongs (-1 means before the first). "
                "Explain missing distinctions, causes, consequences, or a concrete example that "
                "belongs in THIS chapter's outline. Do not borrow later chapters' content or add "
                "filler, repeated introductions, invented details, quotations, branding or citations. "
                "Join the existing transitions naturally. Do not repeat previous_ending; it has "
                "already been spoken. Keep the total chapter below 440 words. Avoid: " +
                ", ".join(BANNED) + ".")
            repair_payload = {**payload, "actual": measured, "additional_words_needed": missing,
                "new_passages": count,
                "existing_passages": [{"index": i, **scene} for i,scene in enumerate(part["scenes"])]}
            schema = obj({"insertions": array(obj({
                "after_passage": {"type": "integer", "enum": list(range(-1, len(part["scenes"])))},
                "narration": {"type": "string", "minLength": max(18, round(missing / count * 4))},
                "visual_concept": S}))})
            schema["properties"]["insertions"].update(minItems=count, maxItems=count)
            operation = "add_missing_explanation"
        else:
            repair_instruction = instruction + (
                "\nRepair ONLY the measured defects in actual_checks. The draft currently has "
                + str(measured["words"]) + " spoken words; the target is " + str(budget) +
                ". Banned phrases detected: " + ", ".join(measured["banned_phrases"]) +
                ". Return complete connected passages. Preserve the argument and useful details. "
                "Do not compress an under-length draft. previous_ending is context already spoken; "
                "never copy it into the new chapter.")
            repair_payload = {**payload, "actual_checks": measured, "draft": part}
            schema = chapter_schema(budget, max(1, round(budget / 43)))
            operation = "correct_measured_defects"
        repair_payload["repair_attempt"] = attempt + 1
        if previous_attempt is not None:
            repair_payload["previous_unsuccessful_or_partial_attempt"] = previous_attempt
        signature = key("doodle-chapter-repair-v2", repair_instruction, repair_payload)
        cache = Path(directory) / "writing-repairs" / (signature + ".json")
        if cache.exists():
            repaired = read_json(cache)
        else:
            repaired = api.text(repair_instruction, repair_payload, schema,
                                max_output=5000, preserve_bounds=True)
            save_json(cache, repaired)
        candidate = insert_passages(part, repaired) if short_only else split_passages(repaired)
        candidate_checks = chapter_diagnostics(candidate, budget)
        previous_attempt = candidate_checks
        # A failed correction remains reviewable, but cannot replace a better saved draft.
        progress = (not candidate_checks["issues"] or
                    (short_only and "empty_passage" not in candidate_checks["issues"] and
                     "banned_phrase" not in candidate_checks["issues"] and
                     candidate_checks["words"] <= measured["maximum_words"] and
                     candidate_checks["words"] > measured["words"]) or
                    (not short_only and len(candidate_checks["issues"]) < len(measured["issues"])))
        report["attempts"].append({"operation": operation, "cache": cache.name,
                                  "checks": candidate_checks, "retained": progress})
        if progress:
            part = candidate
            save_json(checkpoint, part)
        save_json(report_path, report)
    final = chapter_diagnostics(part, budget)
    if not final["issues"]:
        report["accepted"] = final
        save_json(report_path, report)
        return part
    raise PipelineError("Explainer " + chapter + ": " + ", ".join(final["issues"]) +
        "; " + str(final["words"]) + " words, target " + str(budget) +
        " (accepted " + str(final["minimum_words"]) + "–" + str(final["maximum_words"]) +
        "); saved writing and repair candidates retained")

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
            + str(count) + " passages averaging " + str(round(budget / count)) + " words EACH. "
            "A passage needs several connected sentences; do not reduce it to a one-sentence summary. "
            "Meet the TOTAL word budget with useful explanation. Never repeat an earlier introduction. "
            "Do not spend this chapter's words on another chapter's material. "
            "visual_concept is an internal, concrete drawable idea; it is never spoken or displayed. "
            "Stay below 440 spoken words in this chapter."
        )
        if checkpoint.exists():
            part = read_json(checkpoint)
        else:
            part = api.text(instruction, payload, chapter_schema(budget, count),
                            max_output=5000, preserve_bounds=True)
            save_json(checkpoint, part)
        part = repair_chapter(api, part, instruction, payload, budget, checkpoint, directory, chapter)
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
        label = " ".join(str(value.get("label") or "").split()[:5])[:64]
        supplied_paths = value.get("paths") or []
        if isinstance(supplied_paths, str):
            supplied_paths = [supplied_paths]
        if not isinstance(supplied_paths, list):
            supplied_paths = []
        nodes.append({"id": ident, "kind": kind, "label": label,
            "pose": value.get("pose") if value.get("pose") in POSES else "talk",
            "expression": value.get("expression") if value.get("expression") in EXPRESSIONS else "neutral",
            "adornment": value.get("adornment") if value.get("adornment") in ADORNMENTS else "none",
            "paths": [s for s in supplied_paths[:24]
                      if isinstance(s, str) and len(s) <= 2500 and
                      re.fullmatch(r"[MmLlHhVvCcSsQqTtAaZz0-9eE.,+\s-]+", s)]})
    if not nodes:
        raise PipelineError("Gemini returned an empty drawing for " + beat["beat_id"])
    from .doodle_art import Pen
    for node in nodes:
        if node["kind"] == "drawing":
            if not node["paths"]:
                raise PipelineError("Custom drawing has no safe paths: " + beat["beat_id"] + "/" + node["id"])
            pen = Pen(16, supersample=1)
            try:
                for path in node["paths"]:
                    pen.path(path)
            except (ValueError, OverflowError) as exc:
                raise PipelineError("Invalid custom drawing path: " + beat["beat_id"] + "/" + node["id"] + ": " + str(exc)) from exc
            if not pen.image.getbbox():
                raise PipelineError("Custom drawing contains no visible strokes: " + beat["beat_id"] + "/" + node["id"])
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
                "vector paths in a 0..100 coordinate square, using standard SVG path commands M,L,H,V,C,S,Q,T,A,Z with "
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
        accepted = {}
        retained_raw = {}
        for attempt in range(3):
            returned = {r.get("beat_id"): r for r in response.get("shots", []) if isinstance(r, dict)}
            issues = []
            for beat in batch:
                ident = beat["beat_id"]
                if ident in accepted:
                    continue
                raw = returned.get(ident)
                try:
                    if raw is None:
                        raise PipelineError("Missing requested beat ID")
                    accepted[ident] = normalize_shot(raw, beat)
                    retained_raw[ident] = raw
                except (PipelineError, TypeError, ValueError, KeyError) as exc:
                    issues.append({"beat_id": ident, "error": str(exc), "drawing": raw})
            if not issues:
                break
            diagnostics = {"batch_start": start, "accepted_beats": list(accepted),
                           "attempt": attempt + 1, "issues": issues}
            save_json(directory / "direction-checks" / (signature + "-" + str(start) + ".json"), diagnostics)
            print("EXPLAINER_DIRECTION_REPAIR " + json.dumps({
                "retained": len(accepted), "issues": [{"beat_id": x["beat_id"],"error": x["error"]} for x in issues]
            }), flush=True)
            if attempt == 2:
                raise PipelineError("Doodle correction failed for " +
                    "; ".join(x["beat_id"] + ": " + x["error"] for x in issues) +
                    "; valid diagrams and narration retained")
            bad_ids = {x["beat_id"] for x in issues}
            repair_schema = json.loads(json.dumps(BOARD_SCHEMA))
            if attempt == 1:
                repair_schema["properties"]["shots"]["items"]["properties"]["nodes"]["items"]["properties"]["kind"]["enum"] = [kind for kind in KINDS if kind != "drawing"]
            patch = api.text(
                "Repair ONLY the listed failed doodle beats. Other diagrams are already accepted "
                "and must not be repeated or changed. Preserve the intended subject, sparse labels "
                "and meaningful relationships. Use 1–4 drawable nodes with valid node links. "
                "Standard numeric SVG path commands M,L,H,V,C,S,Q,T,A,Z are supported. "
                "No executable SVG, external references or text inside paths. "
                + ("For this final repair, use the closest expressive BUILT-IN icons and characters "
                   "instead of custom paths. kind=drawing is excluded from the schema. " if attempt == 1 else "") +
                "Return a shot for each failed beat_id. No new narration, citations or branding.",
                {"title": script["title"], "failed_beats": [b for b in batch if b["beat_id"] in bad_ids],
                 "issues": issues}, repair_schema, max_output=6500, preserve_bounds=True)
            patched = {r.get("beat_id"): r for r in patch.get("shots", []) if isinstance(r, dict)
                       and r.get("beat_id") in bad_ids}
            combined = {**retained_raw, **patched}
            response = {"shots": [combined[b["beat_id"]] for b in batch if b["beat_id"] in combined]}
            save_json(cache, response)
        new_shots = [accepted[b["beat_id"]] for b in batch]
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
