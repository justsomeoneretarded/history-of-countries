"""Local, quota-free check of the script against the stored research sources.

Runs after writing and before narration, footage research or rendering, so a
problem is caught before the expensive stages. It does not prove the script is
true: it catches the most common AI-writing failures, a year or a named person
that none of the stored evidence mentions.
"""
from __future__ import annotations

import os
import re

from .core import PipelineError, read_json, save_json

YEAR = re.compile(
    r"\b(?:(\d{1,4})\s*(BCE|BC|CE|AD)\b|(?:AD|CE)\s+(\d{1,4})\b|(1\d{3}|20\d{2})(s)?\b)",
    re.I,
)
# Two or more capitalised words in a row: "Haile Selassie", "Oreste Baratieri".
NAME = re.compile(r"\b[A-Z][a-z'’\-]+(?:\s+(?:of|de|da|von|van|the|al|bin|ibn)?\s*[A-Z][a-z'’\-]+)+\b")
# Capitalised words that often begin a sentence or a phrase but are not names.
NOT_NAMES = {
    "a", "an", "and", "as", "at", "but", "by", "during", "each", "even", "for", "from", "he", "her",
    "his", "how", "if", "in", "it", "its", "just", "later", "meanwhile", "no", "not", "now", "of",
    "on", "once", "one", "only", "or", "so", "soon", "she", "still", "that", "the", "their", "then",
    "there", "these", "they", "this", "those", "to", "under", "until", "we", "what", "when", "where",
    "while", "who", "why", "with", "within", "without", "yet", "after", "before", "by", "across",
    "against", "among", "around", "because", "between", "both", "despite", "inside", "instead",
    "january", "february", "march", "april", "may", "june", "july", "august", "september",
    "october", "november", "december", "monday", "tuesday", "wednesday", "thursday", "friday",
    "saturday", "sunday",
}


def years(text):
    """Return the distinct year mentions in text, as {label: search_patterns}."""
    found = {}
    for match in YEAR.finditer(text or ""):
        era_number, era, prefixed, plain, decade = match.groups()
        if era_number:
            label = f"{era_number} {era.upper()}"
            patterns = [rf"\b{era_number}\s*(?:BCE|BC|B\.C\.|B\.C\.E\.|CE|AD|A\.D\.|C\.E\.)"]
            if era.upper() in ("AD", "CE"):
                patterns.append(rf"\b{era_number}\b")
        elif prefixed:
            label = f"AD {prefixed}"
            patterns = [rf"\b{prefixed}\b"]
        elif decade:
            label = plain + "s"
            patterns = [rf"\b{plain[:3]}\d\b"]  # any year in that decade
        else:
            label = plain
            patterns = [rf"\b{plain}\b"]
        found.setdefault(label, patterns)
    return found


def names(text):
    """Return multi-word proper names, with leading sentence words removed."""
    found = set()
    for match in NAME.finditer(text or ""):
        words = match.group(0).split()
        while words and words[0].casefold() in NOT_NAMES:
            words = words[1:]
        while words and words[-1].casefold() in NOT_NAMES:
            words = words[:-1]
        if len(words) >= 2:
            found.add(" ".join(words))
    return found


def _name_supported(name, text):
    folded = text.casefold()
    if name.casefold() in folded:
        return True
    # "Emperor Menelik" or "Menelik II" is supported by "Menelik"; require every
    # distinctive word (3+ letters, not a title) to appear somewhere.
    titles = {"emperor", "empress", "king", "queen", "prince", "princess", "general", "president",
              "prime", "minister", "sultan", "pope", "saint", "lord", "lady", "sir", "dr", "ras", "negus"}
    words = [w for w in re.findall(r"[a-z'’\-]+", name.casefold()) if len(w) >= 3 and w not in titles]
    return bool(words) and all(re.search(r"\b" + re.escape(w) + r"\b", folded) for w in words)


def check(script, evidence):
    sources = {s["id"]: s.get("extract", "") for s in evidence.get("sources", [])}
    everything = "\n".join(sources.values())
    findings = []
    for scene in script.get("scenes", []):
        cited = "\n".join(sources.get(sid, "") for sid in scene.get("source_ids", []))
        narration = scene.get("narration", "")
        text = narration + "\n" + str(scene.get("date_label", ""))
        base = {"scene_id": scene.get("scene_id"), "chapter": scene.get("chapter"),
                "cited_sources": scene.get("source_ids", [])}
        for label, patterns in years(text).items():
            if any(re.search(p, cited, re.I) for p in patterns):
                status = "supported"
            elif any(re.search(p, everything, re.I) for p in patterns):
                status = "in_other_source"
            else:
                status = "unsupported"
            findings.append({**base, "kind": "date", "value": label, "status": status})
        for name in sorted(names(narration)):
            status = ("supported" if _name_supported(name, cited)
                      else "in_other_source" if _name_supported(name, everything) else "unsupported")
            findings.append({**base, "kind": "name", "value": name, "status": status})
    unsupported = [f for f in findings if f["status"] == "unsupported"]
    return {
        "checked": len(findings),
        "supported": sum(f["status"] == "supported" for f in findings),
        "in_other_source": sum(f["status"] == "in_other_source" for f in findings),
        "unsupported": len(unsupported),
        "unsupported_items": [f"scene {f['scene_id']}: {f['kind']} {f['value']}" for f in unsupported],
        "passed": not unsupported,
        "findings": findings,
        "note": "Dates and multi-word names only, checked against the stored source extracts. "
                "A person should still check claims before publishing.",
    }


def strict(request=None):
    value = (request or {}).get("fact_check_strict")
    if value is None:
        value = os.getenv("FACT_CHECK_STRICT", "0")
    return str(value).lower() in ("1", "true", "yes")


def run(work, output, request=None):
    """Write fact-check.json. Never spends provider quota. In strict mode an
    unsupported date or name stops the run before narration and footage work."""
    script_path, research_path = work / "script.json", work / "research.json"
    if not script_path.exists() or not research_path.exists():
        return None
    report = check(read_json(script_path), read_json(research_path))
    report["strict"] = strict(request)
    save_json(output / "fact-check.json", report)
    save_json(work / "fact-check.json", report)
    for item in report["unsupported_items"]:
        print(f"FACT CHECK: {item} is not in any stored source. Verify before publishing.", flush=True)
    print(f"FACT_CHECK {report['supported']} supported, {report['in_other_source']} in another source, "
          f"{report['unsupported']} unsupported", flush=True)
    if report["strict"] and not report["passed"]:
        raise PipelineError(f"Fact check: {report['unsupported']} date(s) or name(s) are not in any stored "
                            "source; see fact-check.json. Writing is saved; no narration quota was spent.")
    return report
