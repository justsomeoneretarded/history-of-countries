"""Offline checks for a separate, topic-independent animated explainer pipeline."""
import copy
import json
from pathlib import Path
import shutil
import subprocess
import numpy as np
import pytest
import yaml
from PIL import Image, ImageChops
from history_of_countries import doodle_art as art, doodle_story as story, doodle_runner as runner
from history_of_countries.core import PipelineError, ffmpeg, probe, read_json

def node(ident="a", kind="person", label="Reader", **kwargs):
    return {"id":ident,"kind":kind,"label":label,"pose":"point","expression":"curious",
            "adornment":"glasses","paths":[],**kwargs}

def shot(**kwargs):
    return {"beat_id":"B0001","scene_id":1,"chapter":"Hook","start_frame":0,"frames":120,"fps":30,
            "layout":"comparison","visual_reason":"An example relationship",
            "nodes":[node(),node("b","open_book","Evidence",pose="neutral")],
            "links":[{"from":"a","to":"b","style":"arrow"}],**kwargs}

@pytest.mark.parametrize("kind",[k for k in story.KINDS if k != "person"])
def test_each_drawing_rasterizes_visible_ink(kind):
    paths=("M10 80 L50 10 L90 80 Z","M35 80 L35 55 L65 55 L65 80") if kind=="drawing" else ()
    image=art.icon(kind,160,paths)
    assert image.size==(160,160)
    assert np.count_nonzero(np.asarray(image)[:,:,3])>70

def test_gestures_change_while_camera_background_and_labels_remain_stable():
    scene=art.Scene(shot(),640,360)
    first=scene.render(2.25)
    second=scene.render(3.25)
    difference=ImageChops.difference(first,second)
    assert difference.getbbox()
    # The character moves, but a finished label and the blank corners do not slide or shake.
    assert np.count_nonzero(np.asarray(difference.crop((70,70,260,250))))>20
    assert first.crop((0,0,70,40)).tobytes()==second.crop((0,0,70,40)).tobytes()
    assert first.crop((90,251,260,277)).tobytes()==second.crop((90,251,260,277)).tobytes()

def test_opening_has_a_visible_subject_from_its_first_frame():
    image=art.Scene(shot(),640,360).render(0)
    reference=Image.new("RGB",image.size,art.PAPER)
    assert ImageChops.difference(image,reference).getbbox()

def test_custom_vectors_are_data_and_unsafe_content_cannot_execute():
    raw=shot(nodes=[node(kind="drawing",paths=['<script>alert(1)</script>'])])
    with pytest.raises(PipelineError,match="safe paths"):
        story.normalize_shot(raw,{"beat_id":"B1"})
    raw["nodes"][0]["paths"]=["M10 80 C20 10 80 10 90 80"]
    assert story.normalize_shot(raw,{"beat_id":"B1"})["nodes"][0]["kind"]=="drawing"
    raw["nodes"][0]["paths"]=["M10 10 L999999 40"]
    with pytest.raises(PipelineError,match="drawing path"):
        story.normalize_shot(raw,{"beat_id":"B1"})

def test_timing_covers_the_actual_voice_without_gaps_or_extra_tail():
    scenes=[{"scene_id":1,"chapter":"Hook","narration":"A short example."},
            {"scene_id":2,"chapter":"Roots","narration":"The next explanation follows."}]
    spoken={"scenes":[]}
    for scene,seconds in zip(scenes,(9.367,10.014)):
        spoken["scenes"].append({"scene_id":scene["scene_id"],"duration":seconds,
            "words":[{"word":str(i),"start":i*seconds/20,"end":(i+.7)*seconds/20} for i in range(20)]})
    beats=story.timed_beats({"scenes":scenes},spoken)
    assert beats[0]["start_frame"]==0
    assert sum(b["frames"] for b in beats)==round((9.367+10.014)*30)
    assert all(a["start_frame"]+a["frames"]==b["start_frame"] for a,b in zip(beats,beats[1:]))
    assert max(b["frames"] for b in beats)<=172
    assert all(b["spoken_excerpt"] for b in beats)

def test_written_names_and_years_keep_their_spelling_in_caption_export():
    speech={"scenes":[{"duration":3.,"words":[
        {"word":"Menelik","start":0.,"end":.4},{"word":"II","start":.4,"end":.9},
        {"word":"in","start":1.,"end":1.2},{"word":"1896.","start":1.2,"end":2.1}]}]}
    text=runner.srt(runner.captions_for(speech))
    assert "Menelik II in 1896." in text
    assert "00:00:00,000 --> 00:00:02,100" in text

@pytest.mark.parametrize("changes",[
    {"minutes":float("nan")},{"minutes":11},{"minutes":0},
    {"voice":"not-a-voice"},{"captions":"all-the-text"},{"music":"sometimes"},{"resume_run":"../bad"}])
def test_invalid_requests_are_rejected_before_provider_calls(changes):
    with pytest.raises(PipelineError):
        runner.validate_request({"title":"An explainer","brief":"Explain a useful distinction.",**changes})

def test_dispatch_keeps_shell_like_input_as_literal_data(tmp_path,monkeypatch):
    title="A title with $(touch SHOULD_NOT_EXIST)"
    event=tmp_path/"event.json";event.write_text(json.dumps({"inputs":{
        "title":title,"brief":"Compare two ordinary choices.","voice":"Orus","minutes":"1",
        "music":"false","captions":"off"}}))
    env=tmp_path/"env.txt";env.write_text("")
    monkeypatch.setattr(runner,"ROOT",tmp_path)
    monkeypatch.setenv("GITHUB_EVENT_PATH",str(event))
    monkeypatch.setenv("GITHUB_EVENT_NAME","workflow_dispatch")
    monkeypatch.setenv("GITHUB_ENV",str(env))
    runner.configure()
    assert read_json(tmp_path/"work/explainer-request.json")["title"]==title
    assert read_json(tmp_path/"work/explainer-request.json")["music"] is False
    assert not (tmp_path/"SHOULD_NOT_EXIST").exists()

class FakeWriter:
    def __init__(self):
        self.calls=[]
    def text(self,instruction,payload,schema,**kwargs):
        self.calls.append(payload)
        if "spoken_word_budget" not in payload:
            return {"question":"Why does this choice matter?","promise":"Explain its consequences.",
                    "youtube_title":payload["title"],"description":"An original explanation.",
                    "thumbnail_headline":"Why choose?",
                    "chapters":[{"chapter":c,"purpose":"Advance the explanation.","beats":["A new point."]}
                                for c in story.CHAPTERS]}
        count=payload["spoken_word_budget"]
        text=" ".join(("A concrete example makes the next decision easier to understand".split()*50)[:count])+"."
        return {"scenes":[{"narration":text,"visual_concept":"A decision and its consequence"}]}

def test_writing_resumes_without_calls_and_new_subject_gets_new_writing(tmp_path):
    api=FakeWriter()
    request=runner.validate_request({"title":"How volcanoes work",
        "brief":"Explain pressure, magma and why eruptions differ.","voice":"Orus","minutes":.5})
    first=story.write(api,request,tmp_path)
    assert [s["chapter"] for s in first["scenes"]]==story.CHAPTERS
    calls=len(api.calls)
    assert story.write(api,request,tmp_path)==first
    assert len(api.calls)==calls
    other={**request,"title":"How a payment travels","brief":"Explain banks and the route a payment takes."}
    second=story.write(api,other,tmp_path)
    assert second["title"]==other["title"] and second["fingerprint"]!=first["fingerprint"]
    assert len(api.calls)>calls

def test_workflow_is_separate_and_retains_voice_and_resume_controls():
    data=yaml.safe_load((Path(__file__).parents[1]/".github/workflows/explainer.yml").read_text())
    triggers=data.get("on",data.get(True))
    assert triggers["push"]["paths"]==["production/explainers/*.json"]
    inputs=triggers["workflow_dispatch"]["inputs"]
    assert inputs["voice"]["default"]=="auto"
    assert {"Warguy","Kit Laser","Female","Orus"}<=set(inputs["voice"]["options"])
    assert "resume_run" in inputs
    assert "production/requests" not in json.dumps(triggers)

@pytest.mark.skipif(not shutil.which("ffmpeg"),reason="FFmpeg required for real export check")
def test_real_encode_mux_and_completed_shot_resume(tmp_path):
    movie=runner.demo(tmp_path,seconds=2.2)
    info=probe(movie)
    video=next(s for s in info["streams"] if s["codec_type"]=="video")
    audio=next(s for s in info["streams"] if s["codec_type"]=="audio")
    assert video["codec_name"]=="h264" and video["pix_fmt"]=="yuv420p"
    assert (video["width"],video["height"])==(640,360)
    assert int(video["nb_frames"])==66
    assert audio["codec_name"]=="aac" and audio["channels"]==2
    assert abs(float(video["duration"])-float(audio["duration"]))<.1
    index=next((tmp_path/"renders").glob("*.mp4"))
    before=index.stat().st_mtime_ns
    runner.demo(tmp_path,seconds=2.2)
    assert index.stat().st_mtime_ns==before

@pytest.mark.skipif(not shutil.which("ffmpeg"),reason="FFmpeg required for soundtrack check")
def test_audio_mix_preserves_duration_and_has_a_resumable_measured_master(tmp_path):
    speech_root=tmp_path/"speech";speech_root.mkdir()
    audio=speech_root/"voice.wav"
    ffmpeg("-f","lavfi","-i","sine=frequency=300:sample_rate=24000:duration=4",
           "-af","volume=0.2","-ac","1",audio)
    speech={"fingerprint":"offline-voice-test","scenes":[{"audio":"voice.wav","duration":4}]}
    master,report=runner.assemble_audio(speech,speech_root,tmp_path/"audio",True)
    assert abs(report["seconds"]-4)<.03
    assert report["time_stretch_applied"] is False
    assert report["target_lufs"]==-16
    before=master.stat().st_mtime_ns
    assert runner.assemble_audio(speech,speech_root,tmp_path/"audio",True)[0]==master
    assert master.stat().st_mtime_ns==before


def test_actual_short_chapter_is_expanded_without_rewriting_saved_passages(tmp_path):
    fixture=read_json(Path(__file__).parent/"fixtures/explainer-short-chapter.json")
    draft=fixture["draft"]
    original=[scene["narration"] for scene in draft["scenes"]]
    class Expander:
        def __init__(self):
            self.calls=[]
        def text(self,instruction,payload,schema,**kwargs):
            self.calls.append(payload)
            assert payload["actual"]["words"]==126
            assert payload["additional_words_needed"]==177
            assert "insertions" in schema["properties"]
            return {"insertions":[
                {"after_passage":2,"narration":"An example "+ " ".join(
                    ("connects the definition to a concrete choice and its consequence".split()*6)[:48])+".",
                 "visual_concept":"A definition linked to a choice"},
                {"after_passage":4,"narration":"Another distinction "+ " ".join(
                    ("shows why these related terms describe different parts of the argument".split()*6)[:48])+".",
                 "visual_concept":"Two overlapping ideas"}]}
    api=Expander()
    checkpoint=tmp_path/"chapters/saved.json"
    result=story.repair_chapter(api,draft,"Write a connected explanation.",
        {"spoken_word_budget":303},303,checkpoint,tmp_path,"Roots")
    assert len(api.calls)==1
    kept=[scene["narration"] for scene in result["scenes"] if scene["narration"] in original]
    assert kept==original
    checks=story.chapter_diagnostics(result,303)
    assert not checks["issues"] and checks["words"]==226
    class NoCalls:
        def text(self,*args,**kwargs):
            raise AssertionError("The accepted expansion must resume without another request")
    assert story.repair_chapter(NoCalls(),read_json(checkpoint),"unused",{},
        303,checkpoint,tmp_path,"Roots")==result

def test_partial_expansion_survives_a_later_provider_quota_stop(tmp_path):
    from history_of_countries.gemini import QuotaDeferred
    fixture=read_json(Path(__file__).parent/"fixtures/explainer-short-chapter.json")
    class Interrupted:
        def __init__(self):
            self.calls=0
        def text(self,*args,**kwargs):
            self.calls+=1
            if self.calls==2:
                raise QuotaDeferred("provider quota for this test")
            return {"insertions":[{"after_passage":2,"narration":" ".join(
                ("A concrete example links the definition to the next choice".split()*4)[:40])+".",
                "visual_concept":"An example"}]}
    checkpoint=tmp_path/"chapters/saved.json"
    with pytest.raises(QuotaDeferred):
        story.repair_chapter(Interrupted(),fixture["draft"],"Explain clearly",{},
                             303,checkpoint,tmp_path,"Roots")
    saved=read_json(checkpoint)
    assert sum(len(s["narration"].split()) for s in saved["scenes"])==166
    assert all(scene in saved["scenes"] for scene in fixture["draft"]["scenes"])

def test_failed_expansion_reports_counts_and_keeps_every_attempt(tmp_path):
    fixture=read_json(Path(__file__).parent/"fixtures/explainer-short-chapter.json")
    class NoProgress:
        def __init__(self):
            self.calls=[]
        def text(self,instruction,payload,*args,**kwargs):
            self.calls.append(payload)
            return {"insertions":[]}
    api=NoProgress()
    checkpoint=tmp_path/"chapters/saved.json"
    with pytest.raises(PipelineError,match="126 words, target 303"):
        story.repair_chapter(api,fixture["draft"],"Explain clearly",{},
                             303,checkpoint,tmp_path,"Roots")
    assert len(api.calls)==3
    assert [p["repair_attempt"] for p in api.calls]==[1,2,3]
    assert len(list((tmp_path/"writing-repairs").glob("*.json")))==3
    report=read_json(tmp_path/"writing-checks/saved.json")
    assert len(report["attempts"])==3
    assert report["initial"]["issues"]==["too_short"]
    assert read_json(checkpoint)==fixture["draft"]

def test_large_passages_split_without_any_changed_spoken_words():
    text=" ".join(["This explanation connects a decision to a concrete consequence."]*30)
    original={"scenes":[{"narration":text,"visual_concept":"A consequence"}]}
    result=story.split_passages(original)
    assert len(result["scenes"])>1
    assert " ".join(s["narration"] for s in result["scenes"]).split()==text.split()
    assert max(len(s["narration"].split()) for s in result["scenes"])<=90

def test_chapter_check_names_the_actual_failure():
    fixture=read_json(Path(__file__).parent/"fixtures/explainer-short-chapter.json")
    checks=story.chapter_diagnostics(fixture["draft"],303)
    assert checks["words"]==126 and checks["minimum_words"]==219
    assert checks["issues"]==["too_short"]
    assert checks["banned_phrases"]==[] and max(checks["passage_words"])<110


def test_actual_failed_shorthand_curve_renders_without_a_provider_repair():
    raw=read_json(Path(__file__).parent/"fixtures/explainer-shorthand-drawing.json")
    result=story.normalize_shot(raw,{"beat_id":raw["beat_id"]})
    assert result["nodes"][0]["paths"]==["M0,50 Q25,20 50,50 T100,50"]
    image=art.icon("drawing",240,tuple(result["nodes"][0]["paths"]))
    assert np.count_nonzero(np.asarray(image)[:,:,3])>150

@pytest.mark.parametrize("shorthand,expanded",[
    ("M0 50 Q25 20 50 50 T100 50","M0 50 Q25 20 50 50 Q75 80 100 50"),
    ("M0 50 q25 -30 50 0 t50 0","M0 50 Q25 20 50 50 Q75 80 100 50"),
    ("M10 50 C20 10 40 10 50 50 S80 90 90 50","M10 50 C20 10 40 10 50 50 C60 90 80 90 90 50"),
    ("M10 10 H90 V90 h-80 v-80 Z","M10 10 L90 10 L90 90 L10 90 L10 10 Z"),
])
def test_svg_shorthand_matches_its_explicit_geometry(shorthand,expanded):
    first,second=art.Pen(240),art.Pen(240)
    first.path(shorthand);second.path(expanded)
    assert first.finish().tobytes()==second.finish().tobytes()

@pytest.mark.parametrize("path",[
    "M10 50 A40 40 0 0 1 90 50",
    "M10 50 a40 40 0 1 0 80 0",
    "M10 50 A0 40 0 0 1 90 50",
    "M10 50 A1e-15 40 0 0 1 90 50",
])
def test_svg_arcs_and_degenerate_arcs_are_visible_and_bounded(path):
    pen=art.Pen(240)
    pen.path(path)
    assert pen.finish().getbbox()

@pytest.mark.parametrize("path",[
    "M10 10 X20 20","M10 10 T","M10 10 Q20 20","M10 10 A20 20 0 2 0 30 30",
    "M10 10 E40","<script>alert(1)</script>"
])
def test_invalid_path_data_has_a_specific_error(path):
    with pytest.raises(ValueError):
        art.Pen(160).path(path)

def test_saved_actual_diagram_resumes_without_another_model_call(tmp_path,monkeypatch):
    from history_of_countries.core import key,save_json
    raw=read_json(Path(__file__).parent/"fixtures/explainer-shorthand-drawing.json")
    beats=[{"beat_id":raw["beat_id"],"scene_id":1,"chapter":"Roots","start_frame":0,
            "frames":120,"fps":30,"spoken_excerpt":"An explanation.","passage":"An explanation."}]
    monkeypatch.setattr(story,"timed_beats",lambda *args:beats)
    script={"fingerprint":"saved-story","title":"An explanation","summary":"A distinction"}
    speech={"fingerprint":"saved-speech"}
    signature=key(story.VERSION,script["fingerprint"],speech["fingerprint"],beats)
    save_json(tmp_path/"direction"/(signature+"-0.json"),{"shots":[raw]})
    class NoCalls:
        def text(self,*args,**kwargs):
            raise AssertionError("The standard SVG path needs no model repair")
    result=story.direct(NoCalls(),script,speech,tmp_path)
    assert len(result["shots"])==1 and result["frames"]==120

def test_diagram_recovery_changes_only_failed_beats(tmp_path,monkeypatch):
    from history_of_countries.core import key,save_json
    beats=[{"beat_id":"B"+str(i),"scene_id":1,"chapter":"Roots","start_frame":(i-1)*120,
            "frames":120,"fps":30,"spoken_excerpt":"An explanation.","passage":"An explanation."}
           for i in range(1,4)]
    monkeypatch.setattr(story,"timed_beats",lambda *args:beats)
    script={"fingerprint":"story","title":"An explanation","summary":"A distinction"}
    speech={"fingerprint":"speech"}
    initial=[shot(beat_id=b["beat_id"]) for b in beats]
    initial[1]["nodes"]=[node(kind="drawing",paths=["M10 10 Q"])]
    signature=key(story.VERSION,script["fingerprint"],speech["fingerprint"],beats)
    cache=tmp_path/"direction"/(signature+"-0.json")
    save_json(cache,{"shots":initial})
    calls=[]
    class Repair:
        def text(self,instruction,payload,*args,**kwargs):
            calls.append(payload)
            assert [b["beat_id"] for b in payload["failed_beats"]]==["B2"]
            return {"shots":[shot(beat_id="B2",nodes=[node(kind="book",label="Explanation")])]}
    result=story.direct(Repair(),script,speech,tmp_path)
    assert len(calls)==1
    assert result["shots"][0]["nodes"]==story.normalize_shot(initial[0],beats[0])["nodes"]
    assert result["shots"][2]["nodes"]==story.normalize_shot(initial[2],beats[2])["nodes"]
    assert result["shots"][1]["nodes"][0]["kind"]=="book"
    assert [s["beat_id"] for s in read_json(cache)["shots"]]==["B1","B2","B3"]

@pytest.mark.parametrize("stop,expected",[
    ("writing",["write"]),("narration",["write","voice"]),
    ("direction",["write","voice","direction","pictures"])
])
def test_actions_stages_stop_before_later_expensive_work(tmp_path,monkeypatch,stop,expected):
    import history_of_countries.narration as narration
    script={"fingerprint":"story","title":"An explanation","summary":"A distinction","word_count":4,
        "outline":{"youtube_title":"An explanation","description":"A distinction","thumbnail_headline":"One choice"},
        "scenes":[{"scene_id":1,"chapter":"Hook","narration":"An explanation of choices."}]}
    speech={"fingerprint":"speech","voice":"Orus","provider":"Gemini","models_used":["test"],
        "scenes":[{"scene_id":1,"duration":2.,"words":[
            {"word":"An","start":0.,"end":.2},{"word":"explanation","start":.3,"end":1.2}]}]}
    board={"shots":[shot()],"frames":120}
    calls=[]
    def write(*args):
        calls.append("write");return script
    def voice(*args):
        calls.append("voice");return speech
    def direct(*args):
        calls.append("direction");return board
    def pictures(*args,**kwargs):
        calls.append("pictures")
    def forbidden(*args,**kwargs):
        raise AssertionError("Rendering must wait for its own workflow step")
    monkeypatch.setattr(story,"write",write)
    monkeypatch.setattr(story,"direct",direct)
    monkeypatch.setattr(narration,"produce",voice)
    monkeypatch.setattr(runner,"prepare_font",lambda *args:"test-font")
    monkeypatch.setattr(art,"thumbnail",lambda *args:None)
    monkeypatch.setattr(runner,"picture_evidence",pictures)
    monkeypatch.setattr(runner,"render_shot",forbidden)
    result=runner.produce({"title":"An explanation","brief":"Explain a useful distinction.","voice":"Orus"},
        tmp_path/"work",tmp_path/"output",api=object(),stop_after=stop)
    assert result["complete"] is False
    assert result["stage"].endswith("complete")
    assert calls==expected


def test_thumbnail_uses_the_subject_comparison_instead_of_an_intro_example(tmp_path):
    intro=shot(beat_id="INTRO",nodes=[node("a","person","Same message"),node("b","person","Convinced")])
    comparison=shot(beat_id="SUBJECT",nodes=[
        node("n","person","North",adornment="beard"),
        node("s","person","South",adornment="cap")])
    path=tmp_path/"thumbnail.jpg"
    choice=art.thumbnail({"shots":[intro,comparison]},"A useful choice",path,"North vs South: Why it matters")
    assert choice["beat_id"]=="SUBJECT"
    assert choice["headline"]=="North vs South"
    assert [n["label"] for n in choice["subjects"]]==["North","South"]
    with Image.open(path) as image:
        assert image.size==(1280,720)


def test_people_get_a_stable_distinct_look_from_their_label():
    assert art.look("Calvin") == art.look("calvin")
    looks = {art.look(name) for name in ("Calvin", "Arminius", "Farmer", "Pastor", "Wesley", "Beza")}
    assert len(looks) >= 3
    plain = art.person(200, "neutral", "curious", "none", 0)
    styled = art.person(200, "neutral", "curious", "none", 0, *art.look("Arminius"))
    assert plain.tobytes() != styled.tobytes()


def test_layouts_use_more_of_the_frame_but_keep_the_caption_band_clear():
    for layout in ("central", "comparison", "sequence"):
        for count in (1, 2, 3, 4, 5):
            for cx, cy, size in art.slots(layout, count):
                assert size >= 205
                assert cy + size / 2 + 12 <= 560  # label starts above the caption band
                assert 0 <= cx - size / 2 and cx + size / 2 <= 1280
