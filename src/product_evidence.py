# AI-assisted implementation; see ATTRIBUTION.md.
"""One source of forecast assessment for UI and chat, without selecting on test."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def assessment(data, style_id, horizon, approach):
    definition = next(d for d in data["audit"]["definitions"] if d["id"] == style_id)
    cohort = data["cohorts"][definition["cohort"]]
    selection = cohort["selections"][str(horizon)]
    method, baseline = selection["primary_" + approach], selection["reference_baseline"]
    rows = [
        r
        for r in data["predictions"]
        if r["style_id"] == style_id and r["horizon"] == horizon
    ]
    held = {
        r["target"]: r for r in rows if r["block"] == "test" and r["method"] == method
    }
    reference = {
        r["target"]: r for r in rows if r["block"] == "test" and r["method"] == baseline
    }
    if not held or set(held) != set(reference):
        raise ValueError("Unmatched test targets")
    for target, row in held.items():
        if row["actual"] != reference[target]["actual"]:
            raise ValueError("Mismatched outcomes")
    mae = sum(abs(r["prediction"] - r["actual"]) for r in held.values()) / len(held)
    baseline_mae = sum(
        abs(r["prediction"] - r["actual"]) for r in reference.values()
    ) / len(reference)
    forecast = next(r for r in rows if r["block"] == "future" and r["method"] == method)
    baseline_forecast = next(
        r for r in rows if r["block"] == "future" and r["method"] == baseline
    )
    audit = cohort["audit"]
    change = forecast["prediction"] - forecast["current"]
    flags = []
    if definition.get("zero_fraction", 0) > 0.5:
        flags.append(
            "Most recorded search observations are zero; low-volume searches are a weak signal."
        )
    if audit["n_months"] < 48:
        flags.append(
            "Short observed history and a small historical test window limit this assessment."
        )
    if definition["measurement"] != "search":
        flags.append(
            "Outfit measurements describe the sampled, labeled records, not national adoption."
        )
    if mae >= baseline_mae:
        flags.append(
            "The selected learned model did not outperform its validation-chosen simple reference on this signal’s held-out dates."
        )
    if abs(change) <= mae:
        flags.append(
            "The projected change is no larger than this model’s historical mean absolute error; its direction deserves caution. This is not a confidence interval."
        )
    return {
        "style_id": style_id,
        "horizon": horizon,
        "approach": approach,
        "method": method,
        "reference_baseline": baseline,
        "cohort": definition["cohort"],
        "category": definition["category"],
        "measurement": definition["measurement"],
        "location": definition["location"],
        "unit": (
            "index points"
            if definition["measurement"] == "search"
            else "percentage points"
        ),
        "cutoff": audit["last_month"][:7],
        "target": forecast["target"][:7],
        "current": forecast["current"],
        "prediction": forecast["prediction"],
        "change": change,
        "baseline_prediction": baseline_forecast["prediction"],
        "test_MAE": mae,
        "baseline_MAE": baseline_mae,
        "beats_reference": mae < baseline_mae,
        "test_months": len(held),
        "test_period": cohort["evaluation"]["test_targets"],
        "change_smaller_than_MAE": abs(change) <= mae,
        "flags": flags,
        "unscored": True,
    }


def build(root=ROOT):
    path = root / "web/data/unified-styles.json"
    data = json.loads(path.read_text())
    # Index once: avoid rescanning the full prediction collection for 618 records.
    by_style = {}
    for row in data["predictions"]:
        by_style.setdefault(row["style_id"], []).append(row)
    records = []
    for definition in data["audit"]["definitions"]:
        subset = data | {"predictions": by_style[definition["id"]]}
        for h in [1, 3]:
            for approach in ["history", "cross_source", "context"]:
                records.append(assessment(subset, definition["id"], h, approach))
    result = {
        "payload_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "records": records,
        "scope": "Signal-specific matched held-out assessment; diagnostic only; no test-driven model reselection; MAE is not an interval.",
    }
    (root / "web/data/forecast-assessments.json").write_text(
        json.dumps(result, indent=2) + "\n"
    )
    return result


if __name__ == "__main__":
    print("Built", len(build()["records"]), "matched forecast assessments.")


def source_record(record):
    """Exact assessment evidence for both generated and calculated explanations."""
    a = record
    text = (
        f'{a["category"]}, {a["location"]}. From {a["cutoff"]}, {a["horizon"]}-month unscored projection for {a["target"]}: '
        f'latest {a["current"]:.4f}, projected {a["prediction"]:.4f}, change {a["change"]:.4f} {a["unit"]}. '
        f'Selected model {a["method"]}; this signal test MAE {a["test_MAE"]:.4f} versus validation-chosen {a["reference_baseline"]} reference MAE {a["baseline_MAE"]:.4f} {a["unit"]}, '
        f'on the same {a["test_months"]} target months ({a["test_period"]}). '
        + (
            "Lower historical error than the reference; this does not guarantee future accuracy. "
            if a["beats_reference"]
            else "Did not beat the simple reference on these held-out dates. "
        )
        + " ".join(a["flags"])
        + " Historical MAE is not a calibrated uncertainty interval or probability."
    )
    return {
        "id": f'unified-{a["style_id"]}-{a["horizon"]}-{a["approach"]}-assessment',
        "title": a["category"] + ": forecast assessment",
        "text": text,
        "path": "web/data/forecast-assessments.json",
        "kind": "assessment",
        "style_id": a["style_id"],
        "horizon": a["horizon"],
        "approach": a["approach"],
        "cohort": a["cohort"],
        "year": None,
        "block": "test",
        "model_id": a["method"],
        "start_line": None,
        "end_line": None,
    }
