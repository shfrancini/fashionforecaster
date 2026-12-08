# Self-assessment evidence

Use the official course DOCX on Gradescope. This sheet provides pointers, not an additional submission form. Claim at most 15 ML items. The following proposed selection totals 76 before the 73-point ML cap; course staff determine credit.

## Machine Learning: proposed 15 selections

| Rubric item | Points | Evidence pointer to paste |
|---|---:|---|
| Appropriate train/validation/test split | 3 | `src/fit_unified.py:fit_at, fit_cohort`; `data/processed/unified/supplementary/splits.csv`; `tests/test_unified.py:test_future_source_changes_cannot_change_past_features` |
| Baseline model | 3 | `src/fit_unified.py:fit_cohort` last-observation and seasonal-naive predictions; `data/processed/unified/supplementary/matched_comparisons.csv` |
| Systematic hyperparameter tuning | 5 | `src/fit_unified.py:fit_cohort`; `data/processed/unified/us_directions/validation_trials.csv` (four candidate configurations per feature set/horizon on matching validation origins) |
| Appropriate feature normalization/standardization | 3 | `src/fit_unified.py:model` training-fitted StandardScaler pipeline |
| Basic data preprocessing | 3 | `src/prepare_unified.py:build`; `src/combine_photos.py:pooled_cohort`; `src/fit_unified.py:model` training-only median imputation |
| Feature engineering | 5 | `src/fit_unified.py:feature_rows` lags, rolling summaries, calendar terms, source-availability flags, and context interactions |
| Applied ML to time-series forecasting | 7 | `src/fit_unified.py`; `models/unified/` (48 fitted pipelines); `tests/test_unified.py:test_saved_models_reproduce_forecasts_and_observed_cutoffs` |
| Controlled quantitative model comparison | 7 | `data/processed/unified/supplementary/matched_comparisons.csv`; `src/analyze_unified.py:main` matches family comparisons on the same targets |
| Three appropriate evaluation metrics | 3 | `src/metrics.py:score` MAE, RMSE, and direction accuracy; `docs/EVALUATION.md` |
| Used a transformer language model for inference | 3 | `models/local_llm.json` pinned Qwen3 4B; `src/run_local_model.py:command`; `src/llm_client.py:generate` and local llama.cpp integration; `data/processed/unified/supplementary/chat_inference.json` records a verified local answer |
| Error analysis with visualization and failure discussion | 7 | `docs/EVALUATION.md` Failure analysis; `docs/figures/current_error_ablation.svg`; `data/processed/unified/supplementary/error_partitions.csv` and `largest_errors.csv` |
| Ablation varying two independent methodological choices | 7 | `src/analyze_unified.py:main`; `data/processed/unified/supplementary/calendar_macro_ablation.csv` (calendar × world inputs, fixed Ridge/shared-fashion inputs, validation-only diagnostic) |
| Measured inference efficiency | 3 | `data/processed/unified/supplementary/inference_benchmark.csv` and `analysis_manifest.json`; five warmups, fifty repeats, single-row pipeline inference |
| Multi-turn conversation with context/history management | 7 | `src/broad_chat.py:BroadChatService.ask, clear`; `src/unified_chat.py:resolve, ask`; `tests/test_current_handoff.py` session isolation, follow-ups, clear, expiry, and history bounds |
| Completed individually | 10 | `README.md` Individual Contributions; Scarlett Francini worked without a partner |

Keep architecture comparison separate from the ablation: the first varies model family at fixed inputs; the second holds Ridge fixed and varies calendar/context inclusion. Do not claim the same work twice.

## Following Directions

Check these documentation items now:

- SETUP.md exists with installation instructions: `SETUP.md`.
- ATTRIBUTION.md includes data, model, software, and AI attribution: `ATTRIBUTION.md`; AI-assisted source files have a short file-level comment.
- Accurate dependencies are included: `requirements.txt`.
- README What it Does is one paragraph: `README.md`.
- README Quick Start is present: `README.md`.
- README Evaluation includes quantitative results: `README.md` and `docs/EVALUATION.md`.

Wait before checking:

- README Video Links: demo link exists; add the technical walkthrough link first.
- Repository recordings: `videos/ML_Francini.mp4` contains the 4:49 demo; add the actual technical walkthrough and its README link. Both recordings must be in the repository.
- Demo content: duration is verified at 4:49 (within 3–5 minutes); review the final recording to confirm its non-specialist presentation and that no code is shown.
- Technical walkthrough: finish it, check the required duration, and show code, methods, integration, and results.
- Self-assessment submitted: complete the official editable DOCX and submit it.
- Reflection: write your own answers in that DOCX.

The group-contributions checkbox is for partner projects. This is a solo project, although README still states who completed it.

## Cohesion and Motivation

Documentation/code evidence supports:

- One research question: `README.md` What it Does.
- Connection to concrete research: `docs/METHODS.md` Research question (GeoStyle and Knowledge Enhanced Neural Fashion Trend Forecasting).
- Justified model/data choices: `docs/METHODS.md` Features and models / Temporal evaluation.
- Metrics measure the forecasting goal: `src/metrics.py:score`; `docs/EVALUATION.md`.
- Relevant components and clean organization: README Repository table; current app, training, analysis, and tests.

Review your videos before claiming that they demonstrate motivation, component integration, design decisions, and the progression from problem through evaluation. Do not claim review or submission actions merely because this sheet exists.

## Do not claim

No SFT/LoRA adapter, custom deep-learning architecture, vision-network training/inference, published-paper result reproduction, causal event inference, calibrated uncertainty, production deployment, or custom chunking/embedding/reranking RAG is claimed. Existing clothing labels are reused. Qwen3 inference is distinct from the deterministic forecasting calculations.

## Remaining submission actions

Add the technical video URL, publish the cleaned project to the required public code repository, complete the official self-assessment/reflection, and submit the repository link plus DOCX on Gradescope. Creating the local repository does not publish or submit it.
