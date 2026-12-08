# AI-assisted implementation; see ATTRIBUTION.md.
"""Validate three Ridge strengths without replacing the recorded demo models."""
import hashlib
import json

import pandas as pd
from threadpoolctl import threadpool_limits

from fit_unified import OUT, ROOT, feature_rows, fit_at, shared_matrix
from metrics import score

ALPHAS = (1, 10, 100)


def report():
    path = OUT / "supplementary/expanded_ridge_tuning.csv"
    if not path.exists():
        return ""
    trials = pd.read_csv(path)
    sample = trials[
        (trials.cohort == "us_directions")
        & (trials.horizon == 1)
        & (trials.features == "history")
    ]
    lines = [
        "## Expanded Ridge tuning",
        "",
        "A supplementary validation experiment compares alpha=1, 10, and 100 within Ridge, "
        "holding the data, feature set, horizon, preprocessing, sample weights, and four "
        "forecast origins fixed. It covers 4 groups × 2 horizons × 3 input sets = 24 "
        "comparisons, with 72 configuration results. Lowest validation MAE selects the "
        "winner within each comparison. Test outcomes are not scored or used for selection.",
        "",
        "Example: US fashion-direction searches, one-month horizon, history inputs. "
        "MAE is in search-index points.",
        "",
        "| Ridge alpha | Validation MAE | RMSE | Predictions | Lowest MAE |",
        "|---|---|---|---|---|",
    ]
    for row in sample.itertuples():
        lines.append(
            f"| {row.alpha} | {row.MAE:.6f} | {row.RMSE:.6f} | "
            f"{row.n_predictions} | {'Yes' if row.selected_in_experiment else 'No'} |"
        )
    lines += [
        "",
        "[All measured configurations](../data/processed/unified/supplementary/expanded_ridge_tuning.csv) "
        "and [per-target predictions](../data/processed/unified/supplementary/expanded_ridge_predictions.csv). "
        "Reproduce with `python src/tune_unified.py`. This experiment was added after earlier "
        "test inspection; it is not a new untouched evaluation. It does not replace the saved "
        "models, selections, or demo forecasts. A hash manifest verifies those artifacts remain unchanged.",
        "",
    ]
    return "\n".join(lines) + "\n"


def protected_hashes():
    paths = list((ROOT / "models/unified").rglob("*"))
    paths += list(OUT.glob("*/predictions.csv"))
    paths += list((ROOT / "web/data").glob("*.json"))
    return {
        str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(paths)
        if p.is_file()
    }


def compare(rows, validation_start, validation_end, alphas=ALPHAS):
    if len(set(alphas)) < 3:
        raise ValueError("Compare at least three distinct Ridge strengths")
    origins = sorted(
        {r["origin"] for r in rows if validation_start <= r["target"] <= validation_end}
    )
    origins = origins[:: max(1, len(origins) // 4)][:4]
    results, predictions = [], []
    expected = None
    for alpha in alphas:
        records = []
        for origin in origins:
            records += fit_at(rows, origin, "ridge", alpha)[0]
        keys = {(r["style_id"], r["origin"], r["target"]) for r in records}
        if expected is None:
            expected = keys
        assert keys == expected and len(keys) == len(records)
        assert all(validation_start <= r["target"] <= validation_end for r in records)
        assert all(r["max_training_target"] <= r["origin"] for r in records)
        results.append(
            {
                "family": "ridge",
                "alpha": alpha,
                "tuning_origins": json.dumps([str(d.date()) for d in origins]),
                **score(records),
            }
        )
        predictions.extend(dict(r, alpha=alpha) for r in records)
    best = min(results, key=lambda r: r["MAE"])["alpha"]
    return [
        dict(r, selected_in_experiment=r["alpha"] == best) for r in results
    ], predictions


def main():
    before = protected_hashes()
    catalog_path = OUT / "catalog.json"
    catalog = json.loads(catalog_path.read_text())
    photo_shared = shared_matrix(catalog)
    search_shared = shared_matrix({"cohorts": catalog["search_feature_cohorts"]})
    trials, predictions = [], []
    for key, cohort in catalog["cohorts"].items():
        audit = cohort["audit"]
        vs, ve = (
            pd.Timestamp(audit[k]) for k in ("validation_start", "validation_end")
        )
        assert ve < pd.Timestamp(audit["test_start"])
        shared = photo_shared if key == "combined_outfits" else search_shared
        for horizon in (1, 3):
            for features in ("history", "cross_source", "context"):
                rows = feature_rows(cohort, shared, horizon, features)
                scores, records = compare(rows, vs, ve)
                scope = {"cohort": key, "horizon": horizon, "features": features}
                trials.extend(dict(r, **scope) for r in scores)
                predictions.extend(dict(r, **scope) for r in records)
        print("Validated three Ridge strengths:", key, flush=True)
    assert protected_hashes() == before, "Saved application evidence changed"
    dest = OUT / "supplementary"
    pd.DataFrame(trials).to_csv(dest / "expanded_ridge_tuning.csv", index=False)
    pd.DataFrame(predictions).to_csv(
        dest / "expanded_ridge_predictions.csv", index=False
    )
    (dest / "expanded_ridge_manifest.json").write_text(
        json.dumps(
            {
                "command": "python src/tune_unified.py",
                "alphas": list(ALPHAS),
                "selection_metric": "validation MAE",
                "scope": "Four matching tuning origins per group, horizon, and feature set",
                "test_outcomes_used_for_scoring_or_selection": False,
                "deployment": "Supplementary validation experiment; saved demo models and selections unchanged",
                "catalog_sha256": hashlib.sha256(catalog_path.read_bytes()).hexdigest(),
                "protected_artifacts": before,
                "protected_artifacts_unchanged": True,
            },
            indent=2,
        )
        + "\n"
    )
    doc = ROOT / "docs/EVALUATION.md"
    text = doc.read_text()
    start, end = "## Expanded Ridge tuning\n", "## Failure analysis\n"
    if start in text:
        text = text[: text.index(start)] + text[text.index(end) :]
    doc.write_text(text.replace(end, report() + end, 1))


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main()
