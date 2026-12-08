# Setup

## Install and run

Use Python 3.12 from the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python src/serve_dashboard.py --port 8786
```

On Windows, activate with `.venv\Scripts\activate`. Open http://127.0.0.1:8786/ and keep the terminal running. Stop with Ctrl+C. The prepared Mac environment is `.venv_styles/bin/python`.

The included evidence supports charts, historical replay, and calculated chat answers without model downloads. Broader generated explanations require the optional language model below. Numerical forecasts come from the saved forecasting models, not the LLM.

## Optional local language model

```bash
python src/setup_local_model.py
python src/run_app.py --port 8786
```

This downloads approximately 2.5 GB of Qwen3 4B weights and llama.cpp into `.local_runtime/`. Automatic runtime installation supports Apple-silicon macOS. On other platforms, run `python src/setup_local_model.py --model-only`, install the official llama.cpp binary linked in `models/local_llm.json`, and run `python src/run_local_model.py --binary /path/to/llama-server` in another terminal before starting `serve_dashboard.py`. No API key is needed.

## Reproduce the study

The included aggregate photo snapshots and raw search/macro snapshots are sufficient for training. Rebuilding the original photo aggregates from external annotation metadata is optional (`prepare_broad_styles.py`, then `prepare_us_styles.py`) and requires downloading the original sources.

```bash
python src/prepare_unified.py
python src/fit_unified.py
python src/analyze_unified.py
python src/tune_unified.py
```

Training rebuilds all four active target groups, model selections, forecasts, assessments, and relationship checks. It can take substantially longer than launching the app. Analysis writes `docs/EVALUATION.md`, its figure, and CSV tables under `data/processed/unified/supplementary/` without changing the selected models.

`tune_unified.py` separately compares three Ridge strengths (1, 10, 100) on matching validation targets. It writes the expanded tuning tables and updates the evaluation report. It leaves the saved models and demo forecasts unchanged. Run it after training to refresh its artifact hashes.

Search models retain their recorded 103-signal predictor matrix, including separate source measurements. The combined-photo models use the 57-signal matrix. These predictor catalogs are recorded in `catalog.json` and each saved model’s `shared_ids`; the app always exposes 57 forecast targets. See [methods](docs/METHODS.md).

## Verify

```bash
python -m unittest discover -s tests -v
node --test tests/*.mjs
```

Node.js 20 or newer is needed only for JavaScript tests. Keep `.env`, virtual environments, downloaded runtime weights, logs, and chat histories out of Git. Chat sessions are in memory and expire after two hours.
