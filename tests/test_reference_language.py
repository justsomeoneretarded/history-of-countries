"""Natural short references without losing identity or historical distinctions."""
import copy
from history_of_countries.reference_language import consistent_references

def story(*texts):
    return {"scenes":[{"scene_id":i,"narration":text,"date_label":"1905"} for i,text in enumerate(texts,1)]}

def test_added_regnal_numbers_do_not_replace_every_existing_short_name():
    source=story("King Arden IV enters the city.","Arden speaks. Arden leaves.")
    edited=story("King Arden IV enters the city.","King Arden IV speaks. Arden IV leaves.")
    original=copy.deepcopy(edited)
    result,audit=consistent_references(source,edited)
    assert result["scenes"][0]["narration"]=="In 1905, King Arden IV enters the city."
    assert result["scenes"][1]["narration"]=="Arden speaks. Arden leaves."
    assert len(audit["shortened_added_formal_references"])==2
    assert edited==original

def test_first_new_formal_introduction_and_original_naming_event_are_retained():
    source=story("The prince escapes.","The prince takes the name Arden IV.","Arden rules.")
    edited=story("The future Arden IV escapes.","The prince takes the name Arden IV.","Arden IV rules.")
    result,_=consistent_references(source,edited)
    assert "Arden IV" in result["scenes"][0]["narration"]
    assert "takes the name Arden IV" in result["scenes"][1]["narration"]
    assert result["scenes"][2]["narration"]=="Arden rules."

def test_rulers_with_the_same_name_keep_distinguishing_numerals():
    source=story("King Henry IV reigns. Henry acts.","Henry V follows.")
    edited=story("King Henry IV reigns. Henry IV acts.","Henry V follows.")
    result,audit=consistent_references(source,edited)
    assert "Henry IV acts" in result["scenes"][0]["narration"]
    assert "Henry V follows" in result["scenes"][1]["narration"]
    assert audit["shortened_added_formal_references"]==[]

def test_original_short_royal_title_stays_when_it_was_already_intentional():
    source=story("Emperor Arden IV arrives.","Emperor Arden gives an order.")
    edited=story("Emperor Arden IV arrives.","Emperor Arden IV gives an order.")
    result,_=consistent_references(source,edited)
    assert result["scenes"][1]["narration"]=="Emperor Arden gives an order."

def test_non_person_numerals_and_already_spoken_year_are_unchanged():
    source=story("In nineteen oh five, World War II is the title.","Part II follows.")
    edited=copy.deepcopy(source)
    result,audit=consistent_references(source,edited)
    assert result==source
    assert not audit["opening_calendar_anchor_added"]

def test_reference_consistency_is_idempotent_and_does_not_invent_approximate_dates():
    source=story("The ruler arrives.","Arden speaks.")
    source["scenes"][0]["date_label"]="c. 1905"
    edited=story("The ruler Arden IV arrives.","Arden IV speaks.")
    edited["scenes"][0]["date_label"]="c. 1905"
    first,_=consistent_references(source,edited)
    second,audit=consistent_references(source,first)
    assert first==second
    assert not audit["opening_calendar_anchor_added"]


def test_a_letter_surname_is_not_shortened_as_a_regnal_number():
    source=story("Malcolm X speaks. Malcolm continues.")
    edited=story("Malcolm X speaks. Malcolm X continues.")
    result,audit=consistent_references(source,edited)
    assert result["scenes"][0]["narration"].endswith("Malcolm X continues.")
    assert not audit["shortened_added_formal_references"]
