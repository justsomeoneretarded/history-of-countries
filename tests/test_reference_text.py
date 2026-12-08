"""Spoken references, canonical captions and minimal calendar labels."""
import sys
from types import SimpleNamespace
import numpy as np
import pytest
import soundfile as sf
from history_of_countries.presentation import spoken_text,spoken_units,display_date,year_words
from history_of_countries.speech_verify import spoken_form,speech_check
from history_of_countries.speech import align_written,caption_groups
from history_of_countries import gemini_speech,narration_audio

@pytest.mark.parametrize("written,expected",[
    ("March 1896. The army advances.", "March eighteen ninety six. The army advances."),
    ("By March 1905 the gates open.", "By March nineteen oh five the gates open."),
    ("In 1905, Menelik II sends a letter.", "In nineteen oh five, Menelik the Second sends a letter."),
    ("By 1935, the government changes.", "By nineteen thirty five, the government changes."),
    ("In 2001 the gates open.", "In two thousand one the gates open."),
    ("By 2022 the talks end.", "By twenty twenty two the talks end."),
    ("Louis XV meets King George V. George V returns.", "Louis the Fifteenth meets King George the Fifth. George the Fifth returns."),
    ("Louis XIV meets King George V.", "Louis the Fourteenth meets King George the Fifth."),
    ("Queen Elizabeth I meets Pope John Paul II.", "Queen Elizabeth the First meets Pope John Paul the Second."),
    ("World War II changes Chapter IV.", "World War II changes Chapter Four."),
    ("King Charles III welcomes Malcolm X.", "King Charles the Third welcomes Malcolm X."),
    ("When I arrived, Phase II began.", "When I arrived, Phase II began."),
    ("They spent from 1900–2000 dollars.", "They spent from 1900 to 2000 dollars."),
    ("They bought 1905 rifles and spent 2001 dollars.", "They bought 1905 rifles and spent 2001 dollars."),
    ("By 1900 soldiers were already waiting.", "By 1900 soldiers were already waiting."),
    ("From 1896–1905, the court changes.", "From eighteen ninety six to nineteen oh five, the court changes."),
    ("In the 1930s the towns grow.", "In the nineteen thirties the towns grow."),
    ("In 44 BCE the gates close.", "In forty four B C E the gates close."),
])
def test_spoken_calendar_and_regnal_references_without_rewriting_counts_or_initials(written,expected):
    assert spoken_form(written)==expected
    assert spoken_form(expected)==expected

@pytest.mark.parametrize("written,label",[
    ("In 1896","1896"),("Year: 1905","1905"),("1865 - 1875","1865–1875"),
    ("circa 800 BCE","c. 800 BCE"),("1930s","1930s"),("7th–9th century CE","7th–9th century CE"),
    ("1896-03-01","1 March 1896"),("Menelik II — subscribe now",""),
    ("1896 | sources: channel name",""),("", ""),
])
def test_calendar_labels_stay_compact_without_channel_or_editorial_prose(written,label):
    assert display_date(written)==label

def test_written_name_and_year_share_the_timings_of_their_spoken_expansions():
    script="In 1905, Menelik II opened the gate."
    heard="In nineteen oh five Menelik the Second opened the gate".split()
    rows=[{"word":word,"start":i*.25,"end":(i+1)*.25} for i,word in enumerate(heard)]
    aligned=align_written(script,rows)
    assert [row["word"] for row in aligned]==script.split()
    assert aligned[1]["start"]==pytest.approx(.25)
    assert aligned[1]["end"]==pytest.approx(1.)
    assert aligned[3]["start"]==pytest.approx(1.25)
    assert aligned[3]["end"]==pytest.approx(1.75)
    assert not any(row["interpolated"] for row in aligned)
    assert all(a["end"]<=b["start"] for a,b in zip(aligned,aligned[1:]))

def test_numeric_asr_and_roman_asr_keep_exact_caption_spelling():
    written="In 1905, Menelik II opened the gate."
    rows=[{"word":word,"start":i*.3,"end":(i+1)*.3} for i,word in enumerate(written.split())]
    result=align_written(written,rows)
    assert [row["word"] for row in result]==written.split()
    assert not any(row["interpolated"] for row in result)
    assert speech_check(written,[{"text":"In nineteen oh five Menelik the Second opened the gate."}])["accepted"]

def test_caption_boundary_keeps_a_regnal_number_with_the_name():
    words=[{"word":word,"start":i*.2,"end":(i+1)*.2} for i,word in enumerate("They followed Menelik II into town.".split())]
    cues=caption_groups(words)
    assert any("Menelik II" in row["text"] for row in cues)
    assert " ".join(row["text"] for row in cues)=="They followed Menelik II into town."

@pytest.mark.parametrize("provider",["Gemini","Chatterbox"])
def test_shared_speech_pipeline_sends_spoken_forms_and_exports_written_captions(tmp_path,monkeypatch,provider):
    # Synthetic transport fixture. It does not claim either real voice was heard.
    monkeypatch.setitem(sys.modules,"faster_whisper",SimpleNamespace(WhisperModel=lambda *a,**kw:object()))
    monkeypatch.setattr(narration_audio,"master",lambda audio,directory:(audio,{}))
    written="In 1905, King Arden IV opened the gate."
    heard=[{"word":word,"start":i*.25,"end":(i+1)*.25} for i,word in enumerate(written.split())]
    monkeypatch.setattr(gemini_speech,"transcript",lambda *a,**kw:([{"text":written}],heard))
    class Speaker:
        cache_identity={"test":provider}
        calls=[]
        def speech(self,text,voice,output,attempt=0):
            self.calls.append(text)
            sf.write(output,np.zeros(24000*3,dtype=np.float32),24000)
            return {"provider":provider,"model":"synthetic-transport","voice":voice}
    speaker=Speaker()
    script={"scenes":[{"scene_id":i,"chapter":chapter,"narration":written}
              for i,chapter in enumerate(gemini_speech.CHAPTERS,1)]}
    result=gemini_speech.produce(speaker,script,"Orus",tmp_path)
    assert len(speaker.calls)==5
    assert all("nineteen oh five" in text and "Arden the Fourth" in text for text in speaker.calls)
    assert all(row["verification"]["accepted"] for row in result["scenes"])
    assert all([word["word"] for word in row["words"]]==written.split() for row in result["scenes"])
    assert result["provider"]==provider
    # An accepted cache uses the same prepared speech and incurs no new calls.
    assert gemini_speech.produce(speaker,script,"Orus",tmp_path)==result
    assert len(speaker.calls)==5


def test_expanded_references_remain_inside_each_tts_request_without_losing_words(tmp_path):
    from history_of_countries.core import duration
    text=" ".join(["In nineteen oh five, the ruler opens the gate."]*60)
    class Speaker:
        def __init__(self):self.calls=[]
        def speech(self,text,voice,output,attempt=0):
            self.calls.append(text)
            sf.write(output,np.ones(24000,dtype=np.float32)*.01,24000)
            return {"provider":"Gemini","model":"synthetic-transport","voice":voice}
    speaker=Speaker();audio=tmp_path/"chapter.wav"
    record=gemini_speech.bounded_speech(speaker,text,"Orus",audio)
    assert len(speaker.calls)==2
    assert all(len(part.split())<=450 for part in speaker.calls)
    assert " ".join(speaker.calls)==text
    assert duration(audio)==pytest.approx(2.,abs=.001)
    assert len(record["tts_parts"])==2

def test_spoken_name_vocabulary_contains_newly_introduced_people_without_full_sentences():
    vocabulary=gemini_speech.name_vocabulary([{"narration":"In 1905, Arden meets Elara near the gate."}])
    assert "Arden" in vocabulary and "Elara" in vocabulary
    assert "meets" not in vocabulary and "near the gate" not in vocabulary
