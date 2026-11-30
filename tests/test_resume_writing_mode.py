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
