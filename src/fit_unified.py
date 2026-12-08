# AI-assisted implementation; see ATTRIBUTION.md.
"""Retrain source-aware forecasts with shared historical evidence."""
import json
import hashlib
import platform
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits
from metrics import score
from prepare_unified import ROOT, OUT, build


def shared_matrix(catalog):
    rows = [r for c in catalog["cohorts"].values() for r in c["observations"]]
    return (
        pd.DataFrame(rows)
        .pivot(index="month", columns="style_id", values="share_pct")
        .rename_axis("month")
        .set_axis(pd.to_datetime(sorted(set(r["month"] for r in rows))), axis=0)
        .sort_index()
    )


def feature_rows(cohort, shared, horizon, feature_set):
    obs = pd.DataFrame(cohort["observations"])
    obs["month"] = pd.to_datetime(obs.month)
    values = obs.pivot(
        index="month", columns="style_id", values="share_pct"
    ).sort_index()
    macro = pd.DataFrame(cohort["macro"])
    macro["month"] = pd.to_datetime(macro.month)
    macro = macro.set_index("month")
    ids = list(values.columns)
    defs = {d["id"]: d for d in cohort["audit"]["definitions"]}
    rows = []
    for sid in ids:
        series = values[sid]
        idx = ids.index(sid)
        for i in range(11, len(values)):
            origin = values.index[i]
            target = origin + pd.DateOffset(months=horizon)
            past = series.iloc[: i + 1]
            x = [
                past.iloc[-1],
                past.iloc[-2],
                past.iloc[-3],
                past.iloc[-12],
                past.iloc[-1] - past.iloc[-2],
                past.iloc[-3:].mean(),
                past.iloc[-12:].mean(),
                past.iloc[-3:].std(),
                np.sin(2 * np.pi * origin.month / 12),
                np.cos(2 * np.pi * origin.month / 12),
            ]
            x += [float(j == idx) for j in range(len(ids))]
            lag = origin - pd.DateOffset(months=2)
            if feature_set != "history":
                # Exact observation dates; no forward/back fill across source endings.
                # Exclude this target itself; own lags are already above.
                external = shared.reindex([lag]).iloc[0].copy()
                external.loc[sid] = np.nan
                x += external.to_list() + external.notna().astype(float).to_list()
            if feature_set == "context":
                for column in macro:
                    v = macro[column].get(lag, np.nan)
                    prev = macro[column].get(lag - pd.DateOffset(months=3), np.nan)
                    x += [
                        z * float(j == idx)
                        for z in [v, v - prev]
                        for j in range(len(ids))
                    ]
            current = float(past.iloc[-1])
            actual = series.get(target, np.nan)
            rows.append(
                {
                    "style_id": sid,
                    "origin": origin,
                    "target": target,
                    "current": current,
                    "actual": actual,
                    "delta": actual - current,
                    "seasonal": series.get(target - pd.DateOffset(months=12), np.nan),
                    "weight": defs[sid]["weight"],
                    "x": x,
                    "latest_external_month": lag,
                }
            )
    return rows


def model(family, param):
    estimator = (
        Ridge(alpha=param)
        if family == "ridge"
        else HistGradientBoostingRegressor(
            max_iter=60,
            max_leaf_nodes=param,
            min_samples_leaf=20,
            l2_regularization=5,
            early_stopping=False,
            random_state=386,
        )
    )
    return make_pipeline(
        SimpleImputer(strategy="median", keep_empty_features=True),
        StandardScaler(),
        estimator,
    )


def fit_at(rows, origin, family, param):
    train = [r for r in rows if r["target"] <= origin and np.isfinite(r["actual"])]
    test = [r for r in rows if r["origin"] == origin]
    assert train and test
    pipe = model(family, param)
    weights = np.array([r["weight"] for r in train])
    weights /= weights.mean()
    pipe.fit(
        np.array([r["x"] for r in train]),
        np.array([r["delta"] for r in train]),
        **{pipe.steps[-1][0] + "__sample_weight": weights},
    )
    result = np.clip(
        pipe.predict(np.array([r["x"] for r in test]))
        + np.array([r["current"] for r in test]),
        0,
        100,
    )
    cutoff = max(r["target"] for r in train)
    return [
        {k: v for k, v in r.items() if k != "x"}
        | {"prediction": float(p), "max_training_target": cutoff}
        for r, p in zip(test, result)
    ], pipe


def fit_cohort(key, cohort, shared):
    out = OUT / key
    out.mkdir(exist_ok=True)
    bundles = ROOT / "models/unified" / key
    bundles.mkdir(parents=True, exist_ok=True)
    audit = cohort["audit"]
    last = pd.Timestamp(audit["last_month"])
    vs = pd.Timestamp(audit["validation_start"])
    ve = pd.Timestamp(audit["validation_end"])
    ts = pd.Timestamp(audit["test_start"])
    pred = []
    trials = []
    select = {}
    dimensions = {}
    for h in [1, 3]:
        select[str(h)] = {}
        for features in ["history", "cross_source", "context"]:
            rows = feature_rows(cohort, shared, h, features)
            dimensions[features] = len(rows[0]["x"])
            valid = sorted({r["origin"] for r in rows if vs <= r["target"] <= ve})
            # Tune at four evenly spaced origins; then evaluate selected settings
            # on every validation month. No test target chooses parameters.
            tune = valid[:: max(1, len(valid) // 4)][:4]
            for family, params in [("ridge", [10, 100]), ("boosted_tree", [7, 15])]:
                scores = []
                for param in params:
                    results = []
                    for origin in tune:
                        results += fit_at(rows, origin, family, param)[0]
                    m = score(results)
                    scores.append((m["MAE"], param))
                    trials.append(
                        {
                            "horizon": h,
                            "features": features,
                            "family": family,
                            "param": param,
                            "tuning_origins": [str(d.date()) for d in tune],
                            **m,
                        }
                    )
                _, param = min(scores)
                method = family + ":" + features
                valid_results = []
                for origin in valid:
                    valid_results += fit_at(rows, origin, family, param)[0]
                select[str(h)][method] = {
                    "param": param,
                    "validation_MAE": score(valid_results)["MAE"],
                }
                pred += [
                    r | {"horizon": h, "method": method, "block": "validation"}
                    for r in valid_results
                ]
                for origin in sorted(
                    {r["origin"] for r in rows if ts <= r["target"] <= last}
                ):
                    results, _ = fit_at(rows, origin, family, param)
                    pred += [
                        r | {"horizon": h, "method": method, "block": "test"}
                        for r in results
                    ]
                results, pipe = fit_at(rows, last, family, param)
                joblib.dump(
                    {
                        "pipeline": pipe,
                        "horizon": h,
                        "features": features,
                        "fit_through": str(last.date()),
                        "shared_ids": list(shared.columns),
                        "definitions": audit["definitions"],
                    },
                    bundles / f"h{h}_{family}_{features}.joblib",
                )
                pred += [
                    r | {"horizon": h, "method": method, "block": "future"}
                    for r in results
                ]
                print(key, h, method, flush=True)
            select[str(h)]["primary_" + features] = min(
                [f"ridge:{features}", f"boosted_tree:{features}"],
                key=lambda m: select[str(h)][m]["validation_MAE"],
            )
        for r in rows:
            block = (
                "validation"
                if vs <= r["target"] <= ve
                else (
                    "test"
                    if ts <= r["target"] <= last
                    else "future" if r["origin"] == last else None
                )
            )
            if block:
                for method, value in [
                    ("last_observation", r["current"]),
                    ("seasonal_naive", r["seasonal"]),
                ]:
                    pred.append(
                        {k: v for k, v in r.items() if k != "x"}
                        | {
                            "prediction": float(value),
                            "horizon": h,
                            "method": method,
                            "block": block,
                            "max_training_target": None,
                        }
                    )
        select[str(h)]["reference_baseline"] = min(
            ["last_observation", "seasonal_naive"],
            key=lambda m: score(
                [
                    r
                    for r in pred
                    if r["horizon"] == h
                    and r["block"] == "validation"
                    and r["method"] == m
                ]
            )["MAE"],
        )
    frame = pd.DataFrame(pred)
    frame.to_csv(out / "predictions.csv", index=False)
    pd.DataFrame(trials).to_csv(out / "validation_trials.csv", index=False)
    metrics = [
        {
            "horizon": int(h),
            "method": method,
            "block": block,
            **score(part.to_dict("records")),
        }
        for (h, method, block), part in frame[frame.block != "future"].groupby(
            ["horizon", "method", "block"]
        )
    ]
    pd.DataFrame(metrics).to_csv(out / "metrics.csv", index=False)
    evaluation = {
        "validation_targets": f"{vs:%Y-%m}–{ve:%Y-%m}",
        "test_targets": f"{ts:%Y-%m}–{last:%Y-%m}",
        "context_lag_months": 2,
        "feature_counts": dimensions,
        "selection": "Four validation tuning origins per candidate, then full-validation family selection; no test-based tuning",
        "target": "Future change in this source-specific measurement",
        "shared_features": f"{len(shared.columns)} source-aware signals at origin minus two months, excluding own target; missing source months remain unavailable with flags",
        "macro_features": list(
            pd.DataFrame(cohort["macro"]).drop(columns="month").columns
        ),
        "limitations": "Retrospective normalized Trends exports and revised macro data, not archived real-time inputs. No causal effect or calibrated interval. Independent category forecasts need not sum to 100.",
    }
    cohort_payload = {
        "audit": audit,
        "selections": select,
        "evaluation": evaluation,
        "metrics": metrics,
        "macro": cohort["macro"],
    }
    (out / "evaluation.json").write_text(json.dumps(evaluation, indent=2) + "\n")
    (bundles / "selection.json").write_text(json.dumps(select, indent=2) + "\n")
    return cohort_payload, json.loads(
        frame.to_json(orient="records", date_format="iso")
    )


def run():
    catalog = build()
    shared = shared_matrix(catalog)
    search_shared = shared_matrix({"cohorts": catalog["search_feature_cohorts"]})
    allpred = []
    cohort_payload = {}
    for key, cohort in catalog["cohorts"].items():
        result, predictions = fit_cohort(
            key, cohort, shared if key == "combined_outfits" else search_shared
        )
        cohort_payload[key] = result
        allpred.extend(predictions)
    obs = [r for c in catalog["cohorts"].values() for r in c["observations"]]
    payload = {
        "audit": {
            "study_id": "unified",
            "collection": "Fashion Forecaster integrated evidence",
            "location": "Search interest and combined photo sample",
            "definitions": catalog["definitions"],
            "first_month": catalog["first_month"],
            "last_month": catalog["last_month"],
            "n_months": len(shared),
            "n_person_instances": catalog["cohorts"]["combined_outfits"]["audit"][
                "n_person_instances"
            ],
        },
        "cohorts": cohort_payload,
        "observations": obs,
        "predictions": allpred,
        "sources": catalog["sources"],
    }
    (ROOT / "web/data/unified-styles.json").write_text(
        json.dumps(payload, allow_nan=False, separators=(",", ":")) + "\n"
    )
    (OUT / "run_manifest.json").write_text(
        json.dumps(
            {
                "signal_count": len(catalog["definitions"]),
                "observations": len(obs),
                "python": platform.python_version(),
                "input_sources": catalog["sources"],
                "payload_sha256": hashlib.sha256(
                    (ROOT / "web/data/unified-styles.json").read_bytes()
                ).hexdigest(),
            },
            indent=2,
        )
        + "\n"
    )
    from product_evidence import build as build_assessments

    build_assessments(ROOT)
    from relationship_evidence import build as build_relationships

    build_relationships(ROOT)
    print("Unified payload and forecast assessments complete", flush=True)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        run()
