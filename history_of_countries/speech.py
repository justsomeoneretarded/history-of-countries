from __future__ import annotations
import os
import re
import time
from pathlib import Path
from .core import ROOT, PipelineError, duration, key, save_json, read_json


def clean_words(text):
    return re.findall(r"[\w’'-]+", text.casefold())

def transcript(audio, recognizer, vocabulary=None):
    hints={"initial_prompt":"Names and places: "+vocabulary} if vocabulary else {}
    segments, _ = recognizer.transcribe(str(audio), language='en', beam_size=5, word_timestamps=True,
        vad_filter=True, condition_on_previous_text=False,**hints)
    cues, words = [], []
    for segment in segments:
        cues.append({'start':float(segment.start),'end':float(segment.end),'text':segment.text.strip()})
        for word in segment.words or []:
            words.append({'word':word.word.strip(),'start':float(word.start),'end':float(word.end)})
    return cues, words

def caption_groups(words, maximum=3):
    result, group = [], []
    for word in words:
        # Whisper can return empty/negative/zero duration words. Exclude invalid intervals.
        if not word.get('word','').strip() or word['end']<=word['start']:
            continue
        # Keep a written regnal number with its name at a caption boundary.
        if (group and len(group)>=maximum and maximum>1 and
                re.fullmatch(r"[IVX]+[,.;:!?]?",word["word"]) and
                re.match(r"[A-Z][A-Za-zÀ-ÿ’'-]+$",group[-1]["word"]) and
                word["start"]-group[-1]["end"]<=.35):
            tail=group.pop()
            if group:
                result.append({'start':group[0]['start'],'end':group[-1]['end'],'text':' '.join(x['word'] for x in group)})
            group=[tail]
        if group and (len(group)>=maximum or word['start']-group[-1]['end']>.35):
            result.append({'start':group[0]['start'],'end':group[-1]['end'],'text':' '.join(x['word'] for x in group)})
            group=[]
        group.append(word)
        if re.search(r'[.!?;:]$',word['word']):
            result.append({'start':group[0]['start'],'end':group[-1]['end'],'text':' '.join(x['word'] for x in group)})
            group=[]
    if group:
        result.append({'start':group[0]['start'],'end':group[-1]['end'],'text':' '.join(x['word'] for x in group)})
    return result

def _align_written(script, words):
    """Map written tokens to ASR timings; preserve names/spelling and monotone timing.

    This is transcript-assisted alignment, not a claim of phoneme-level forced alignment.
    Unmatched spans interpolate only between real ASR anchors, and are reported in QA.
    """
    from difflib import SequenceMatcher
    tokens = script.split()
    left = [re.sub(r'\W','',x.casefold()) for x in tokens]
    right = [re.sub(r'\W','',x['word'].casefold()) for x in words]
    anchors={}
    for block in SequenceMatcher(None,left,right,autojunk=False).get_matching_blocks():
        for i in range(block.size):
            anchors[block.a+i] = words[block.b+i]
    if not words:
        raise PipelineError('Speech recognizer returned no word timings')
    result=[]
    for i, token in enumerate(tokens):
        if i in anchors:
            start,end=anchors[i]['start'],anchors[i]['end']
        else:
            prev=max((j for j in anchors if j<i),default=-1)
            nxt=min((j for j in anchors if j>i),default=len(tokens))
            beginning=anchors[prev]['end'] if prev>=0 else words[0]['start']
            ending=anchors[nxt]['start'] if nxt<len(tokens) else words[-1]['end']
            width=max(.02,(ending-beginning)/max(1,nxt-prev-1))
            start=beginning+(i-prev-1)*width
            end=start+width
        start=max(start,result[-1]['end'] if result else 0)
        result.append({'word':token,'start':start,'end':max(start+.02,end),'interpolated':i not in anchors})
    return result



def align_written(script, words):
    """Align expanded speech, then restore the exact written names and dates.

    One written 'II' can cover 'the Second'; a year can cover several spoken
    words. Neither changes scene token counts, caption spelling or audio.
    """
    from .presentation import spoken_units
    from .speech_verify import spoken_form
    planned = spoken_units(script, transform=spoken_form)
    expected = [word for unit in planned for word in unit["spoken"]]
    source = []
    for row in words:
        pieces = row.get("word", "").split()
        if not pieces or row["end"] <= row["start"]: continue
        width = (row["end"]-row["start"])/len(pieces)
        for index, piece in enumerate(pieces):
            source.append({"word":piece, "start":row["start"]+index*width, "end":row["start"]+(index+1)*width})
    if not source: raise PipelineError("Speech recognizer returned no word timings")
    heard_units = spoken_units(" ".join(row["word"] for row in source), transform=spoken_form)
    expanded = []
    for row, unit in zip(source, heard_units):
        count = len(unit["spoken"])
        for index, word in enumerate(unit["spoken"]):
            width = (row["end"]-row["start"])/max(1,count)
            expanded.append({"word":word, "start":row["start"]+index*width, "end":row["start"]+(index+1)*width})
    aligned = _align_written(" ".join(expected), expanded)
    result = []; cursor = 0
    for unit in planned:
        count = len(unit["spoken"]); part = aligned[cursor:cursor+count]; cursor += count
        if not part: raise PipelineError("A spoken reference lost its written caption token")
        result.append({"word":unit["display"],"start":part[0]["start"],"end":part[-1]["end"],
                       "interpolated":any(row["interpolated"] for row in part)})
    return result
