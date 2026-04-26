from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from .models import Meal, Workout, WorkoutSet


def sample_data() -> tuple[list[Meal], list[Workout]]:
    day = datetime(2026, 4, 26)
    meals = [
        Meal(day.replace(hour=8, minute=0), "2 eggs", 12, leucine_g=1.4),
        Meal(day.replace(hour=12, minute=15), "chicken rice bowl", 38),
        Meal(day.replace(hour=15, minute=0), "whey shake", 28),
        Meal(day.replace(hour=19, minute=10), "salmon and yogurt", 42),
    ]
    workout = Workout(
        start=day.replace(hour=17, minute=30),
        end=day.replace(hour=18, minute=20),
        name="Lower body hypertrophy",
        novelty=0.4,
        sets=(
            WorkoutSet("Back squat", 4, 8, 8.5, "legs", 120, eccentric=True),
            WorkoutSet("Romanian deadlift", 3, 10, 8, "hamstrings", 120, eccentric=True),
            WorkoutSet("Leg press", 3, 15, 9, "quads", 60),
        ),
    )
    return meals, [workout]


def save_json(path: str | Path, meals: list[Meal], workouts: list[Workout]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "meals": [m.__dict__ | {"time": m.time.isoformat()} for m in meals],
        "workouts": [
            {
                "start": w.start.isoformat(),
                "end": w.end.isoformat(),
                "name": w.name,
                "novelty": w.novelty,
                "sets": [s.__dict__ for s in w.sets],
            }
            for w in workouts
        ],
    }
    p.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def load_json(path: str | Path) -> tuple[list[Meal], list[Workout]]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    meals = [Meal(time=datetime.fromisoformat(m.pop("time")), **m) for m in payload.get("meals", [])]
    workouts = []
    for w in payload.get("workouts", []):
        sets = [WorkoutSet(**s) for s in w.get("sets", [])]
        workouts.append(Workout(datetime.fromisoformat(w["start"]), datetime.fromisoformat(w["end"]), tuple(sets), w.get("name", "Strength session"), w.get("novelty", 0.5)))
    return meals, workouts
