"""Keep introduced people recognizable without repeating formal regnal names."""
from __future__ import annotations
import copy,re
from collections import Counter,defaultdict
from .presentation import _NON_PERSON,_ROMAN_VALUE,display_date,year_words

_ROYAL=re.compile(r"\b(?:(?P<title>King|Queen|Emperor|Empress|Pope|Tsar|Czar|Sultan|Prince|Princess|Duke|Duchess)\s+)?(?P<name>[A-Z][A-Za-zÀ-ÿ’'-]+)\s+(?P<number>[IVX]+)\b")

def consistent_references(original,edited):
    """Restore the source's short names, retaining introductions and distinctions.

    Original formal references remain formal. A newly added first introduction
    also stays formal. Multiple rulers sharing a name retain their numerals.
    No person, role, date or alias is invented.
    """
    result=copy.deepcopy(edited)
    before={scene["scene_id"]:scene for scene in original["scenes"]}
    original_text=" ".join(scene["narration"] for scene in original["scenes"])
    families=defaultdict(set)
    for scene in [*original["scenes"],*result["scenes"]]:
        for match in _ROYAL.finditer(scene["narration"]):
            name,number=match["name"],match["number"]
            if name.casefold() not in _NON_PERSON and number in _ROMAN_VALUE:
                families[name].add(number)
    royal_names={m["name"] for scene in [*original["scenes"],*result["scenes"]]
                 for m in _ROYAL.finditer(scene["narration"]) if m["title"]}
    eligible=set()
    for name,numbers in families.items():
        if len(numbers)!=1:continue
        if next(iter(numbers)) in {"I","V","X"} and name not in royal_names:continue
        # A bare/possessive short name must already be part of the source's
        # language. Do not shorten unfamiliar entities just from capitalization.
        pattern=r"\b"+re.escape(name)+r"\b(?!\s+[IVX]+\b)"
        if re.search(pattern,original_text):eligible.add(name)
    introduced=set();changes=[]
    for scene in result["scenes"]:
        source=before[scene["scene_id"]]["narration"]
        allowance=Counter((m["name"],m["number"]) for m in _ROYAL.finditer(source))
        used=Counter()
        def shorten(match):
            name,number,title=match["name"],match["number"],match["title"]
            if name not in eligible or number not in _ROMAN_VALUE:return match.group()
            pair=(name,number);limit=allowance[pair]
            if pair not in introduced:limit=max(1,limit)
            used[pair]+=1;introduced.add(pair)
            if used[pair]<=limit:return match.group()
            replacement=name
            if title and re.search(r"\b"+re.escape(title)+r"\s+"+re.escape(name)+r"\b",source):
                replacement=title+" "+name
            changes.append({"scene_id":scene["scene_id"],"before":match.group(),"after":replacement})
            return replacement
        scene["narration"]=_ROYAL.sub(shorten,scene["narration"])
    anchor=False
    if result["scenes"]:
        first=result["scenes"][0];label=display_date(first.get("date_label",""));text=first["narration"]
        if re.fullmatch(r"[12]\d{3}",label):
            words=" ".join(re.sub(r"[-–—]"," ",text).casefold().split())
            spoken=year_words(int(label))
            if not re.search(r"\b[12]\d{3}\b",text) and spoken not in words:
                # An explicit scene year is already part of this accepted story.
                # Keep proper-name capitalization after the new calendar bridge.
                text=re.sub(r"^(The|A|An|This|That|These|Those|He|She|They|It)\b",
                            lambda m:m[0].lower(),text)
                first["narration"]="In "+label+", "+text
                anchor=True
    return result,{"shortened_added_formal_references":changes,
                   "opening_calendar_anchor_added":anchor,
                   "policy":"Keep original formal names and first introductions; restore existing short references elsewhere."}
