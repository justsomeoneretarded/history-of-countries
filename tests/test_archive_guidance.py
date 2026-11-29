from history_of_countries.archive_index import select_windows
from history_of_countries.footage_review import review_windows
from history_of_countries.open_footage import archive_video_file

def test_archive_format_selection_uses_measured_dimensions_before_container_name():
 low={"name":"old_512kb.mp4","format":"512Kb MPEG4","width":"320","height":"240","size":"1000000"}
 original={"name":"original.mpeg","format":"MPEG2","width":"640","height":"480","size":"200000000"}
 efficient={**original,"name":"derivative.mp4","format":"h.264","size":"40000000"}
 oversized={**original,"name":"master.mov","width":"4096","height":"3072","size":"60000000000"}
 assert archive_video_file([low,original,oversized])==original
 assert archive_video_file([low,original,efficient])==efficient
 assert archive_video_file([{"name":"readme.txt","size":4},{"name":"bad.mp4","size":"bad"}]) is None

def test_timed_audio_hints_find_the_missed_newsreel_section_and_stay_within_review_budget():
 scenes=[{"asset_search_term":"Haile Selassie returns to Addis Ababa","location":"Ethiopia"}]
 cues=[{"start":3,"end":8,"text":"The president addresses Congress."},
       {"start":188,"end":196,"text":"In Ethiopia, Selassie returns to his throne."},
       {"start":208,"end":215,"text":"The emperor in Addis Ababa."}]
 windows=select_windows(cues,scenes,"The Entire History of Ethiopia",471.38)
 assert windows and any(a<=188<b for a,b in windows)
 assert len(windows)<=3 and sum(b-a for a,b in windows)<=180
 info={"duration":471.38,"guided_windows":windows}
 assert review_windows(info,scenes)==windows
 assert select_windows(cues[:1],scenes,"The Entire History of Ethiopia",471.38)==[]
 # Invalid or fabricated out-of-source guides cannot expand the inspected range.
 fallback=review_windows({"duration":471.38,"guided_windows":[[-1,80],[400,600]]},scenes)
 assert all(0<=a<b<=471.38 for a,b in fallback)
