from __future__ import annotations

import math
from datetime import datetime, timedelta
from statistics import mean

from .models import (
    DayAnalysis,
    Meal,
    MealAnalysis,
    RefractoryAnalysis,
    WindowAnalysis,
    Workout,
    WorkoutAnalysis,
)

DISCLAIMER = (
    "Educational planning estimate only: mTOR/MPS responses vary by person, age, sex, "
    "training status, energy intake, sleep, health, and food matrix. This is not medical "
    "advice and does not measure cellular signaling or prescribe treatment."
)

LEUCINE_THRESHOLD_G = 2.5
PROTEIN_THRESHOLD_G = 20.0
REFRACTORY_HOURS = 4
ANABOLIC_WINDOW_HOURS = 2

# Approximate leucine density. Values are intentionally broad consumer estimates.
LEUCINE_BY_SOURCE = {
    "whey": 0.080,       # 2.4g per 30g protein-ish serving
    "chicken": 0.070,
    "beef": 0.064,
    "turkey": 0.068,
    "fish": 0.066,
    "salmon": 0.066,
    "tuna": 0.069,
    "egg": 0.085,        # roughly 0.7g per egg; as protein density fallback
    "eggs": 0.085,
    "greek yogurt": 0.075,
    "yogurt": 0.070,
    "milk": 0.080,
    "casein": 0.082,
    "tofu": 0.060,
    "soy": 0.063,
    "beans": 0.055,
    "lentils": 0.055,
    "rice": 0.045,
    "pea": 0.064,
    "mixed": 0.065,
    "unknown": 0.065,
}

MUSCLE_MULTIPLIER = {
    "legs": 1.25,
    "quads": 1.2,
    "hamstrings": 1.15,
    "glutes": 1.15,
    "back": 1.15,
    "chest": 1.05,
    "shoulders": 1.0,
    "arms": 0.9,
    "biceps": 0.85,
    "triceps": 0.85,
    "general": 1.0,
}


def source_leucine_density(source: str) -> float:
    text = source.lower().strip()
    for key, density in LEUCINE_BY_SOURCE.items():
        if key in text:
            return density
    return LEUCINE_BY_SOURCE["unknown"]


def estimate_leucine(meal: Meal) -> float:
    if meal.leucine_g is not None:
        return round(meal.leucine_g, 2)
    return round(meal.protein_g * source_leucine_density(meal.source), 2)


def leucine_response(leucine_g: float) -> float:
    """Smooth dose-response from near 0 to near 1 centered near 2.2g."""
    if leucine_g <= 0:
        return 0.0
    response = 1 / (1 + math.exp(-3.0 * (leucine_g - 2.2)))
    return max(0.0, min(1.0, response))


def analyze_meal(meal: Meal) -> MealAnalysis:
    leucine = estimate_leucine(meal)
    protein_ok = meal.protein_g >= PROTEIN_THRESHOLD_G
    leucine_ok = leucine >= LEUCINE_THRESHOLD_G
    triggers = protein_ok and leucine_ok
    strength = leucine_response(leucine) * min(1.0, meal.protein_g / 30.0)
    if triggers:
        message = f"{meal.source} flips the growth switch estimate ({leucine:.2f}g leucine, {meal.protein_g:.0f}g protein)."
    elif not leucine_ok and protein_ok:
        message = f"Protein is adequate, but estimated leucine ({leucine:.2f}g) is below the ~2.5g threshold."
    elif leucine_ok:
        message = f"Leucine is adequate, but total protein ({meal.protein_g:.0f}g) is below the ~20g trigger heuristic."
    else:
        message = f"Below MPS trigger estimate: {leucine:.2f}g leucine and {meal.protein_g:.0f}g protein."
    return MealAnalysis(meal, leucine, min(1.0, leucine / LEUCINE_THRESHOLD_G), protein_ok, leucine_ok, triggers, round(strength, 3), message)


def refractory_status(meal: Meal, prior_meals: list[Meal] | tuple[Meal, ...]) -> RefractoryAnalysis:
    prior_triggers = [m for m in prior_meals if m.time < meal.time and analyze_meal(m).triggers_mps]
    if not prior_triggers:
        return RefractoryAnalysis(meal, None, None, False, 1.0, "No prior MPS trigger is cooling down.")
    prior = max(prior_triggers, key=lambda m: m.time)
    active_until = prior.time + timedelta(hours=REFRACTORY_HOURS)
    blunted = meal.time < active_until and analyze_meal(meal).triggers_mps
    if blunted:
        msg = f"Blunted: prior trigger at {prior.time.strftime('%H:%M')} remains refractory until ~{active_until.strftime('%H:%M')}."
        mult = 0.5
    elif meal.time < active_until:
        msg = f"Within refractory cooldown until ~{active_until.strftime('%H:%M')}, but this meal was not a full trigger anyway."
        mult = 1.0
    else:
        msg = "Outside refractory period; a qualifying meal can create a distinct MPS pulse."
        mult = 1.0
    return RefractoryAnalysis(meal, active_until, prior, blunted, mult, msg)


def analyze_anabolic_window(workout: Workout, meals: list[Meal] | tuple[Meal, ...]) -> WindowAnalysis:
    start = workout.end
    end = workout.end + timedelta(hours=ANABOLIC_WINDOW_HOURS)
    triggers = [m for m in sorted(meals, key=lambda m: m.time) if start <= m.time <= end and analyze_meal(m).triggers_mps]
    if triggers:
        first = triggers[0]
        minutes = int((first.time - start).total_seconds() // 60)
        score = max(0.0, 100.0 - (minutes / (ANABOLIC_WINDOW_HOURS * 60)) * 35.0)
        status = "covered"
        msg = f"Post-workout trigger at +{minutes} min, inside the 0-2h responsive window."
    else:
        later = [m for m in sorted(meals, key=lambda m: m.time) if m.time > end and analyze_meal(m).triggers_mps]
        first = later[0] if later else None
        minutes = int((first.time - start).total_seconds() // 60) if first else None
        score = 35.0 if first else 15.0
        status = "missed"
        msg = "No qualifying leucine/protein meal inside the 0-2h post-workout window."
    return WindowAnalysis(workout, start, end, first, minutes, status, round(score, 1), msg)


def analyze_workout(workout: Workout) -> WorkoutAnalysis:
    raw_tension = 0.0
    metabolic = 0.0
    damage = 0.0
    for s in workout.sets:
        mult = MUSCLE_MULTIPLIER.get(s.muscle_group.lower(), 1.0)
        raw_tension += s.sets * s.reps * s.rpe * mult
        if s.reps >= 15:
            metabolic += s.sets * min(1.5, s.reps / 15) * (1.2 if s.rest_seconds <= 60 else 1.0)
        if s.eccentric:
            damage += s.sets * 1.5
    tension_score = min(70.0, raw_tension / 18.0)
    metabolic_score = min(20.0, metabolic * 2.0)
    damage_score = min(10.0, damage * 1.5)
    score = min(100.0, tension_score + metabolic_score + damage_score + workout.novelty * 5)
    recovery_cost = min(100.0, score * 0.45 + damage * 4 + workout.novelty * 15)
    if score >= 80:
        msg = "High mTOR stimulus estimate: strong tension with meaningful growth signal."
    elif score >= 55:
        msg = "Moderate hypertrophy stimulus; nutrition timing can help capitalize on it."
    else:
        msg = "Low-to-moderate stimulus; progressive overload may be the bigger lever."
    return WorkoutAnalysis(workout, round(raw_tension, 1), round(metabolic, 1), round(damage, 1), round(recovery_cost, 1), round(score, 1), msg)


def analyze_day(date: str, meals: list[Meal] | tuple[Meal, ...], workouts: list[Workout] | tuple[Workout, ...]) -> DayAnalysis:
    sorted_meals = tuple(sorted(meals, key=lambda m: m.time))
    meal_analyses = tuple(analyze_meal(m) for m in sorted_meals)
    workout_analyses = tuple(analyze_workout(w) for w in workouts)
    windows = tuple(analyze_anabolic_window(w, sorted_meals) for w in workouts)
    refractory = tuple(refractory_status(m, sorted_meals[:i]) for i, m in enumerate(sorted_meals))
    effective_triggers = sum(1 for ma, ra in zip(meal_analyses, refractory) if ma.triggers_mps and not ra.is_blunted)
    full_triggers = sum(1 for ma in meal_analyses if ma.triggers_mps)
    compliance = full_triggers / len(sorted_meals) if sorted_meals else 0.0
    avg_workout = mean([wa.activation_score for wa in workout_analyses]) if workout_analyses else 50.0
    window_score = mean([w.score for w in windows]) if windows else 70.0
    trigger_score = min(100.0, effective_triggers / 4 * 100)
    refractory_penalty = sum(1 for r in refractory if r.is_blunted) * 8
    readiness = max(0.0, min(100.0, avg_workout * 0.30 + window_score * 0.25 + trigger_score * 0.35 + compliance * 100 * 0.10 - refractory_penalty))
    recs: list[str] = []
    if compliance < 0.8:
        recs.append("Raise meal quality/quantity so more meals reach ~20g protein and ~2.5g leucine.")
    if any(w.status == "missed" for w in windows):
        recs.append("Place a qualifying protein meal within ~2h after lifting when practical.")
    if any(r.is_blunted for r in refractory):
        recs.append("Space full protein pulses about 4h apart to avoid refractory overlap.")
    if effective_triggers < 3:
        recs.append("Aim for 3-5 distinct daily MPS pulses rather than grazing every 1-2h.")
    if not recs:
        recs.append("Timing pattern looks supportive; keep prioritizing sleep, calories, and progressive overload.")
    return DayAnalysis(date, meal_analyses, workout_analyses, windows, refractory, effective_triggers, round(compliance, 3), round(readiness, 1), tuple(recs))


def weekly_report(days: list[DayAnalysis] | tuple[DayAnalysis, ...]) -> dict[str, object]:
    if not days:
        return {"days": 0, "readiness": 0.0, "leucine_compliance": 0.0, "mps_triggers": 0, "window_coverage": 0.0, "summary": "No data yet."}
    readiness = mean([d.readiness_score for d in days])
    compliance = mean([d.leucine_compliance for d in days])
    total_triggers = sum(d.mps_triggers for d in days)
    windows = [w for d in days for w in d.windows]
    coverage = (sum(1 for w in windows if w.status == "covered") / len(windows)) if windows else 0.0
    if readiness >= 80:
        summary = "Excellent hypertrophy readiness pattern for the week."
    elif readiness >= 60:
        summary = "Solid week with clear timing or recovery upgrades available."
    else:
        summary = "Recovery/readiness is constrained; improve meal triggers, spacing, and post-workout coverage."
    return {
        "days": len(days),
        "readiness": round(readiness, 1),
        "leucine_compliance": round(compliance, 3),
        "mps_triggers": total_triggers,
        "window_coverage": round(coverage, 3),
        "summary": summary,
    }


def parse_time(value: str) -> datetime:
    try:
        return datetime.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("time must be ISO format, e.g. 2026-04-26T18:15") from exc
