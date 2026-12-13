"""A visual revision must never rewrite, rediscover sources or regenerate TTS."""
import hashlib
import pytest
from history_of_countries import accepted_episode,runner,planning
from history_of_countries.core import PipelineError,save_json,read_json

def saved(tmp_path):
    request={"title":"A factory story","brief":"A founder builds a factory.","minutes":1,"voice":"Orus",
        "phase":"preview","preview_scene_count":1,"youtube":True,"reuse_catalogue":True,"reuse_accepted_narration":True}
    scene={"scene_id":1,"chapter":"Hook","date_label":"1900","narration":"The founder builds a factory."}
    script={"title":request["title"],"scenes":[scene]}
    audio=tmp_path/"speech/one.wav";audio.parent.mkdir();audio.write_bytes(b"accepted recording")
    speech={"voice":"Orus","requested_voice":"auto","provider":"Gemini","models_used":["a-saved-model"],
        "scenes":[{"scene_id":1,"audio":"one.wav","duration":4.4,"verification":{"accepted":True},
        "words":[{"word":word,"start":i*.7,"end":i*.7+.5} for i,word in enumerate(scene["narration"].split())]}]}
    picture=tmp_path/"media/photo.jpg";picture.parent.mkdir();picture.write_bytes(b"saved photo")
    catalogue={"assets":[{"id":"photo","medium":"photo","path":str(picture),
        "sha256":hashlib.sha256(picture.read_bytes()).hexdigest(),"editorial_observation":None}],"scenes":{"1":["photo"]}}
    for path,value in (("request.json",request),("script.json",script),("speech/speech.json",speech),
        ("media/media.json",catalogue),("media/footage-research.json",{"script_fingerprint":"before-the-language-edit"})):
        save_json(tmp_path/path,value)
    return request,script,speech,catalogue

def test_picture_only_runner_retains_accepted_language_and_audio_despite_old_source_fingerprint(tmp_path,monkeypatch):
    request,script,speech,catalogue=saved(tmp_path);output=tmp_path/"output";calls=[]
    def forbidden(*args,**kwargs):raise AssertionError("Writing, TTS, source discovery and bootstrap must not run")
    monkeypatch.setattr(runner.director_script,"main",forbidden)
    monkeypatch.setattr(runner.media,"build",forbidden)
    monkeypatch.setattr(runner.bootstrap,"ensure",forbidden)
    monkeypatch.setattr(runner,"MediaAPI",lambda *args:object())
    def render(actual,spoken,library,*args,**kwargs):
        assert actual==script and spoken==speech and library["assets"]==catalogue["assets"]
        calls.append("pictures")
        return output/"review.mp4"
    monkeypatch.setattr(runner,"render",render)
    runner.run(request,tmp_path,output)
    report=read_json(output/"accepted-inputs.json")
    assert calls==["pictures"] and report["narration_files_unchanged"] and report["script_unchanged"]
    assert report["new_tts_calls"]==report["new_writing_calls"]==report["new_source_searches"]==report["new_source_inspections"]==0

@pytest.mark.parametrize("change",["brief","voice","words","missing_audio","verification","missing_picture"])
def test_picture_only_invalid_inputs_stop_without_falling_back_to_provider_work(tmp_path,monkeypatch,change):
    request,script,speech,_=saved(tmp_path)
    if change=="brief":request["brief"]="A different story"
    elif change=="voice":request["voice"]="Kore"
    elif change=="words":speech["scenes"][0]["words"][0]["word"]="Different"
    elif change=="missing_audio":(tmp_path/"speech/one.wav").unlink()
    elif change=="verification":speech["scenes"][0]["verification"]["accepted"]=False
    elif change=="missing_picture":(tmp_path/"media/photo.jpg").unlink()
    save_json(tmp_path/"speech/speech.json",speech)
    def forbidden(*args,**kwargs):raise AssertionError("No provider work for a picture-only request")
    monkeypatch.setattr(runner.director_script,"main",forbidden)
    monkeypatch.setattr(runner.media,"build",forbidden)
    with pytest.raises(PipelineError):runner.run(request,tmp_path,tmp_path/"output")

def test_picture_edit_audit_detects_changed_audio_bytes(tmp_path):
    request,_,_,_=saved(tmp_path)
    _,_,before=accepted_episode.load(request,tmp_path)
    (tmp_path/"speech/one.wav").write_bytes(b"changed recording")
    with pytest.raises(PipelineError,match="changed its accepted"):accepted_episode.verify(request,tmp_path,before)

def test_shared_source_excerpts_do_not_crowd_out_alternative_sources():
    assets=[{"id":"one-"+str(i),"subject":"Workers factory production","medium":"video",
        "source_url":"https://example.test/film-one"} for i in range(30)]
    assets.append({"id":"other","subject":"Workers factory production","medium":"video",
        "source_url":"https://example.test/film-two"})
    media={"assets":assets,"scenes":{"1":[a["id"] for a in assets]}}
    chosen=planning.planning_candidates({"scene_id":1,"narration":"Workers factory production"},media,[],limit=8)
    assert "other" in chosen[:2] and len(chosen)==8 and len(media["assets"])==31
    assert planning.source_group(assets[0])==planning.source_group(assets[20])
    assert planning.source_group(assets[0])!=planning.source_group(assets[-1])

def test_one_source_remains_usable_for_every_slot_without_a_source_cap():
    assets=[{"id":"clip-"+str(i),"subject":"Workers","source_url":"https://example.test/one"} for i in range(10)]
    media={"assets":assets,"scenes":{"1":[a["id"] for a in assets]}}
    assert len(planning.planning_candidates({"scene_id":1,"narration":"Workers"},media,[],limit=8))==8
