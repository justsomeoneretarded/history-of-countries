import pytest
from history_of_countries import runner,sourcing
from history_of_countries.core import PipelineError,read_json,save_json

def test_still_only_supply_does_not_block_production():
    report=sourcing.preflight({"assets":[{"id":"still","medium":"photo"}]},8.75)
    assert report["possible"] is True
    assert report["available_footage_seconds"]==0 and report["minimum_required_footage_seconds"]==0


def test_preflight_is_an_optimistic_bound_and_never_counts_same_clip_twice():
    clip={"id":"camera","medium":"video","duration_seconds":60}
    catalog={"assets":[clip,clip,{"id":"other","medium":"video","duration_seconds":70}]}
    report=sourcing.preflight(catalog,8.75)
    assert report["available_footage_seconds"]==130
    assert report["possible"] is True
    assert "actual edited coverage" in report["scope"]
