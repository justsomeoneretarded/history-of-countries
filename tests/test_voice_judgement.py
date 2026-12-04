"""Order consistency and complete comparative score contracts."""
import pytest
from history_of_countries.core import PipelineError
from scripts.voice_judgement import decision, validate

def test_reversed_first_position_bias_is_not_called_a_quality_winner():
    pair=[{"name":"Female","provider":"Chatterbox"},{"name":"Puck","provider":"Gemini"}]
    name,reason,tie=decision(pair,{"selected":"Female"},{"selected":"Puck"})
    assert name=="Puck" and tie and "did not establish" in reason

def test_consistent_preference_selects_the_custom_voice_when_it_wins_both_orders():
    pair=[{"name":"Female","provider":"Chatterbox"},{"name":"Puck","provider":"Gemini"}]
    name,reason,tie=decision(pair,{"selected":"Female"},{"selected":"Female"})
    assert name=="Female" and not tie

def test_all_anonymous_recordings_need_finite_actual_scores():
    row={"label":"A","naturalness":8.5,"rhythm":8,"clarity":9,"fit":8}
    assert validate({"assessments":[row],"preferred":"tie"},["A"])["A"]==row
    with pytest.raises(PipelineError):
        validate({"assessments":[],"preferred":"A"},["A"])
    with pytest.raises(PipelineError):
        validate({"assessments":[{**row,"naturalness":float("nan")}],"preferred":"A"},["A"])
