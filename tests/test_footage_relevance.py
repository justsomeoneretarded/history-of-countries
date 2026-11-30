from history_of_countries.footage_search import context
from history_of_countries.footage_verify import decision

def test_a_later_diplomatic_visit_cannot_represent_the_return_from_exile():
 scene={"date_label":"1941","asset_search_term":"Haile Selassie return Ethiopia",
        "location":"Addis Ababa","narration":"Haile Selassie returns, and the monarchy is restored."}
 assert not context({"title":"FDR confers with Middle East Chiefs, 1945/02/21","description":"Haile Selassie visits."},scene)["period_conflict"]
 assert not context({"title":"Selassie on Throne Again, 1941","description":"His return to Ethiopia."},scene)["period_conflict"]

def test_a_clean_real_clip_still_needs_explicit_narration_relevance():
 old={"matches_observation":True,"real_camera_motion":True,"clean_frame":True,"natural_image":True,"confidence":.95}
 assert not decision(old)[0]
 assert not decision({**old,"supports_narration":False})[0]
 assert decision({**old,"supports_narration":True})[0]
