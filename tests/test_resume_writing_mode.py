import pytest
from scripts import request
from history_of_countries.core import save_json,read_json

@pytest.mark.parametrize("changed_brief",[False,True])
def test_workflow_resume_recovers_the_accepted_writing_mode_only_for_the_same_story(tmp_path,monkeypatch,changed_brief):
 monkeypatch.chdir(tmp_path);monkeypatch.setenv("RESUME_ARTIFACT","countries-checkpoint")
 settings={"title":"The Entire History of Ethiopia","brief":"Aksum to the Pretoria agreement.","minutes":8.75}
 save_json("work/restore/request.json",settings)
 save_json("work/restore/script.json",{"title":settings["title"],"provenance":"original_director_draft_with_Gemini_spoken_edit","scenes":[]})
 raw={**settings,"voice":"Kore","editorial_draft":None}
 if changed_brief:raw["brief"]="A different account of the nineteenth century."
 save_json("work/input.json",raw)
 request.restore()
 actual=read_json("work/input.json")
 assert actual["editorial_draft"]==(None if changed_brief else "ethiopia")
 assert actual["voice"]=="Kore" and actual["brief"]==raw["brief"]

def test_explicit_original_writing_budget_survives_a_preview_resume(tmp_path,monkeypatch):
 monkeypatch.chdir(tmp_path);monkeypatch.setenv("RESUME_ARTIFACT","countries-checkpoint")
 settings={"title":"Battle of Adwa","brief":"A campaign of concrete choices.","minutes":8.75}
 save_json("work/restore/request.json",settings)
 save_json("work/restore/script.json",{"title":settings["title"],"provenance":"original_director_draft_with_Gemini_spoken_edit",
     "script_target_words_per_minute":160.8,"scenes":[]})
 save_json("work/input.json",{**settings,"voice":"Orus","editorial_draft":"adwa-v2","script_target_wpm":155})
 request.restore()
 actual=read_json("work/input.json")
 assert actual["script_target_wpm"]==155 and actual["editorial_draft"]=="adwa-v2"
 assert actual["retained_script_for_narrator"] is True

@pytest.mark.parametrize("changed_brief",[False,True])
def test_resume_recovers_a_registered_adwa_draft_and_its_original_budget(tmp_path,monkeypatch,changed_brief):
 monkeypatch.chdir(tmp_path);monkeypatch.setenv("RESUME_ARTIFACT","countries-checkpoint")
 settings={"title":"Battle of Adwa","brief":"A campaign of concrete choices.","minutes":8.75,
     "editorial_draft":"adwa-v2","script_target_wpm":155}
 save_json("work/restore/request.json",settings)
 save_json("work/restore/script.json",{"title":settings["title"],"provenance":"original_director_draft_with_Gemini_spoken_edit",
     "script_target_words_per_minute":160.8,"scenes":[]})
 raw={key:value for key,value in settings.items() if key not in {"editorial_draft","script_target_wpm"}}
 raw.update(voice="Orus",editorial_draft=None)
 if changed_brief:raw["brief"]="A different campaign narrative."
 save_json("work/input.json",raw)
 request.restore()
 actual=read_json("work/input.json")
 assert actual["editorial_draft"]==(None if changed_brief else "adwa-v2")
 if not changed_brief:assert actual["script_target_wpm"]==155
 else:assert "script_target_wpm" not in actual
