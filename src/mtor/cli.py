from __future__ import annotations

import argparse
from datetime import datetime, timedelta
from pathlib import Path

from rich.console import Console

from .analysis import analyze_day, analyze_meal, parse_time, refractory_status
from .models import Meal
from .render import day_dashboard, weekly_dashboard
from .storage import load_json, sample_data, save_json


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mtor", description="TUI-style dashboard for mTOR/MPS meal timing and hypertrophy readiness.")
    sub = parser.add_subparsers(dest="command")

    dash = sub.add_parser("dashboard", help="Render a daily dashboard from sample or JSON data.")
    dash.add_argument("--data", type=Path, help="JSON state file with meals/workouts.")
    dash.add_argument("--save-sample", type=Path, help="Write sample JSON data and exit.")

    meal = sub.add_parser("meal", help="Analyze a single meal leucine/protein trigger.")
    meal.add_argument("source")
    meal.add_argument("protein_g", type=float)
    meal.add_argument("--time", default=None, help="ISO timestamp; defaults to now.")
    meal.add_argument("--leucine-g", type=float, default=None)

    refr = sub.add_parser("refractory", help="Check whether a meal is blunted by a prior trigger.")
    refr.add_argument("prior_time", help="ISO time of prior qualifying trigger")
    refr.add_argument("meal_time", help="ISO time of current meal")
    refr.add_argument("--source", default="whey")
    refr.add_argument("--protein-g", type=float, default=30)

    sub.add_parser("weekly", help="Render a sample weekly readiness report.")
    return parser


def command_dashboard(args, console: Console) -> int:
    if args.save_sample:
        meals, workouts = sample_data()
        save_json(args.save_sample, meals, workouts)
        console.print(f"[green]Wrote sample data to {args.save_sample}[/green]")
        return 0
    meals, workouts = load_json(args.data) if args.data else sample_data()
    date = (meals[0].time.date().isoformat() if meals else datetime.now().date().isoformat())
    console.print(day_dashboard(analyze_day(date, meals, workouts)))
    return 0


def command_meal(args, console: Console) -> int:
    time = parse_time(args.time) if args.time else datetime.now()
    analysis = analyze_meal(Meal(time, args.source, args.protein_g, leucine_g=args.leucine_g))
    console.print(f"[bold]Meal:[/bold] {args.source}")
    console.print(f"Protein: {args.protein_g:.1f}g | Estimated leucine: {analysis.estimated_leucine_g:.2f}g")
    console.print(f"MPS trigger: {'YES' if analysis.triggers_mps else 'NO'} | Strength: {analysis.trigger_strength:.0%}")
    console.print(analysis.message)
    return 0


def command_refractory(args, console: Console) -> int:
    prior = Meal(parse_time(args.prior_time), "prior whey", 30, leucine_g=2.7)
    current = Meal(parse_time(args.meal_time), args.source, args.protein_g)
    result = refractory_status(current, [prior])
    console.print(f"Effect multiplier: {result.effect_multiplier:.0%}")
    console.print(result.message)
    return 0


def command_weekly(console: Console) -> int:
    meals, workouts = sample_data()
    days = []
    for offset in range(7):
        shifted_meals = [Meal(m.time + timedelta(days=offset), m.source, m.protein_g, m.amount, m.leucine_g, m.notes) for m in meals]
        shifted_workouts = [w for w in workouts] if offset in (0, 2, 4) else []
        days.append(analyze_day(shifted_meals[0].time.date().isoformat(), shifted_meals, shifted_workouts))
    console.print(weekly_dashboard(days))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    console = Console()
    if args.command in (None, "dashboard"):
        if args.command is None:
            args.data = None
            args.save_sample = None
        return command_dashboard(args, console)
    if args.command == "meal":
        return command_meal(args, console)
    if args.command == "refractory":
        return command_refractory(args, console)
    if args.command == "weekly":
        return command_weekly(console)
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
