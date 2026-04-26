# mTOR — Molecular Biology Timing Dashboard

`mtor` is a Python TUI/CLI package that turns a strength-training day into an educational, science-inspired dashboard for muscle protein synthesis (MPS) timing. It focuses on practical heuristics from the mTOR hypertrophy idea: protein/leucine meal triggers, post-workout timing, refractory spacing, and weekly readiness.

## What it does

- Estimates whether meals reach a simplified anabolic trigger: **~20g protein plus ~2.5g leucine**.
- Flags meals that may fall inside the **~4 hour refractory period** after a prior MPS pulse.
- Checks whether a qualifying meal lands inside the **0–2 hour post-workout responsive window**.
- Scores workout stimulus from sets, reps, RPE, muscle group, high-rep metabolic work, and eccentric damage.
- Produces a daily dashboard and weekly hypertrophy readiness / recovery report.
- Can save/load simple JSON state for local, no-network persistence.

## Install

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
```

## Usage

Show the sample dashboard:

```bash
mtor dashboard
# or
PYTHONPATH=src python3 -m mtor dashboard
```

Analyze a single meal:

```bash
mtor meal whey 30 --leucine-g 2.7 --time 2026-04-26T19:00
mtor meal "2 eggs" 12 --leucine-g 1.4
```

Check refractory timing:

```bash
mtor refractory 2026-04-26T12:00 2026-04-26T15:00 --source whey --protein-g 30
```

Write sample JSON, then render from it:

```bash
mtor dashboard --save-sample data/sample.json
mtor dashboard --data data/sample.json
```

Weekly report:

```bash
mtor weekly
```

Help works through the module entry point:

```bash
PYTHONPATH=src python3 -m mtor --help
```

## Test command

```bash
.venv/bin/pytest tests/ -q
```

## Science disclaimer

This tool is an **educational planning estimate only**. It does not measure mTOR, MPS, amino-acid kinetics, hormones, or muscle gain. Responses vary by individual biology, age, training status, energy intake, sleep, health conditions, medications, and the food matrix. The thresholds used here are simplified consumer heuristics, not medical precision claims. This package is not medical advice and should not be used to diagnose, treat, or manage disease.

## Project layout

- `src/mtor/models.py` — dataclasses for meals, workouts, and analysis results.
- `src/mtor/analysis.py` — leucine threshold, anabolic window, refractory, workout, day, and weekly logic.
- `src/mtor/render.py` — Rich dashboard/report render helpers.
- `src/mtor/storage.py` — JSON sample persistence.
- `src/mtor/cli.py` and `src/mtor/__main__.py` — command-line/TUI entry points.
