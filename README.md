# Fashion Forecaster

An expandable research tool for forecasting fashion measurements and testing whether economic and geopolitical indicators improve predictions.

## What it Does

Fashion Forecaster asks whether economic and geopolitical conditions help predict fashion changes beyond what a style's own history already tells us. Establishing this matters before using those indicators to inform trend research or planning. The project connects to [GeoStyle (ICCV 2019)](https://geostyle.cs.cornell.edu/), which supplies clothing-attribute data, and [Knowledge Enhanced Neural Fashion Trend Forecasting (ICMR 2020)](https://arxiv.org/abs/2005.03297), which motivates investigating contextual information. This expandable research tool tests one- and three-month forecasts using 11 US Google Trends histories and 46 clothing features pooled from StreetStyle-27K and GeoStyle label counts. Users can replay historical forecasts, reveal recorded outcomes, compare models with simple references, and ask questions grounded in the evidence. Search indexes and photo percentages retain distinct units. Methods and the relationship to prior research are detailed in [docs/METHODS.md](docs/METHODS.md).

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python src/serve_dashboard.py --port 8786
```

Open http://127.0.0.1:8786/. Charts and calculated chat answers work immediately. Optional local Qwen3 setup: [SETUP.md](SETUP.md). No API key is required.

## Video Links

- [Product demo — 4:49](videos/ML_Francini.mp4) ([YouTube](https://youtu.be/YkMm920ZHXM))
- [Technical walkthrough — 7:24](videos/Technical_Walkthrough_Francini.mp4) ([YouTube](https://youtu.be/uWCv7dWctZI))

Both recordings are included in `videos/` and linked on YouTube.

## Evaluation

Ridge regression and histogram gradient boosting use expanding chronological fits. Validation chooses hyperparameters, model families, and the simple reference; later test months measure performance. Test outcomes never choose replacement models.

For US skinny-jeans searches, matched Ridge tests through October 2023 give one-month MAE of **2.65 without world indicators vs. 2.43 with them (8.3% lower)**. Three-month MAE is **4.25 vs. 4.45 (4.7% higher)**. These comparisons hold the other-fashion inputs and test dates fixed within each horizon. They are not a claim that all styles benefit. Full-period scores, failure analysis, calendar/context ablations, and forecasting latency are in [docs/EVALUATION.md](docs/EVALUATION.md).

MAE measures average absolute error in each dataset’s units. Search interest is relative attention, not sales; photo shares describe the sampled labels, not national adoption. Historical replay uses revised macro observations and retrospectively normalized Trends exports. [Methods and sources](docs/METHODS.md).

## Individual Contributions

Solo project by Scarlett Francini. External data, models, and AI assistance: [ATTRIBUTION.md](ATTRIBUTION.md).

## Technical Overview

- **Data sources:** Saved Google Trends exports provide 11 US search histories. Released StreetStyle-27K and GeoStyle annotation metadata provide clothing labels. Economic and geopolitical snapshots come from FRED, Economic Policy Uncertainty, and the geopolitical-risk index. Source manifests record provenance and checksums; original photo-annotation importers and `src/collect_macro.py` support data collection.
- **Monthly measurements:** `src/prepare_unified.py` parses dates and search values, including values reported as `<1`. `src/combine_photos.py` pools positive-label and available-label counts before calculating 46 clothing percentages. Search indexes and photo percentages retain separate units and coverage dates.
- **Prediction inputs:** `src/fit_unified.py:feature_rows()` constructs earlier values, rolling summaries, calendar features, and optional other-fashion and world inputs. The additional inputs lag the forecast date by two months. Missingness flags identify unavailable other-fashion measurements.
- **Forecasting models:** `src/fit_unified.py` trains Ridge regression and histogram gradient boosting to predict changes one or three months ahead. Each expanding training window fits its own median imputation and standardization. Validation selects settings and model families. Saved pipelines live in `models/unified/`; the interface displays their precomputed forecasts.
- **Evaluation:** Later test targets compare models with last-value and seasonal baselines using MAE, RMSE, and direction accuracy. `src/analyze_unified.py` produces error analysis, calendar/world ablations, and inference timings. `src/tune_unified.py` separately compares three Ridge strengths on matching validation targets. Results and their scope are documented in [docs/EVALUATION.md](docs/EVALUATION.md).
- **Chat and interface:** `src/serve_dashboard.py` serves the browser interface and Python chat service. Supported numerical questions use calculations from saved evidence. `src/unified_chat.py` resolves questions and selects relevant records; `src/broad_chat.py` manages bounded conversation history. Broader explanations can use pretrained local Qwen3 through llama.cpp, with prompts and response checks in `src/llm_client.py`. Qwen uses inference without fine-tuning. The browser also handles supported historical questions using the selected date cutoff.

Source details, feature definitions, and evaluation assumptions: [docs/METHODS.md](docs/METHODS.md). Installation and reproduction commands: [SETUP.md](SETUP.md).

## Repository

| Path | Contents |
|---|---|
| `src/` | Data preparation, forecasting, analysis, chat, and server |
| `web/` | Interface and saved numerical evidence |
| `data/` | Source snapshots, provenance, predictions, and evaluation tables |
| `models/` | Fitted forecasting pipelines and local LLM configuration |
| `notebooks/` | Reserved for exploration notebooks; this project uses Python scripts |
| `videos/` | Required product demo and technical walkthrough recordings |
| `tests/` | Numerical, temporal, conversation, and interface checks |
| `docs/` | Methods and evaluation |

Installation, reproduction, and test commands: [SETUP.md](SETUP.md).
