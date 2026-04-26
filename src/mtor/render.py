from __future__ import annotations

from rich.console import Console, Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from .analysis import DISCLAIMER, weekly_report
from .models import DayAnalysis


def score_style(score: float) -> str:
    if score >= 80:
        return "bold green"
    if score >= 60:
        return "yellow"
    return "bold red"


def progress_bar(score: float, width: int = 24) -> str:
    score = max(0, min(100, score))
    filled = round(width * score / 100)
    return "█" * filled + "░" * (width - filled)


def meal_table(day: DayAnalysis) -> Table:
    table = Table(title="Leucine Threshold / Meal Trigger Analysis")
    table.add_column("Time")
    table.add_column("Source")
    table.add_column("Protein", justify="right")
    table.add_column("Leucine", justify="right")
    table.add_column("MPS")
    table.add_column("Note")
    for ma, ra in zip(day.meals, day.refractory):
        m = ma.meal
        mps = "ON" if ma.triggers_mps and not ra.is_blunted else ("BLUNTED" if ra.is_blunted else "off")
        table.add_row(m.time.strftime("%H:%M"), m.source, f"{m.protein_g:.0f}g", f"{ma.estimated_leucine_g:.2f}g", mps, ra.message if ra.is_blunted else ma.message)
    return table


def workout_table(day: DayAnalysis) -> Table:
    table = Table(title="Workout mTOR Stimulus and Anabolic Window")
    table.add_column("Session")
    table.add_column("Score", justify="right")
    table.add_column("Window")
    table.add_column("Status")
    table.add_column("Message")
    for wa in day.workouts:
        win = next((w for w in day.windows if w.workout is wa.workout), None)
        window = f"{wa.workout.end.strftime('%H:%M')}-{(wa.workout.end.replace()).strftime('%H:%M')}"
        if win:
            window = f"{win.peak_start.strftime('%H:%M')}-{win.peak_end.strftime('%H:%M')}"
            status = f"{win.status} ({win.score:.0f})"
            msg = win.message
        else:
            status = "n/a"
            msg = wa.message
        table.add_row(wa.workout.name, f"{wa.activation_score:.0f}", window, status, msg)
    return table


def recommendations_panel(day: DayAnalysis) -> Panel:
    lines = [f"• {r}" for r in day.recommendations]
    return Panel("\n".join(lines), title="Recovery / Readiness Recommendations", border_style="cyan")


def day_dashboard(day: DayAnalysis):
    header = Text()
    header.append(f"mTOR Hypertrophy Readiness — {day.date}\n", style="bold cyan")
    header.append(f"Readiness: {day.readiness_score:.1f}/100 {progress_bar(day.readiness_score)}\n", style=score_style(day.readiness_score))
    header.append(f"Effective MPS triggers: {day.mps_triggers} | Leucine compliance: {day.leucine_compliance:.0%}")
    return Group(
        Panel(header, title="Dashboard", border_style="magenta"),
        meal_table(day),
        workout_table(day),
        recommendations_panel(day),
        Panel(DISCLAIMER, title="Science Disclaimer", border_style="red"),
    )


def weekly_dashboard(days: list[DayAnalysis] | tuple[DayAnalysis, ...]):
    report = weekly_report(days)
    table = Table(title="Weekly Hypertrophy Readiness / Recovery Report")
    table.add_column("Metric")
    table.add_column("Value", justify="right")
    table.add_row("Days analyzed", str(report["days"]))
    table.add_row("Avg readiness", f"{report['readiness']}/100")
    table.add_row("Leucine compliance", f"{report['leucine_compliance']:.0%}")
    table.add_row("MPS triggers", str(report["mps_triggers"]))
    table.add_row("Post-workout window coverage", f"{report['window_coverage']:.0%}")
    return Group(table, Panel(str(report["summary"]), title="Interpretation"), Panel(DISCLAIMER, title="Disclaimer", border_style="red"))


def render_to_text(renderable) -> str:
    console = Console(record=True, width=120, color_system=None)
    console.print(renderable)
    return console.export_text()
