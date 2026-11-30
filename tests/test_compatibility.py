from types import SimpleNamespace as NS

from app.services.compatibility import DISCLAIMER, evaluate


def project(**kw):
    base = dict(
        space_type="balcony", sunlight="full_sun", cover_type="open",
        wind_exposure="low", climate_zone="mediterranean", has_pets=False,
    )
    base.update(kw)
    return NS(**base)


def plant(**kw):
    base = dict(
        suitable_spaces=["outdoor"], light_needs=["full_sun"], wind_tolerance="high",
        min_temp_c=-5, toxicity={"pets": "non_toxic", "humans": "non_toxic"},
    )
    base.update(kw)
    return NS(**base)


def by_rule(result):
    return {r["rule"]: r for r in result["reasons"]}


def test_perfect_match():
    result = evaluate(project(), plant())
    assert result["level"] == "high"
    assert result["points"] == 0
    assert result["warnings"] == []


def test_indoor_plant_outdoors_is_blocking():
    result = evaluate(project(), plant(suitable_spaces=["indoor"]))
    assert result["level"] == "low"
    assert by_rule(result)["space"]["severity"] == "blocking"


def test_outdoor_plant_indoors_is_blocking():
    result = evaluate(project(space_type="indoor"), plant(suitable_spaces=["outdoor"]))
    assert result["level"] == "low"


def test_light_distance_one_is_one_point():
    result = evaluate(project(sunlight="partial_shade"), plant())
    assert result["points"] == 1
    assert result["level"] == "partial"


def test_light_distance_two_is_blocking():
    result = evaluate(project(sunlight="shade"), plant())
    assert result["level"] == "low"
    assert by_rule(result)["light"]["severity"] == "blocking"


def test_covered_lowers_light_one_level():
    result = evaluate(project(cover_type="covered"), plant())
    assert result["points"] == 1
    assert result["level"] == "partial"


def test_covered_matches_partial_shade_plant():
    result = evaluate(project(cover_type="covered"), plant(light_needs=["partial_shade"]))
    assert result["level"] == "high"
    assert by_rule(result)["cover"]["severity"] == "note"


def test_indoor_skips_outdoor_rules():
    result = evaluate(
        project(space_type="indoor", wind_exposure="high", climate_zone="alpine", cover_type="covered"),
        plant(suitable_spaces=["indoor"], wind_tolerance="low", min_temp_c=10),
    )
    assert result["level"] == "high"
    assert "wind" not in by_rule(result)
    assert "frost" not in by_rule(result)
    assert "cover" not in by_rule(result)


def test_wind_high_vs_low_is_two_points():
    result = evaluate(project(wind_exposure="high"), plant(wind_tolerance="low"))
    assert result["points"] == 2
    assert result["level"] == "partial"


def test_wind_high_vs_medium_is_one_point():
    assert evaluate(project(wind_exposure="high"), plant(wind_tolerance="medium"))["points"] == 1


def test_wind_medium_vs_low_is_one_point():
    assert evaluate(project(wind_exposure="medium"), plant(wind_tolerance="low"))["points"] == 1


def test_three_points_make_it_low():
    result = evaluate(project(wind_exposure="high", sunlight="partial_shade"), plant(wind_tolerance="low"))
    assert result["points"] == 3
    assert result["level"] == "low"


def test_frost_gap_zero_is_ok():
    result = evaluate(project(climate_zone="adriatic"), plant(min_temp_c=-5))
    assert result["level"] == "high"


def test_frost_gap_five_is_one_point():
    result = evaluate(project(climate_zone="adriatic"), plant(min_temp_c=0))
    assert result["points"] == 1
    assert by_rule(result)["frost"]["severity"] == "penalty"


def test_frost_gap_six_is_blocking():
    result = evaluate(project(climate_zone="adriatic"), plant(min_temp_c=1))
    assert result["level"] == "low"
    assert by_rule(result)["frost"]["severity"] == "blocking"


def test_missing_temperature_skips_rule_with_note():
    result = evaluate(project(), plant(min_temp_c=None))
    assert result["level"] == "high"
    assert result["missing_data"] is True
    assert by_rule(result)["frost"]["severity"] == "note"


def test_missing_light_data_skips_rule():
    result = evaluate(project(), plant(light_needs=None))
    assert result["missing_data"] is True
    assert by_rule(result)["light"]["severity"] == "note"


def test_pets_toxic_gives_warning_but_keeps_level():
    result = evaluate(project(has_pets=True), plant(toxicity={"pets": "toxic", "humans": "non_toxic"}))
    assert result["level"] == "high"
    assert [w["rule"] for w in result["warnings"]] == ["pets"]


def test_pets_unknown_gives_warning():
    result = evaluate(project(has_pets=True), plant(toxicity=None))
    assert len(result["warnings"]) == 1


def test_no_pets_no_warning():
    result = evaluate(project(has_pets=False), plant(toxicity={"pets": "toxic"}))
    assert result["warnings"] == []


def test_non_toxic_for_pets_no_warning():
    assert evaluate(project(has_pets=True), plant())["warnings"] == []


def test_disclaimer_always_present():
    assert evaluate(project(), plant())["disclaimer"] == DISCLAIMER