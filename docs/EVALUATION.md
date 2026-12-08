# Evaluation

## Chronological splits

Each source has an initial history, a validation period for model selection, and later test targets. Expanding fits use only labels observed by their origin. Counts below precede feature warm-up and horizon eligibility.

| Group | Initial months | Validation months | Test months | Validation starts | Test starts |
|---|---|---|---|---|---|
| us_directions | 168 | 36 | 61 | 2018-01-01 | 2021-01-01 |
| us_hemlines | 156 | 36 | 60 | 2017-01-01 | 2020-01-01 |
| us_denim | 168 | 36 | 71 | 2018-01-01 | 2021-01-01 |
| combined_outfits | 36 | 12 | 17 | 2016-01-01 | 2017-01-01 |

## Held-out forecast results

Selected world-context models versus the validation-selected simple reference, over matching test dates. Search-group errors are index points; photo-group errors are percentage points. Direction is the percentage of correct rising/falling/flat predictions. These are cohort-weighted scores, distinct from per-style MAE in the app.

| Group | Months ahead | Model | MAE | Reference MAE | RMSE | Direction % |
|---|---|---|---|---|---|---|
| us_directions | 1 | boosted_tree:context | 6.017 | 6.333 | 9.454 | 52.459 |
| us_directions | 3 | boosted_tree:context | 8.187 | 8.825 | 12.515 | 59.563 |
| us_hemlines | 1 | boosted_tree:context | 0.647 | 0.810 | 1.460 | 17.083 |
| us_hemlines | 3 | boosted_tree:context | 0.879 | 0.810 | 1.930 | 27.500 |
| us_denim | 1 | boosted_tree:context | 4.146 | 4.451 | 10.397 | 67.606 |
| us_denim | 3 | boosted_tree:context | 6.822 | 5.408 | 15.778 | 69.014 |
| combined_outfits | 1 | boosted_tree:context | 3.600 | 3.421 | 4.606 | 66.055 |
| combined_outfits | 3 | boosted_tree:context | 4.291 | 3.421 | 5.822 | 73.634 |

All eight methods and matching target counts: [matched comparisons](../data/processed/unified/supplementary/matched_comparisons.csv). Tuning candidates and validation errors: `data/processed/unified/<group>/validation_trials.csv`. Two Ridge strengths and two tree sizes use the same four tuning origins; full validation chooses the family.

## Expanded Ridge tuning

A supplementary validation experiment compares alpha=1, 10, and 100 within Ridge, holding the data, feature set, horizon, preprocessing, sample weights, and four forecast origins fixed. It covers 4 groups × 2 horizons × 3 input sets = 24 comparisons, with 72 configuration results. Lowest validation MAE selects the winner within each comparison. Test outcomes are not scored or used for selection.

Example: US fashion-direction searches, one-month horizon, history inputs. MAE is in search-index points.

| Ridge alpha | Validation MAE | RMSE | Predictions | Lowest MAE |
|---|---|---|---|---|
| 1 | 3.678769 | 6.529553 | 24 | No |
| 10 | 3.628327 | 6.413056 | 24 | No |
| 100 | 3.440224 | 6.013389 | 24 | Yes |

[All measured configurations](../data/processed/unified/supplementary/expanded_ridge_tuning.csv) and [per-target predictions](../data/processed/unified/supplementary/expanded_ridge_predictions.csv). Reproduce with `python src/tune_unified.py`. This experiment was added after earlier test inspection; it is not a new untouched evaluation. It does not replace the saved models, selections, or demo forecasts. A hash manifest verifies those artifacts remain unchanged.

## Failure analysis

For US-direction one-month forecasts, large observed changes have MAE 12.440 over 128 predictions, versus 2.562 over 238 other predictions. The threshold is the 90th percentile of pre-validation monthly changes. Lagged inputs have difficulty anticipating abrupt reversals.

The largest one-month US-direction miss is us_directions:discount_fashion in 2022-08: current 60.0, prediction 69.76, actual 30.0, absolute error 39.76. It predicted the wrong direction. This does not identify a cause for the movement.

Every group and horizon: [error partitions](../data/processed/unified/supplementary/error_partitions.csv) and [largest errors](../data/processed/unified/supplementary/largest_errors.csv). These residual summaries are unweighted per prediction.

## Controlled ablation

Calendar features and world indicators are switched independently in a 2×2 design. Ridge alpha=100, shared-fashion inputs, preprocessing, target dates, and expanding fits remain fixed. Results use all US-direction validation targets. This is an exploratory diagnostic, not an additional untouched test or a basis for replacing selected models.

| Months ahead | Calendar | World indicators | MAE | RMSE | Predictions |
|---|---|---|---|---|---|
| 1 | False | False | 3.340 | 5.838 | 216 |
| 1 | True | False | 3.367 | 5.841 | 216 |
| 1 | False | True | 3.753 | 6.335 | 216 |
| 1 | True | True | 3.767 | 6.353 | 216 |
| 3 | False | False | 4.332 | 7.788 | 216 |
| 3 | True | False | 4.404 | 7.841 | 216 |
| 3 | False | True | 5.302 | 9.577 | 216 |
| 3 | True | True | 5.358 | 9.695 | 216 |

Both additions increase MAE in this diagnostic. Context does not consistently help across styles or horizons.

![Forecast failures and controlled ablation](figures/current_error_ablation.svg)

## Inference efficiency

| Group | Months ahead | Median ms | p95 ms |
|---|---|---|---|
| us_directions | 1 | 0.307 | 0.346 |
| us_directions | 3 | 0.303 | 0.341 |
| us_hemlines | 1 | 0.302 | 0.361 |
| us_hemlines | 3 | 0.316 | 0.393 |
| us_denim | 1 | 0.310 | 0.433 |
| us_denim | 3 | 0.313 | 0.380 |
| combined_outfits | 1 | 0.308 | 0.354 |
| combined_outfits | 3 | 0.305 | 0.388 |

One prepared row, five warmups, fifty timed predictions, one CPU thread. This measures forecasting-pipeline inference, excluding feature creation, HTTP, retrieval, and language generation. The [manifest](../data/processed/unified/supplementary/analysis_manifest.json) records the machine and unchanged hashes for 48 fitted pipelines, predictions, and the app payload.

## Interpretation

Models can lose to simple references. Retrospective Trends normalization, revised economic data, and photo sampling limit generalization. Historical error is not a calibrated uncertainty interval. See [methods](METHODS.md) for source coverage and feature construction.
