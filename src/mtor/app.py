from __future__ import annotations

try:
    from textual.app import App, ComposeResult
    from textual.widgets import Footer, Header, Static
except Exception:  # pragma: no cover - textual import fallback for unusual envs
    App = object  # type: ignore
    ComposeResult = object  # type: ignore
    Header = Footer = Static = None  # type: ignore

from .analysis import analyze_day
from .render import render_to_text
from .storage import sample_data


class MtorApp(App):
    """Minimal Textual TUI wrapper around the dashboard report."""

    CSS = "Screen { padding: 1; } Static { padding: 1; }"
    TITLE = "mTOR Hypertrophy Dashboard"

    def compose(self) -> ComposeResult:  # type: ignore[override]
        meals, workouts = sample_data()
        day = analyze_day(meals[0].time.date().isoformat(), meals, workouts)
        yield Header()
        yield Static(render_to_text(__import__("mtor.render", fromlist=["day_dashboard"]).day_dashboard(day)))
        yield Footer()


def run() -> None:
    MtorApp().run()
