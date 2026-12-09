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
- Technical walkthrough: link pending.

The product demo is included in `videos/`. The separate 5–10 minute technical walkthrough is still pending.

## Evaluation

Ridge regression and histogram gradient boosting use expanding chronological fits. Validation chooses hyperparameters, model families, and the simple reference; later test months measure performance. Test outcomes never choose replacement models.

For US skinny-jeans searches, matched Ridge tests through October 2023 give one-month MAE of **2.65 without world indicators vs. 2.43 with them (8.3% lower)**. Three-month MAE is **4.25 vs. 4.45 (4.7% higher)**. These comparisons hold the other-fashion inputs and test dates fixed within each horizon. They are not a claim that all styles benefit. Full-period scores, failure analysis, calendar/context ablations, and forecasting latency are in [docs/EVALUATION.md](docs/EVALUATION.md).

MAE measures average absolute error in each dataset’s units. Search interest is relative attention, not sales; photo shares describe the sampled labels, not national adoption. Historical replay uses revised macro observations and retrospectively normalized Trends exports. [Methods and sources](docs/METHODS.md).

## Individual Contributions

Solo project by Scarlett Francini. External data, models, and AI assistance: [ATTRIBUTION.md](ATTRIBUTION.md).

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
