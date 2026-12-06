"""Search central single-word entities as well as multiword names."""
from history_of_countries import media


def capture(monkeypatch):
    queries=[]
    def commons(script,directory,mapping,max_queries=8):
        queries.extend(row["asset_search_term"] for row in script["scenes"])
        return {"assets":[{"id":"picture"}],"scenes":{},"provider_status":[]}
    monkeypatch.setattr(media,"commons",commons)
    return queries


def test_company_names_and_acronyms_receive_their_own_image_queries(tmp_path,monkeypatch):
    queries=capture(monkeypatch)
    script={"title":"Bill Ackman","scenes":[{"scene_id":1,"narration":
        "Bill Ackman challenged MBIA. MBIA fought back. Valeant expanded. Valeant collapsed. "
        "Herbalife faced a campaign. Herbalife resisted. Target was a retailer. Target mattered."}]}
    result=media.topic_context_images(script,tmp_path)
    assert {"MBIA","Valeant","Herbalife","Target"}<=set(queries)
    assert result["scenes"]=={"1":["picture"]}
    assert not any(query.endswith(" logo") for query in queries)


def test_sentence_openers_do_not_displace_named_subject_queries(tmp_path,monkeypatch):
    queries=capture(monkeypatch)
    script={"title":"The History of Levara","scenes":[{"scene_id":1,"narration":
        "The army entered Levara. The roads were narrow. But Levara resisted. But the army returned. "
        "They marched. They waited. This mattered. This changed the campaign."}]}
    media.topic_context_images(script,tmp_path)
    assert "Levara" in queries
    assert not {"The","But","They","This"}&set(queries)
