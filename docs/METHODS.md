# Methods

## Research question

Do other fashion measurements and earlier economic/geopolitical indicators improve forecasts compared with a style’s own history and simple references? GeoStyle (Mall et al., ICCV 2019, https://geostyle.cs.cornell.edu/) provides released clothing attributes. Knowledge Enhanced Neural Fashion Trend Forecasting (Ma et al., ICMR 2020, https://arxiv.org/abs/2005.03297) motivates studying contextual information. This project does not reproduce either paper’s architecture or reported results.

## Data

The targets are 11 US Google Trends series and 46 clothing features. Search series are normalized separately to 0–100 and have different end dates. A reported `<1` becomes 0.5; missing values remain missing. Photo shares sum positive and available-label counts across matching StreetStyle-27K and GeoStyle labels before dividing. The pooled sample spans January 2013–May 2018. Its geography and source composition vary over time.

`data/raw/unified/` contains publisher search exports and source manifests. `data/processed/{us_styles,broad_styles}/` contains the source photo aggregates, metadata, and macro snapshots. `data/processed/unified/catalog.json` records source hashes, definitions, active targets, and predictor cohorts. Original annotation importers check source checksums and record missing-label denominators. Source photos are not redistributed.

## Features and models

Each horizon has a direct change target: the future value minus the value at the origin. Features include current and lagged values, a year-earlier value, recent changes, rolling summaries, calendar sine/cosine, and target-identity indicators. Shared-fashion features use measurements two months before the origin, excluding the target itself, with missingness flags. Context features add two-month-lagged economic/geopolitical values and three-month changes, interacted with target identities.

Search models use the recorded 103 source-specific predictors. Combined-photo models use 57 predictors after pooling. These are input features, not extra UI forecast targets. `shared_ids` in each joblib bundle fixes their identity and order. No future source values fill missing dates.

Ridge regression provides a regularized linear model. Histogram gradient boosting allows nonlinear effects. A training-only median imputer and StandardScaler precede each estimator. Predictions add the predicted change to the origin value and clip to 0–100.

## Temporal evaluation

Each source has fixed chronological validation and test boundaries in its audit. At every origin, fitting uses only targets already observed by that origin. Four validation origins compare two Ridge strengths and two tree sizes within each feature set/horizon. The selected configurations are evaluated across the full validation block to select a family. Expanding test fits may include earlier validation and completed test observations, never later outcomes. The last-value and year-earlier baselines use the same target dates; validation chooses the reference.

MAE is average absolute error, RMSE emphasizes larger misses, and direction accuracy compares rising/falling/flat changes. Cohort scores use the source’s definition weights. Per-style MAE and cohort-weighted MAE are different quantities. World-context comparisons hold the family, horizon, target dates, and shared-fashion inputs fixed.

The supplementary `tune_unified.py` experiment compares three Ridge strengths (1, 10, 100) at the same four validation origins for each group, horizon, and input set. It records all scores and per-target predictions, selecting the lowest validation MAE within the experiment. Added after earlier test inspection, it does not replace the saved deployment settings or provide a new untouched test. Model-family comparisons, hyperparameter tuning, and calendar/context ablation are distinct experiments.

## Relationships and chat

Relationship analysis reports raw correlation, seasonally adjusted monthly-change correlation, direction consistency in two time halves, circular-shift tests, and Benjamini–Hochberg correction. Historical browser questions recompute supported comparisons using only observations and completed forecast targets through the selected origin. The full-study ranking is hidden in historical replay.

Selected numerical questions are deterministic calculations from saved evidence. The Python assistant maintains bounded multi-turn sessions and retrieves structured source records. Broader explanations can use local Qwen3 4B through llama.cpp, with citation/numerical checks. No fine-tuning or SFT adapter is deployed.

## Limits

Retrospective Google Trends scaling and revised macroeconomic data do not reconstruct the exact information originally published at each date. Photo coverage is a mixed research sample. Independently forecast categories need not sum to 100. Associations do not identify event effects; historical average error is not a calibrated confidence interval. Search coverage does not match every photo category.
