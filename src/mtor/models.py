from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Iterable


@dataclass(frozen=True)
class Meal:
    """A protein-containing meal used to estimate leucine and MPS triggering."""

    time: datetime
    source: str
    protein_g: float
    amount: float | None = None
    leucine_g: float | None = None
    notes: str = ""

    def __post_init__(self) -> None:
        if self.protein_g < 0:
            raise ValueError("protein_g must be non-negative")
        if self.leucine_g is not None and self.leucine_g < 0:
            raise ValueError("leucine_g must be non-negative")


@dataclass(frozen=True)
class WorkoutSet:
    exercise: str
    sets: int
    reps: int
    rpe: float
    muscle_group: str = "general"
    rest_seconds: int = 90
    eccentric: bool = False

    def __post_init__(self) -> None:
        if self.sets <= 0:
            raise ValueError("sets must be positive")
        if self.reps <= 0:
            raise ValueError("reps must be positive")
        if not 1 <= self.rpe <= 10:
            raise ValueError("rpe must be between 1 and 10")
        if self.rest_seconds < 0:
            raise ValueError("rest_seconds must be non-negative")


@dataclass(frozen=True)
class Workout:
    start: datetime
    end: datetime
    sets: tuple[WorkoutSet, ...] = field(default_factory=tuple)
    name: str = "Strength session"
    novelty: float = 0.5  # 0 familiar, 1 novel; affects recovery cost and MPS boost.

    def __post_init__(self) -> None:
        if self.end < self.start:
            raise ValueError("workout end must be after start")
        if not 0 <= self.novelty <= 1:
            raise ValueError("novelty must be between 0 and 1")
        object.__setattr__(self, "sets", tuple(self.sets))

    @property
    def duration(self) -> timedelta:
        return self.end - self.start

    @property
    def muscle_groups(self) -> set[str]:
        return {s.muscle_group for s in self.sets}


@dataclass(frozen=True)
class MealAnalysis:
    meal: Meal
    estimated_leucine_g: float
    leucine_fraction: float
    protein_ok: bool
    leucine_ok: bool
    triggers_mps: bool
    trigger_strength: float
    message: str


@dataclass(frozen=True)
class WindowAnalysis:
    workout: Workout
    peak_start: datetime
    peak_end: datetime
    first_trigger: Meal | None
    minutes_to_first_trigger: int | None
    status: str
    score: float
    message: str


@dataclass(frozen=True)
class RefractoryAnalysis:
    meal: Meal
    active_until: datetime | None
    prior_trigger: Meal | None
    is_blunted: bool
    effect_multiplier: float
    message: str


@dataclass(frozen=True)
class WorkoutAnalysis:
    workout: Workout
    mechanical_tension: float
    metabolic_stress: float
    damage: float
    recovery_cost: float
    activation_score: float
    message: str


@dataclass(frozen=True)
class DayAnalysis:
    date: str
    meals: tuple[MealAnalysis, ...]
    workouts: tuple[WorkoutAnalysis, ...]
    windows: tuple[WindowAnalysis, ...]
    refractory: tuple[RefractoryAnalysis, ...]
    mps_triggers: int
    leucine_compliance: float
    readiness_score: float
    recommendations: tuple[str, ...]


def ensure_tuple(items: Iterable) -> tuple:
    return tuple(items) if items is not None else tuple()
