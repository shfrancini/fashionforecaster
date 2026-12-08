# AI-assisted implementation; see ATTRIBUTION.md.
"""Supplementary analysis of the integrated study; never retune primary models."""
import hashlib
import json
import platform
import time
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from threadpoolctl import threadpool_limits
from fit_unified import ROOT, OUT, shared_matrix, feature_rows, fit_at
from metrics import score
from tune_unified import report as tuning_report

DEST = OUT / "supplementary"


def fingerprints():
    paths = list((ROOT / "models/unified").rglob("*.joblib"))
    paths += list(OUT.glob("*/predictions.csv"))
    paths += [ROOT / "web/data/unified-styles.json"]
    return {
        str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in paths
    }


def main():
    DEST.mkdir(exist_ok=True)
    before = fingerprints()
    catalog = json.loads((OUT / "catalog.json").read_text())
    shared = shared_matrix(catalog)
    search_shared = shared_matrix({"cohorts": catalog["search_feature_cohorts"]})
    payload = json.loads((ROOT / "web/data/unified-styles.json").read_text())
    partitions, failures, timings, comparisons, splits = [], [], [], [], []
    plots = []
    for key, cohort in catalog["cohorts"].items():
        audit = cohort["audit"]
        frame = pd.read_csv(OUT / key / "predictions.csv")
        vs, ts, last = [
            pd.Timestamp(audit[k])
            for k in ["validation_start", "test_start", "last_month"]
        ]
        months = pd.date_range(audit["first_month"], audit["last_month"], freq="MS")
        counts = [
            sum(months < vs),
            sum((months >= vs) & (months < ts)),
            sum(months >= ts),
        ]
        splits.append(
            {
                "cohort": key,
                "initial_history_months": counts[0],
                "validation_months": counts[1],
                "test_months": counts[2],
                "ratios": "/".join(f"{100*n/len(months):.1f}%" for n in counts),
                "validation_start": str(vs.date()),
                "test_start": str(ts.date()),
            }
        )
        for h in [1, 3]:
            method = payload["cohorts"][key]["selections"][str(h)]["primary_context"]
            part = frame[
                (frame.block == "test")
                & (frame.horizon == h)
                & (frame.method == method)
            ].copy()
            part["abs_error"] = abs(part.prediction - part.actual)
            part["abs_change"] = abs(part.actual - part.current)
            # Threshold fixed using pre-validation monthly movements, not test errors.
            obs = pd.DataFrame(cohort["observations"])
            prior = obs[obs.month < audit["validation_start"]].sort_values(
                ["style_id", "month"]
            )
            changes = prior.groupby("style_id").share_pct.diff().abs().dropna()
            threshold = float(changes.quantile(0.9))
            part["large_change"] = part.abs_change > threshold
            for label, group in [
                ("all", part),
                ("large_change", part[part.large_change]),
                ("other", part[~part.large_change]),
            ]:
                partitions.append(
                    {
                        "cohort": key,
                        "horizon": h,
                        "method": method,
                        "partition": label,
                        "threshold": threshold,
                        "n": len(group),
                        "MAE": float(group.abs_error.mean()) if len(group) else None,
                    }
                )
            failures += (
                part.nlargest(5, "abs_error").assign(cohort=key).to_dict("records")
            )
            for m, group in frame[
                (frame.block == "test") & (frame.horizon == h)
            ].groupby("method"):
                assert set(zip(group.style_id, group.target)) == set(
                    zip(part.style_id, part.target)
                )
                comparisons.append(
                    {
                        "cohort": key,
                        "horizon": h,
                        "method": m,
                        **score(group.to_dict("records")),
                    }
                )
            bundle = joblib.load(
                ROOT
                / "models/unified"
                / key
                / f'h{h}_{method.replace(":", "_")}.joblib'
            )
            rows = feature_rows(
                cohort,
                shared if key == "combined_outfits" else search_shared,
                h,
                "context",
            )
            row = next(r for r in rows if r["origin"] == last)
            x = np.array([row["x"]])
            for _ in range(5):
                bundle["pipeline"].predict(x)
            elapsed = []
            for _ in range(50):
                start = time.perf_counter()
                bundle["pipeline"].predict(x)
                elapsed.append((time.perf_counter() - start) * 1000)
            timings.append(
                {
                    "cohort": key,
                    "horizon": h,
                    "method": method,
                    "batch_size": 1,
                    "warmups": 5,
                    "repeats": 50,
                    "median_ms": float(np.median(elapsed)),
                    "p95_ms": float(np.percentile(elapsed, 95)),
                }
            )
            if key == "us_directions" and h == 1:
                plots.append(part)
        print("Analyzed", key, flush=True)

    # Two independent methodological switches, full factorial, fixed Ridge alpha.
    # Cross-source fashion evidence stays present in every cell. Validation only;
    # these diagnostic variants never alter the previously selected primary models.
    cohort = catalog["cohorts"]["us_directions"]
    audit = cohort["audit"]
    ablation = []
    for h in [1, 3]:
        for macro in [False, True]:
            base = feature_rows(
                cohort, search_shared, h, "context" if macro else "cross_source"
            )
            origins = sorted(
                {
                    r["origin"]
                    for r in base
                    if audit["validation_start"]
                    <= str(r["target"].date())
                    <= audit["validation_end"]
                }
            )
            for calendar in [False, True]:
                rows = [
                    r | {"x": r["x"][:] if calendar else r["x"][:8] + r["x"][10:]}
                    for r in base
                ]
                predictions = []
                for origin in origins:
                    predictions += fit_at(rows, origin, "ridge", 100)[0]
                ablation.append(
                    {
                        "horizon": h,
                        "macro": macro,
                        "calendar": calendar,
                        "alpha": 100,
                        "origins": len(origins),
                        "feature_count": len(rows[0]["x"]),
                        **score(predictions),
                    }
                )
                print("Ablation", h, macro, calendar, flush=True)
    for name, rows in [
        ("error_partitions", partitions),
        ("largest_errors", failures),
        ("inference_benchmark", timings),
        ("matched_comparisons", comparisons),
        ("splits", splits),
        ("calendar_macro_ablation", ablation),
    ]:
        pd.DataFrame(rows).to_csv(DEST / (name + ".csv"), index=False)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    part = plots[0]
    axes[0].scatter(part.abs_change, part.abs_error, s=14, alpha=0.55, color="#233b5d")
    axes[0].set(
        xlabel="Absolute observed change (index points)",
        ylabel="Absolute prediction error (index points)",
        title="US directions: 1-month held-out failures",
    )
    for h in [1, 3]:
        cells = [a for a in ablation if a["horizon"] == h]
        axes[1].plot(
            range(4), [a["MAE"] for a in cells], marker="o", label=f"{h}-month"
        )
    axes[1].set_xticks(range(4), ["Neither", "Calendar", "Macro", "Both"])
    axes[1].set(
        ylabel="Validation MAE (index points)",
        title="Fixed Ridge / shared fashion held constant",
    )
    axes[1].legend()
    fig.tight_layout()
    (ROOT / "docs/figures").mkdir(parents=True, exist_ok=True)
    fig.savefig(ROOT / "docs/figures/current_error_ablation.svg")
    plt.close(fig)
    after = fingerprints()
    assert before == after, "Primary artifacts unexpectedly changed"
    manifest = {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "threads": 1,
        "preserved_artifacts": before,
        "primary_artifacts_unchanged": True,
        "ablation_scope": "US direction searches, validation only; fixed alpha=100; exploratory after earlier test inspection, not new untouched evidence",
        "timing_scope": "Warm pipeline.predict only; input features already constructed; no server/retrieval/LLM; CPU; five warmups and 50 repetitions",
    }
    (DEST / "analysis_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")

    def table(rows, columns):
        lines = [
            "| " + " | ".join(label for _, label in columns) + " |",
            "|" + "---|" * len(columns),
        ]
        for row in rows:
            cells = [
                f"{row[key]:.3f}" if isinstance(row[key], float) else str(row[key])
                for key, _ in columns
            ]
            lines.append("| " + " | ".join(cells) + " |")
        return "\n".join(lines)

    summary = []
    for key, cohort in payload["cohorts"].items():
        for horizon in [1, 3]:
            chosen = cohort["selections"][str(horizon)]
            primary = next(
                row
                for row in comparisons
                if row["cohort"] == key
                and row["horizon"] == horizon
                and row["method"] == chosen["primary_context"]
            )
            reference = next(
                row
                for row in comparisons
                if row["cohort"] == key
                and row["horizon"] == horizon
                and row["method"] == chosen["reference_baseline"]
            )
            summary.append(
                {
                    "cohort": key,
                    "horizon": horizon,
                    "method": primary["method"],
                    "MAE": primary["MAE"],
                    "reference": reference["MAE"],
                    "RMSE": primary["RMSE"],
                    "direction": 100 * primary["direction_accuracy"],
                }
            )
    large = next(
        row
        for row in partitions
        if row["cohort"] == "us_directions"
        and row["horizon"] == 1
        and row["partition"] == "large_change"
    )
    other = next(
        row
        for row in partitions
        if row["cohort"] == "us_directions"
        and row["horizon"] == 1
        and row["partition"] == "other"
    )
    failure = max(
        (
            row
            for row in failures
            if row["cohort"] == "us_directions" and row["horizon"] == 1
        ),
        key=lambda row: row["abs_error"],
    )
    report = "# Evaluation\n\n## Chronological splits\n\n"
    report += "Each source has an initial history, a validation period for model selection, and later test targets. Expanding fits use only labels observed by their origin. Counts below precede feature warm-up and horizon eligibility.\n\n"
    report += table(
        splits,
        [
            ("cohort", "Group"),
            ("initial_history_months", "Initial months"),
            ("validation_months", "Validation months"),
            ("test_months", "Test months"),
            ("validation_start", "Validation starts"),
            ("test_start", "Test starts"),
        ],
    )
    report += "\n\n## Held-out forecast results\n\nSelected world-context models versus the validation-selected simple reference, over matching test dates. Search-group errors are index points; photo-group errors are percentage points. Direction is the percentage of correct rising/falling/flat predictions. These are cohort-weighted scores, distinct from per-style MAE in the app.\n\n"
    report += table(
        summary,
        [
            ("cohort", "Group"),
            ("horizon", "Months ahead"),
            ("method", "Model"),
            ("MAE", "MAE"),
            ("reference", "Reference MAE"),
            ("RMSE", "RMSE"),
            ("direction", "Direction %"),
        ],
    )
    report += "\n\nAll eight methods and matching target counts: [matched comparisons](../data/processed/unified/supplementary/matched_comparisons.csv). Tuning candidates and validation errors: `data/processed/unified/<group>/validation_trials.csv`. Two Ridge strengths and two tree sizes use the same four tuning origins; full validation chooses the family.\n\n"
    report += tuning_report() + "## Failure analysis\n\n"
    report += f"For US-direction one-month forecasts, large observed changes have MAE {large['MAE']:.3f} over {large['n']} predictions, versus {other['MAE']:.3f} over {other['n']} other predictions. The threshold is the 90th percentile of pre-validation monthly changes. Lagged inputs have difficulty anticipating abrupt reversals.\n\n"
    report += f"The largest one-month US-direction miss is {failure['style_id']} in {failure['target'][:7]}: current {failure['current']:.1f}, prediction {failure['prediction']:.2f}, actual {failure['actual']:.1f}, absolute error {failure['abs_error']:.2f}. It predicted the wrong direction. This does not identify a cause for the movement.\n\n"
    report += "Every group and horizon: [error partitions](../data/processed/unified/supplementary/error_partitions.csv) and [largest errors](../data/processed/unified/supplementary/largest_errors.csv). These residual summaries are unweighted per prediction.\n\n## Controlled ablation\n\nCalendar features and world indicators are switched independently in a 2×2 design. Ridge alpha=100, shared-fashion inputs, preprocessing, target dates, and expanding fits remain fixed. Results use all US-direction validation targets. This is an exploratory diagnostic, not an additional untouched test or a basis for replacing selected models.\n\n"
    report += table(
        ablation,
        [
            ("horizon", "Months ahead"),
            ("calendar", "Calendar"),
            ("macro", "World indicators"),
            ("MAE", "MAE"),
            ("RMSE", "RMSE"),
            ("n_predictions", "Predictions"),
        ],
    )
    report += "\n\nBoth additions increase MAE in this diagnostic. Context does not consistently help across styles or horizons.\n\n![Forecast failures and controlled ablation](figures/current_error_ablation.svg)\n\n## Inference efficiency\n\n"
    report += table(
        timings,
        [
            ("cohort", "Group"),
            ("horizon", "Months ahead"),
            ("median_ms", "Median ms"),
            ("p95_ms", "p95 ms"),
        ],
    )
    report += f"\n\nOne prepared row, five warmups, fifty timed predictions, one CPU thread. This measures forecasting-pipeline inference, excluding feature creation, HTTP, retrieval, and language generation. The [manifest](../data/processed/unified/supplementary/analysis_manifest.json) records the machine and unchanged hashes for {len(list((ROOT / 'models/unified').rglob('*.joblib')))} fitted pipelines, predictions, and the app payload.\n\n## Interpretation\n\nModels can lose to simple references. Retrospective Trends normalization, revised economic data, and photo sampling limit generalization. Historical error is not a calibrated uncertainty interval. See [methods](METHODS.md) for source coverage and feature construction.\n"
    (ROOT / "docs/EVALUATION.md").write_text(report)
    print("Saved evaluation; forecasting artifacts unchanged.", flush=True)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main()
