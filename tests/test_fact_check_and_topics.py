"""Quota-free script check, and topic rules that must not leak between subjects."""
import pytest
from history_of_countries import fact_check, packaging, runner
from history_of_countries.core import PipelineError, read_json, save_json
from history_of_countries.director_script import is_ethiopia_episode

EVIDENCE = {"sources": [
    {"id": "S1", "extract": "Emperor Menelik II defeated Italy at the Battle of Adwa on 1 March 1896. "
                            "Aksum flourished around 350 AD."},
    {"id": "S2", "extract": "Haile Selassie was deposed in 1974; the Derg ruled until 1991. Unrest grew in the 1970s."},
]}


def scene(scene_id, narration, sources, date_label=""):
    return {"scene_id": scene_id, "chapter": "Roots", "narration": narration,
            "source_ids": sources, "date_label": date_label}


def statuses(report):
    return {(f["scene_id"], f["kind"], f["value"]): f["status"] for f in report["findings"]}


def test_dates_are_classified_against_cited_then_other_sources():
    script = {"scenes": [scene(1, "In 1896 the armies met.", ["S1"]),
                         scene(2, "By 1974 the emperor had fallen.", ["S1"]),
                         scene(3, "A treaty was signed in 1889.", ["S1"], date_label="1889")]}
    result = statuses(fact_check.check(script, EVIDENCE))
    assert result[(1, "date", "1896")] == "supported"
    assert result[(2, "date", "1974")] == "in_other_source"
    assert result[(3, "date", "1889")] == "unsupported"


def test_names_are_checked_and_sentence_words_are_not_names():
    script = {"scenes": [scene(1, "Then Haile Selassie returned. Emperor Menelik waited. "
                                  "But Oreste Baratieri advanced.", ["S2"])]}
    result = statuses(fact_check.check(script, EVIDENCE))
    assert result[(1, "name", "Haile Selassie")] == "supported"
    assert result[(1, "name", "Emperor Menelik")] == "in_other_source"
    assert result[(1, "name", "Oreste Baratieri")] == "unsupported"
    assert not any(value.startswith(("Then", "But")) for (_, kind, value) in result if kind == "name")


def test_eras_decades_and_non_years():
    assert set(fact_check.years("Around 350 AD, the 1970s, and 300 BC.")) == {"350 AD", "1970s", "300 BC"}
    assert fact_check.years("About 100,000 soldiers and 45 rifles.") == {}


def test_run_reports_and_only_strict_mode_stops(tmp_path, monkeypatch):
    work, output = tmp_path / "work", tmp_path / "output"
    output.mkdir()
    monkeypatch.delenv("FACT_CHECK_STRICT", raising=False)
    assert fact_check.run(work, output) is None
    save_json(work / "script.json", {"scenes": [scene(1, "A treaty was signed in 1889.", ["S1"])]})
    save_json(work / "research.json", EVIDENCE)
    report = fact_check.run(work, output)
    assert report["passed"] is False and report["strict"] is False
    assert read_json(output / "fact-check.json")["unsupported_items"] == ["scene 1: date 1889"]
    with pytest.raises(PipelineError, match="Fact check"):
        fact_check.run(work, output, {"fact_check_strict": True})
    monkeypatch.setenv("FACT_CHECK_STRICT", "1")
    with pytest.raises(PipelineError):
        fact_check.run(work, output)


def test_request_requires_a_subject_and_accepts_strict_flag():
    with pytest.raises(PipelineError, match="title"):
        runner.validate_request({})
    request = runner.validate_request({"title": "Japan", "brief": "Change.", "fact_check_strict": True})
    assert request["fact_check_strict"] is True
    with pytest.raises(PipelineError):
        runner.validate_request({"title": "Japan", "brief": "Change.", "fact_check_strict": "yes"})


@pytest.mark.parametrize("title,expected", [
    ("The Entire History of Ethiopia", True), ("History of Ethiopia: Kings and Wars", True),
    ("Ethiopian coffee", False), ("The History of Menelik II", False), ("Battle of Adwa", False),
    ("Ethiopia and Eritrea war", False)])
def test_only_the_saved_ethiopia_episode_uses_its_story_contract(title, expected):
    assert is_ethiopia_episode(title) is expected


def test_packaging_has_no_country_specific_copy():
    fallback = packaging.original_metadata({"title": "The Entire History of Ethiopia", "summary": "S"})
    assert fallback["thumbnail_subject"] == "Ethiopia" and "ITALY" not in fallback["thumbnail_hook"]
    assert packaging.chapter_label({"chapter": "Hook", "date_label": "1896", "location": "Adwa"}) == "1896 · Adwa"
    assert packaging.chapter_label({"chapter": "Roots"}) == "Roots"
