from datetime import datetime, timedelta

import pytest

from mtor.analysis import (
    DISCLAIMER,
    analyze_anabolic_window,
    analyze_day,
    analyze_meal,
    analyze_workout,
    estimate_leucine,
    leucine_response,
    parse_time,
    refractory_status,
    source_leucine_density,
    weekly_report,
)
from mtor.cli import main
from mtor.models import Meal, Workout, WorkoutSet
from mtor.render import day_dashboard, progress_bar, render_to_text, score_style, weekly_dashboard
from mtor.storage import load_json, sample_data, save_json
from mtor.app import MtorApp


def dt(hour, minute=0):
    return datetime(2026, 4, 26, hour, minute)


def workout():
    return Workout(dt(17), dt(18), (WorkoutSet("Squat", 4, 8, 8, "legs"),), name="Squat day")


def test_app_instantiates():
    assert MtorApp() is not None


def test_source_density_known_and_unknown():
    assert source_leucine_density("whey isolate") > source_leucine_density("rice")
    assert source_leucine_density("mystery") == source_leucine_density("unknown")


def test_estimate_leucine_uses_explicit_value():
    assert estimate_leucine(Meal(dt(8), "eggs", 12, leucine_g=1.4)) == 1.4


def test_estimate_leucine_from_source():
    assert estimate_leucine(Meal(dt(8), "whey", 30)) == 2.4


def test_analyze_meal_triggers_at_thresholds():
    result = analyze_meal(Meal(dt(12), "chicken", 40, leucine_g=2.6))
    assert result.triggers_mps
    assert result.protein_ok
    assert result.leucine_ok


def test_analyze_meal_low_leucine_not_trigger():
    result = analyze_meal(Meal(dt(8), "eggs", 12, leucine_g=1.4))
    assert not result.triggers_mps
    assert "Below" in result.message or "below" in result.message


def test_leucine_response_bounds():
    assert leucine_response(-1) == 0
    assert 0 < leucine_response(2.5) < 1
    assert leucine_response(10) <= 1


def test_refractory_blunts_second_trigger():
    prior = Meal(dt(12), "whey", 30, leucine_g=2.7)
    current = Meal(dt(15), "whey", 30, leucine_g=2.7)
    result = refractory_status(current, [prior])
    assert result.is_blunted
    assert result.effect_multiplier == 0.5


def test_refractory_allows_after_four_hours():
    prior = Meal(dt(12), "whey", 30, leucine_g=2.7)
    current = Meal(dt(16, 1), "whey", 30, leucine_g=2.7)
    result = refractory_status(current, [prior])
    assert not result.is_blunted
    assert result.effect_multiplier == 1.0


def test_anabolic_window_covered():
    w = workout()
    meal = Meal(dt(18, 30), "whey", 30, leucine_g=2.7)
    result = analyze_anabolic_window(w, [meal])
    assert result.status == "covered"
    assert result.minutes_to_first_trigger == 30
    assert result.score > 80


def test_anabolic_window_missed():
    w = workout()
    meal = Meal(dt(21), "whey", 30, leucine_g=2.7)
    result = analyze_anabolic_window(w, [meal])
    assert result.status == "missed"
    assert result.score == 35.0


def test_workout_score_high_for_hard_leg_session():
    w = Workout(dt(17), dt(18), (WorkoutSet("Squat", 5, 10, 9, "legs", 60, True), WorkoutSet("Leg press", 4, 15, 9, "quads", 45)), novelty=0.7)
    result = analyze_workout(w)
    assert result.activation_score >= 80
    assert result.recovery_cost > 0


def test_workout_validation_rejects_bad_rpe():
    with pytest.raises(ValueError):
        WorkoutSet("Curl", 3, 10, 11)


def test_meal_validation_rejects_negative_protein():
    with pytest.raises(ValueError):
        Meal(dt(8), "whey", -1)


def test_workout_validation_rejects_end_before_start():
    with pytest.raises(ValueError):
        Workout(dt(10), dt(9), ())


def test_analyze_day_counts_effective_triggers_and_recs():
    meals = [Meal(dt(8), "whey", 30, leucine_g=2.7), Meal(dt(10), "whey", 30, leucine_g=2.7), Meal(dt(19), "chicken", 40, leucine_g=2.8)]
    day = analyze_day("2026-04-26", meals, [workout()])
    assert day.mps_triggers == 2
    assert any("4h" in r or "refractory" in r for r in day.recommendations)


def test_weekly_report_empty():
    report = weekly_report([])
    assert report["days"] == 0
    assert report["summary"] == "No data yet."


def test_weekly_report_with_days():
    meals, workouts = sample_data()
    day = analyze_day("2026-04-26", meals, workouts)
    report = weekly_report([day])
    assert report["days"] == 1
    assert report["mps_triggers"] >= 1


def test_progress_bar_width_and_style():
    assert len(progress_bar(50, width=10)) == 10
    assert score_style(85) == "bold green"
    assert score_style(65) == "yellow"
    assert score_style(40) == "bold red"


def test_render_dashboard_contains_disclaimer():
    meals, workouts = sample_data()
    day = analyze_day("2026-04-26", meals, workouts)
    text = render_to_text(day_dashboard(day))
    assert "Leucine Threshold" in text
    assert "Educational planning estimate" in text


def test_render_weekly_dashboard():
    meals, workouts = sample_data()
    day = analyze_day("2026-04-26", meals, workouts)
    text = render_to_text(weekly_dashboard([day]))
    assert "Weekly Hypertrophy" in text


def test_storage_roundtrip(tmp_path):
    meals, workouts = sample_data()
    path = tmp_path / "state.json"
    save_json(path, meals, workouts)
    loaded_meals, loaded_workouts = load_json(path)
    assert loaded_meals[0].source == meals[0].source
    assert loaded_workouts[0].sets[0].exercise == workouts[0].sets[0].exercise


def test_parse_time_valid_and_invalid():
    assert parse_time("2026-04-26T18:15").hour == 18
    with pytest.raises(ValueError):
        parse_time("not-a-date")


def test_cli_help(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    assert "mTOR" in capsys.readouterr().out


def test_cli_meal(capsys):
    assert main(["meal", "whey", "30", "--leucine-g", "2.7", "--time", "2026-04-26T12:00"]) == 0
    assert "MPS trigger" in capsys.readouterr().out


def test_cli_dashboard_save_sample(tmp_path, capsys):
    path = tmp_path / "sample.json"
    assert main(["dashboard", "--save-sample", str(path)]) == 0
    assert path.exists()
    assert "Wrote sample" in capsys.readouterr().out


def test_disclaimer_is_safe():
    assert "not medical advice" in DISCLAIMER.lower()
    assert "does not measure" in DISCLAIMER.lower()
