"""Language-only revision and exact retention of picture/source choices."""
import copy
import pytest
from history_of_countries import reference_edit,editing
from history_of_countries.core import PipelineError,duration,ffmpeg,key

def draft():
    text=("In 1905, the ruler opens the gates. The guards follow his orders, and the court moves into the city. "
          "His advisers want an agreement, while the army wants supplies. He sends a messenger to the council and waits for an answer.")
    return {"title":"A synthetic ruler","summary":"Synthetic reference-edit fixture.",
        "scenes":[{"scene_id":i,"chapter":chapter,"narration":text,"date_label":"In 1905",
                   "source_ids":["S1"],"visual_type":"artwork","location":"A city","asset_search_term":"The ruler"}
            for i,chapter in enumerate(("Hook","Roots","Catalyst","Turning Point","Aftermath"),1)]}

def test_language_edit_preserves_scene_metadata_and_cached_acceptance(tmp_path):
    original=draft();before=copy.deepcopy(original)
    class API:
        calls=0;last_model="gemini-test-route"
        def optional_text(self,instruction,payload,schema,**kwargs):
            self.calls+=1
            assert "birth name" in instruction and "Footage, imagery and visual relevance are outside" in instruction
            return {"scenes":[{"scene_id":row["scene_id"],"narration":row["narration"].replace("the ruler","the local ruler",1)}
                              for row in payload["scenes"]]}
    api=API();edited,report=reference_edit.revise(api,original,tmp_path)
    assert original==before
    assert api.calls==1 and report["model"]=="gemini-test-route"
    for a,b in zip(original["scenes"],edited["scenes"]):
        assert b["date_label"]=="1905" and b["source_ids"]==a["source_ids"]
        assert {k:v for k,v in b.items() if k not in {"narration","date_label"}}=={k:v for k,v in a.items() if k not in {"narration","date_label"}}
    assert reference_edit.revise(api,original,tmp_path)==(edited,report)
    assert api.calls==1

def test_an_unchanged_response_does_not_claim_a_revised_movie(tmp_path):
    original=draft()
    class API:
        def optional_text(self,instruction,payload,schema,**kwargs):return {"scenes":payload["scenes"]}
    with pytest.raises(PipelineError,match="unchanged"):
        reference_edit.revise(API(),original,tmp_path)

def test_retiming_preserves_every_picture_start_and_source_span_without_repeating_outro():
    original=[
        {"scene_id":1,"asset_id":"V","source_start":1.,"frames":60,"global_start":0,"global_end":2},
        {"scene_id":1,"asset_id":"P","source_start":0.,"frames":60,"global_start":2,"global_end":4},
        {"scene_id":2,"asset_id":"V","source_start":3.,"frames":96,"global_start":4,"global_end":7.2,"outro_hold_seconds":1.2}]
    untouched=copy.deepcopy(original)
    script={"scenes":[{"scene_id":1,"date_label":"Year: 1896"},{"scene_id":2,"date_label":"In 1905"}]}
    speech={"scenes":[{"scene_id":1,"duration":6.},{"scene_id":2,"duration":2.}]}
    catalogue={"assets":[{"id":"V","medium":"video"},{"id":"P","medium":"photo"}]}
    rows=reference_edit.retime(original,script,speech,catalogue)
    assert original==untouched
    assert [row["asset_id"] for row in rows]==["V","P","V"]
    assert [row["source_start"] for row in rows]==[1.,0.,3.]
    assert sum(row["frames"] for row in rows)==240
    assert [row["year_label"] for row in rows]==["1896","1896","1905"]
    assert all("outro_hold_seconds" not in row for row in rows)
    assert rows[0]["frames"]*rows[0]["source_playback_rate"]/30==pytest.approx(2.)
    assert rows[2]["frames"]*rows[2]["source_playback_rate"]/30==pytest.approx(2.)
    assert all(a["global_end"]==b["global_start"] for a,b in zip(rows,rows[1:]))
    assert rows[-1]["global_end"]==8.

def test_a_second_narration_revision_retains_an_existing_source_clock():
    script={"scenes":[{"scene_id":1,"date_label":"1905"}]}
    old=[{"scene_id":1,"asset_id":"V","source_start":5.,"frames":90,"source_playback_rate":2/3}]
    rows=reference_edit.retime(old,script,{"scenes":[{"scene_id":1,"duration":4.}]},
        {"assets":[{"id":"V","medium":"video"}]})
    assert rows[0]["frames"]*rows[0]["source_playback_rate"]/30==pytest.approx(2.)
    assert rows[0]["source_start"]==5.

def test_missing_picture_or_speech_scene_cannot_silently_change_the_edit():
    script={"scenes":[{"scene_id":1,"date_label":"1905"}]}
    with pytest.raises(PipelineError,match="timeline"):
        reference_edit.retime([],script,{"scenes":[]},{"assets":[]})
    timeline=[{"scene_id":1,"asset_id":"V","frames":60}]
    with pytest.raises(PipelineError,match="speech"):
        reference_edit.retime(timeline,script,{"scenes":[]},{"assets":[{"id":"V"}]})

def test_real_retained_footage_encodes_to_the_new_clock(tmp_path,monkeypatch):
    monkeypatch.setitem(editing.PROFILES,"retime-test",(320,180,30))
    source=tmp_path/"source.mp4"
    ffmpeg("-f","lavfi","-i","testsrc2=size=320x180:rate=30","-t","4","-an",
        "-c:v","libx264","-pix_fmt","yuv420p",source)
    result=editing.render_shot({"id":"V","path":str(source),"medium":"video"},
        {"frames":90,"source_start":1.,"source_playback_rate":2/3,"year_label":"Year: 1905"},
        tmp_path/"shots","retime-test")
    assert duration(result)==pytest.approx(3.,abs=.04)


def test_rewritten_highlight_phrases_follow_the_new_words_without_changing_scene_ids(tmp_path):
    original=draft()
    for index,scene in enumerate(original["scenes"],1):
        scene["scene_id"]=index*10
        scene["subtitle_highlights"]=["opens the gates","the ruler"]
    class API:
        def optional_text(self,instruction,payload,schema,**kwargs):
            return {"scenes":[{"scene_id":row["scene_id"],"narration":row["narration"].replace("opens the gates","opens each gate")}
                for row in payload["scenes"]]}
    edited,_=reference_edit.revise(API(),original,tmp_path)
    assert [scene["scene_id"] for scene in edited["scenes"]]==[10,20,30,40,50]
    assert all(scene["subtitle_highlights"]==["the ruler"] for scene in edited["scenes"])
    assert original["scenes"][0]["subtitle_highlights"]==["opens the gates","the ruler"]

def test_interrupted_text_edit_can_reuse_a_checkpoint_and_its_completed_picture_run(tmp_path,monkeypatch):
    import importlib.util,json
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    spec=importlib.util.spec_from_file_location("reference_revision_cli",root/"scripts/revise_references.py")
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    event=tmp_path/"event.json";event.write_text(json.dumps({"inputs":{"resume_run":"123","picture_run":"456","voice":"keep"}}))
    environment=tmp_path/"environment";environment.write_text("")
    monkeypatch.setenv("GITHUB_EVENT_PATH",str(event));monkeypatch.setenv("GITHUB_EVENT_NAME","workflow_dispatch")
    monkeypatch.setenv("GITHUB_ENV",str(environment));monkeypatch.setattr(module,"REQUEST",tmp_path/"request.json")
    module.configure()
    data=json.loads((tmp_path/"request.json").read_text())
    assert data=={"resume_run":"123","picture_run":"456","voice":"keep","editorial_notes":""}
    assert "PICTURE_RUN=456" in environment.read_text()


def test_still_hold_time_is_not_a_video_source_window():
    catalogue={"assets":[{"id":"V","medium":"video"},{"id":"P","medium":"photo"}]}
    before=[{"asset_id":"V","frames":60,"source_start":3.},{"asset_id":"P","frames":60,"source_start":0.}]
    after=[{"asset_id":"V","frames":90,"source_start":3.,"source_playback_rate":2/3},
           {"asset_id":"P","frames":150,"source_start":0.}]
    audit=reference_edit.picture_preservation(before,after,catalogue)
    assert audit["picture_sequence_preserved"] and audit["source_time_windows_preserved"]
    assert audit["source_start_points_preserved"] and audit["picture_count"]==2
    after[0]["source_playback_rate"]=1.
    assert reference_edit.picture_preservation(before,after,catalogue)["source_time_windows_preserved"] is False

def test_cosmetic_contraction_changes_require_one_substantive_repair(tmp_path):
    original=draft()
    for row in original["scenes"]:
        row["narration"]=row["narration"].replace("The guards follow his orders","He's following his orders")
    class API:
        calls=0
        def optional_text(self,instruction,payload,schema,**kwargs):
            self.calls+=1
            if self.calls==1:
                return {"scenes":[{"scene_id":row["scene_id"],"narration":row["narration"].replace("He's","He is")} for row in payload["scenes"]]}
            assert "repair_required" in payload
            return {"scenes":[{"scene_id":row["scene_id"],"narration":row["narration"].replace("the ruler","the local ruler",1)} for row in payload["scenes"]]}
    api=API();edited,report=reference_edit.revise(api,original,tmp_path,notes="Identify the actor more clearly.")
    assert api.calls==2 and report["language_repair_reasons"]
    assert "local ruler" in edited["scenes"][0]["narration"]
