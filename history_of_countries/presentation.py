"""Separate natural spoken references from concise written labels."""
from __future__ import annotations
import re

VERSION = "people-and-calendar-v1"
REFERENCE_DIRECTION = (
    "Make time and identity easy to follow. Introduce an unfamiliar person with their name and a short role "
    "already supported by this story. Link a birth name, alias or later royal name explicitly once, so the listener "
    "knows it is the same person. Use the regnal numeral for the formal introduction, then use the established short name. "
    "Do not append a numeral or full royal title every time a person is mentioned. Retain numerals where two people "
    "with the same name must be distinguished. Afterwards use one consistent short name or title; repeat the name when 'he', "
    "'she' or 'they' could refer to two people. Avoid a list of unexplained names and repeated full titles. "
    "Anchor a major time jump naturally, then use connected transitions rather than announcing a year in every sentence. "
    "Store calendar years as digits and regnal numbers as Roman numerals in narration, for example 'in 1905' and "
    "'King George VI'. The speech layer says calendar years naturally and regnal numbers as ordinals; captions keep "
    "the written forms. date_label is a short numeric calendar label, with an era or approximate marker only when "
    "needed. Preserve uncertainty and the calendar convention already used. Do not invent a role, alias, date or "
    "pronunciation. Explain relationships without adding new claims. No stage directions or phonetic spellings in captions."
)
_SMALL = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen").split()
_TENS = ("twenty thirty forty fifty sixty seventy eighty ninety").split()
_ORDINALS = ("first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth").split()
_ROMANS = ("I II III IV V VI VII VIII IX X XI XII XIII XIV XV XVI XVII XVIII XIX XX").split()
_ROMAN_VALUE = {value: index + 1 for index, value in enumerate(_ROMANS)}
_NON_PERSON = {
    "war", "world", "part", "chapter", "episode", "volume", "book", "act", "scene", "phase",
    "type", "class", "grade", "level", "mark", "model", "version", "series", "section",
    "bowl", "windows", "apollo", "saturn", "titan", "olympiad", "congress", "generation",
    "when", "where", "while", "if", "then", "and", "but", "that", "which", "as", "because",
}
_TITLES = re.compile(r"\b(?i:king|queen|emperor|empress|pope|tsar|czar|sultan|pharaoh|patriarch|grand duke)\s+(?:[A-Z][A-Za-zÀ-ÿ’\'-]+\s+){0,2}$")
_QUANTITIES = re.compile(r"\s*(?:dollars?|pounds?|euros?|people|soldiers?|troops|men|women|children|rifles?|guns?|ships?|votes?|workers?|miles?|kilomet(?:er|re)s?|meters?|metres?|tons?|tonnes?|percent|%|watts?)\b", re.I)
_TEMPORAL = re.compile(r"\b(?:in|by|since|during|around|circa|before|after|until|between|from|through|throughout|back in|the year|year was|year is)(?:\s+the(?:\s+year)?)?\s*$", re.I)
_MONTHS = "January February March April May June July August September October November December".split()

def cardinal(number):
    number = int(number)
    if number < 20: return _SMALL[number]
    if number < 100:
        return _TENS[number // 10 - 2] + (" " + _SMALL[number % 10] if number % 10 else "")
    if number < 1000:
        return _SMALL[number // 100] + " hundred" + (" " + cardinal(number % 100) if number % 100 else "")
    return cardinal(number // 1000) + " thousand" + (" " + cardinal(number % 1000) if number % 1000 else "")

def year_words(number):
    """Calendar reading, rather than a count of objects."""
    number = int(number)
    if number < 1000 or number >= 2100 or number == 1000: return cardinal(number)
    if 2000 <= number <= 2009: return "two thousand" + (" " + cardinal(number - 2000) if number > 2000 else "")
    high, low = divmod(number, 100)
    if not low: return cardinal(high) + " hundred"
    return cardinal(high) + (" oh " if low < 10 else " ") + cardinal(low)

def decade_words(number):
    number = int(number)
    if number == 2000: return "two thousands"
    ending = {0: "hundreds", 10: "tens", 20: "twenties", 30: "thirties", 40: "forties",
              50: "fifties", 60: "sixties", 70: "seventies", 80: "eighties", 90: "nineties"}
    return cardinal(number // 100) + " " + ending[number % 100]

def _replacements(text, date_label=""):
    changes = []
    year_hints = set(re.findall(r"(?<!\d)[12]\d{3}(?!\d)", str(date_label)))
    monarchs=list(re.finditer(r"\b(?P<name>[A-Z][A-Za-zÀ-ÿ’'-]+)\s+(?P<roman>XVIII|XVII|XIII|VIII|XIX|XVI|XIV|XII|VII|III|XX|XV|XI|IX|VI|IV|II|X|V|I)\b", text))
    known={(match["name"],match["roman"]) for match in monarchs
           if _TITLES.search(text[max(0,match.start()-65):match.start()])}
    for match in monarchs:
        name, roman = match["name"], match["roman"]
        if name.casefold() in _NON_PERSON: continue
        # Single letters can be a surname/initial: never turn Malcolm X or a
        # sentence beginning "When I" into a monarch.
        if roman in {"I", "V", "X"} and (name,roman) not in known: continue
        changes.append((match.start("roman"), match.end("roman"), "the " + _ORDINALS[_ROMAN_VALUE[roman]-1].title()))
    for match in re.finditer(r"(?<![\w.,])(?P<year>[12]\d{3})(?P<decade>s)?(?!\w|,\d)", text):
        year = match["year"]; tail = text[match.end():]; before = text[max(0, match.start()-65):match.start()]
        range_tail = re.match(r"\s*(?:to|and|[–—-])\s*[12]\d{3}(.*)", tail, re.I)
        if _QUANTITIES.match(tail) or (range_tail and _QUANTITIES.match(range_tail[1])): continue
        era = re.match(r"\s*(?:B\.?C\.?E?\.?|A\.?D\.?|C\.?E\.?)\b", tail, re.I)
        first = not text[:match.start()].strip() or bool(re.search(r"[.!?]\s*$", before))
        month_year = re.search(r"\b(?:" + "|".join(_MONTHS) + r")\s*$", before, re.I)
        full_date = re.search(r"\b(?:" + "|".join(_MONTHS) + r")\s+\d{1,2},?\s*$", before, re.I)
        reverse_date = re.search(r"\b\d{1,2}\s+(?:" + "|".join(_MONTHS) + r")\s*$", before, re.I)
        connected_range = re.search(r"\b[12]\d{3}\s+(?:to|and)\s*$", before, re.I)
        nearby_range = re.match(r"\s*[–—-]\s*[12]\d{3}\b", tail) or re.search(r"[12]\d{3}\s*[–—-]\s*$", before)
        if not (match["decade"] or year in year_hints or era or first or month_year or full_date or reverse_date or nearby_range or connected_range or _TEMPORAL.search(before)): continue
        value = int(year)
        if match["decade"]:
            if value % 10: continue
            value = decade_words(value)
        else: value = year_words(value)
        changes.append((match.start(), match.end(), value))
    for match in re.finditer(r"(?<!\d)(\d{1,3})(?=\s+(?:BCE|BC|CE|AD)\b)", text, re.I):
        changes.append((match.start(), match.end(), cardinal(int(match[1]))))
    for match in re.finditer(r"(?P<left>[12]\d{3})\s*(?P<dash>[–—-])\s*(?P<right>[12]\d{3})\b", text):
        if _QUANTITIES.match(text[match.end():]): continue
        changes.append((match.start("dash"), match.end("dash"), " to "))
    for match in re.finditer(r"\b(?:BCE|BC|CE|AD)\b", text):
        if (re.search(r"\d{1,4}\s*$", text[:match.start()]) or re.match(r"\s*\d{1,4}\b", text[match.end():])):
            changes.append((match.start(), match.end(), " ".join(match.group())))
    return sorted(changes)

def spoken_units(text, date_label="", transform=None):
    """One display token to one or more spoken words, with explicit provenance."""
    result = []; changes = _replacements(text, date_label)
    for token in re.finditer(r"\S+", text):
        value = token.group()
        for start, end, replacement in reversed(changes):
            if token.start() <= start < end <= token.end():
                value = value[:start-token.start()] + replacement + value[end-token.start():]
        if transform: value = transform(value + " ")
        # Speech words may split a written compound; its caption remains whole.
        value = re.sub(r"(?<=\w)[-–—](?=\w)", " ", value)
        result.append({"display": token.group(), "spoken": value.split()})
    return result

def spoken_text(text, date_label=""):
    return " ".join(word for unit in spoken_units(text, date_label) for word in unit["spoken"])

def display_date(value):
    """Format only the calendar label; never infer dates from source footage."""
    text = " ".join(str(value or "").split()).strip()
    if not text: return ""
    text = re.sub(r"^(?:(?:in|by|during|the year)\s+|year\s*:\s*)", "", text, flags=re.I)
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        from datetime import date
        try: value = date.fromisoformat(text)
        except ValueError: return ""
        text = f"{value.day} {_MONTHS[value.month-1]} {value.year}"
    text = re.sub(r"\b(?:B\.?\s*C\.?\s*E\.?)\b", "BCE", text, flags=re.I)
    text = re.sub(r"\b(?:B\.?\s*C\.?)\b", "BC", text, flags=re.I)
    text = re.sub(r"\b(?:A\.?\s*D\.?)\b", "AD", text, flags=re.I)
    text = re.sub(r"\b(?:C\.?\s*E\.?)\b", "CE", text, flags=re.I)
    text = re.sub(r"\b(?:circa|ca\.?)\s+", "c. ", text, flags=re.I)
    text = re.sub(r"\s*[–—-]\s*(?=\d)", "–", text).rstrip(".")
    text = re.sub(r"(?<=\d)(st|nd|rd|th)\b", lambda m: m[1].lower(), text, flags=re.I)
    words = re.findall(r"[A-Za-z]+", text)
    allowed = {"c", "early", "mid", "late", "century", "centuries", "bc", "bce", "ad", "ce", "s", "st", "nd", "rd", "th"}
    allowed.update(month.casefold() for month in _MONTHS)
    # This suppresses prose accidentally supplied as a date. It is not a
    # historical claim check and never changes source eligibility.
    if any(word.casefold() not in allowed for word in words) or not re.search(r"\d", text): return ""
    return text[:50]
