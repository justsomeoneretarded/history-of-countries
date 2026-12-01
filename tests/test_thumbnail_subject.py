"""Thumbnail identity and source credits are separate from the film edit."""
import json
from PIL import Image
from history_of_countries.packaging import package,thumbnail_rank

def test_topic_beats_a_named_opponent_in_the_cold_open():
    script={"title":"Battle of Adwa","scenes":[{"narration":"General Baratieri orders the march."}]}
    metadata={"thumbnail_subject":"ADWA"}
    topic={"subject":"The Battle of Adwa painting","medium":"historical_artwork"}
    opponent={"subject":"General Baratieri portrait","medium":"photo"}
    assert thumbnail_rank(topic,script,metadata)>thumbnail_rank(opponent,script,metadata)

def test_unused_clean_topic_portrait_can_supply_thumbnail_with_its_credit(tmp_path):
    bank=tmp_path/"bank.jpg";Image.new("RGB",(640,360),"red").save(bank)
    person=tmp_path/"portrait.jpg";Image.new("RGB",(400,700),"blue").save(person)
    output=tmp_path/"output";output.mkdir();work=tmp_path/"work";work.mkdir()
    film={"id":"bank","path":str(bank),"subject":"A financial office","medium":"photo",
        "license":"Not screened","source_url":"https://example.test/office"}
    portrait={"id":"person","path":str(person),"subject":"Bill Ackman portrait","medium":"photo",
        "license":"Not screened","source_url":"https://example.test/portrait"}
    script={"title":"Bill Ackman","summary":"Investing decisions and consequences.",
        "scenes":[{"scene_id":1,"chapter":"Hook","date_label":"2016","narration":"Bill Ackman faces a loss."}]}
    package(None,script,{"scenes":[{"duration":10}]},{"assets":[film]},output,work,
        thumbnail_pool={"assets":[film,portrait]})
    with Image.open(output/"thumbnail.jpg") as picture:
        red,green,blue=picture.convert("RGB").getpixel((1100,80))
        assert blue>red+100 and blue>green+100
    credits=json.loads((output/"media-credits.json").read_text())["assets"]
    assert {row["id"] for row in credits}=={"bank","person"}
    assert next(row for row in credits if row["id"]=="person")["usage"]=="thumbnail"
    assert portrait["source_url"] in (output/"sources-and-credits.txt").read_text()
