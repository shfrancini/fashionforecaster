# AI-assisted implementation; see ATTRIBUTION.md.
"""Build one source-aware signal catalog."""
import hashlib
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/processed/unified"
RAW = ROOT / "data/raw/unified"


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    cohorts = {}
    observations = []
    definitions = []
    sources = []
    for name in ["mtsdrury", "cdube89128"]:
        for source in json.loads((RAW / (name + "_sources.json")).read_text()):
            p = RAW / Path(source["file"]).name
            sources.append(
                source
                | {
                    "file": str(p.relative_to(ROOT)),
                    "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                    "verification": "Publisher export and documented query settings; collection not independently repeated.",
                }
            )
    macro = pd.read_csv(
        ROOT / "data/processed/macro_monthly.csv", parse_dates=["month"]
    ).set_index("month")
    usmacro = macro[
        [
            "unemployment_pct",
            "inflation_yoy_pct",
            "news_policy_uncertainty",
            "trade_policy_uncertainty",
            "geopolitical_risk",
        ]
    ].rename(columns={"news_policy_uncertainty": "us_policy_uncertainty"})
    context_names = {
        "unemployment_pct": "US unemployment",
        "inflation_yoy_pct": "US inflation",
        "us_policy_uncertainty": "US economic policy uncertainty",
        "trade_policy_uncertainty": "US trade policy uncertainty",
        "geopolitical_risk": "Global geopolitical risk",
    }

    def search_cohort(key, title, items, validation_start, validation_end, test_start):
        rows = []
        defs = []
        for term, attribute, frame in items:
            identity = key + ":" + term.replace(" ", "_")
            raw = frame["value"].astype(str)
            censored = raw.eq("<1")
            values = pd.to_numeric(raw.mask(censored, "0.5"), errors="raise")
            dates = (
                pd.to_datetime(frame["month"], utc=True)
                .dt.tz_convert(None)
                .dt.to_period("M")
                .dt.to_timestamp()
            )
            assert dates.is_unique and values.between(0, 100).all()
            assert list(dates) == list(
                pd.date_range(dates.min(), dates.max(), freq="MS")
            )
            d = {
                "id": identity,
                "attribute": attribute,
                "category": term.title(),
                "weight": 1 / len(items),
                "cohort": key,
                "unit": "index points",
                "measurement": "search",
                "location": "United States",
                "zero_fraction": float((values == 0).mean()),
                "censored_fraction": float(censored.mean()),
            }
            defs.append(d)
            rows += [
                {
                    "month": m.strftime("%Y-%m-%d"),
                    "style_id": identity,
                    "attribute": attribute,
                    "category": d["category"],
                    "share_pct": float(v),
                    "positive_instances": None,
                    "person_instances": None,
                }
                for m, v in zip(dates, values)
            ]
        audit = {
            "study_id": key,
            "collection": title,
            "location": "United States",
            "n_person_instances": None,
            "n_months": len(set(r["month"] for r in rows)),
            "first_month": min(r["month"] for r in rows),
            "last_month": max(r["month"] for r in rows),
            "definitions": defs,
            "measurement": "Google Trends relative search index, not outfit prevalence, absolute volume or sales. Independently exported requests have different scaling.",
            "context_names": context_names,
            "validation_start": validation_start,
            "validation_end": validation_end,
            "test_start": test_start,
            "original_research": "https://trends.google.com/trends/",
            "limits": [
                "Final export month excluded conservatively for downloaded exports; user export excludes current/incomplete December 2026.",
                "Historical exports normalized over their full collection windows; retrospective validation, not archived real-time Trends vintages.",
                "Reported <1 values represented by 0.5; censored fractions retained. Zeros can reflect insufficient search volume.",
                "Source exports are attributed public academic/project mirrors; collection not independently repeated.",
            ],
        }
        cohorts[key] = {
            "audit": audit,
            "observations": rows,
            "macro": json.loads(
                usmacro.reset_index().to_json(orient="records", date_format="iso")
            ),
        }
        definitions.extend(defs)
        observations.extend(rows)

    items = []
    for p in sorted(RAW.glob("*.csv")):
        if p.name.startswith("trend_data"):
            continue
        frame = pd.read_csv(p, skiprows=2).iloc[:-1].copy()
        assert "(United States)" in frame.columns[1]
        items.append(
            (
                p.stem.replace("_", " "),
                "fashion_directions",
                frame.rename(
                    columns={frame.columns[0]: "month", frame.columns[1]: "value"}
                ),
            )
        )
    search_cohort(
        "us_directions",
        "US fashion direction searches",
        items,
        "2018-01-01",
        "2020-12-01",
        "2021-01-01",
    )
    skirts = pd.read_csv(RAW / "trend_data_with_clothing_2004.csv")
    skirts = skirts[skirts.date < "2025-01-01"]
    search_cohort(
        "us_hemlines",
        "US hemline and clothing searches",
        [
            (
                term,
                "hemlines" if term != "clothing" else "apparel_search",
                part.rename(columns={"date": "month", "hits": "value"}),
            )
            for term, part in skirts.groupby("keyword")
        ],
        "2017-01-01",
        "2019-12-01",
        "2020-01-01",
    )
    skinny = pd.read_csv(
        ROOT / "data/raw/google_trends/skinny_jeans_us_google_trends.csv", skiprows=2
    )
    skinny = skinny[skinny.iloc[:, 0] < "2026-12"]
    search_cohort(
        "us_denim",
        "US skinny-jeans searches",
        [
            (
                "skinny jeans",
                "denim",
                skinny.rename(
                    columns={skinny.columns[0]: "month", skinny.columns[1]: "value"}
                ),
            )
        ],
        "2018-01-01",
        "2020-12-01",
        "2021-01-01",
    )
    sources.append(
        {
            "file": "data/raw/google_trends/skinny_jeans_us_google_trends.csv",
            "sha256": hashlib.sha256(
                (
                    ROOT / "data/raw/google_trends/skinny_jeans_us_google_trends.csv"
                ).read_bytes()
            ).hexdigest(),
            "verification": "User-supplied US Google Trends export; collection process not independently verified.",
        }
    )
    for key, folder in [
        ("us_outfits", "us_styles"),
        ("barcelona_outfits", "broad_styles"),
    ]:
        source_dir = ROOT / "data/processed" / folder
        data = {
            name: json.loads((source_dir / (name + ".json")).read_text())
            for name in ["audit", "macro", "observations"]
        }
        audit = data["audit"]
        olddefs = audit["definitions"]
        defs = []
        mapping = {d["id"]: key + ":" + d["id"] for d in olddefs}
        for d in olddefs:
            defs.append(
                d
                | {
                    "id": mapping[d["id"]],
                    "cohort": key,
                    "unit": "percentage points",
                    "measurement": "outfit",
                    "location": (
                        "US city sample"
                        if key == "us_outfits"
                        else "Barcelona reference"
                    ),
                }
            )
        rows = [r | {"style_id": mapping[r["style_id"]]} for r in data["observations"]]
        audit = audit | {
            "measurement": audit.get(
                "measurement",
                "Source-model outfit attribute labels in sampled Barcelona photographs; not population prevalence.",
            ),
            "study_id": key,
            "definitions": defs,
            "validation_start": audit.get("validation_start", "2016-01-01"),
            "validation_end": audit.get("validation_end", "2016-12-01"),
            "test_start": audit.get("test_start", "2017-01-01"),
        }
        cohorts[key] = {"audit": audit, "observations": rows, "macro": data["macro"]}
        definitions.extend(defs)
        observations.extend(rows)
        sources.append(
            {
                "file": f"data/processed/{folder}/observations.csv",
                "sha256": hashlib.sha256(
                    (ROOT / f"data/processed/{folder}/observations.csv").read_bytes()
                ).hexdigest(),
                "verification": audit["collection"],
                "source": audit.get("source"),
            }
        )
    snapshot_paths = [ROOT / "data/processed/macro_monthly.csv"]
    snapshot_paths += [
        ROOT / "data/processed" / folder / (name + ".json")
        for folder in ["us_styles", "broad_styles"]
        for name in ["audit", "macro", "observations"]
    ]
    for path in snapshot_paths:
        sources.append(
            {
                "file": str(path.relative_to(ROOT)),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "verification": "Included aggregate input snapshot used by the forecasting pipeline.",
            }
        )
    from combine_photos import pooled_cohort

    photo_inputs = {"cohorts": cohorts, "observations": observations}
    combined = pooled_cohort(photo_inputs)
    search_features = {key: cohort for key, cohort in cohorts.items()}
    cohorts = {
        key: cohort
        for key, cohort in cohorts.items()
        if key not in ["us_outfits", "barcelona_outfits"]
    }
    cohorts["combined_outfits"] = combined
    observations = [
        row for cohort in cohorts.values() for row in cohort["observations"]
    ]
    definitions = [
        d for cohort in cohorts.values() for d in cohort["audit"]["definitions"]
    ]
    index = {
        "search_feature_cohorts": search_features,
        "cohorts": cohorts,
        "definitions": definitions,
        "sources": sources,
        "observation_rows": len(observations),
        "signal_count": len(definitions),
        "first_month": min(r["month"] for r in observations),
        "last_month": max(r["month"] for r in observations),
    }
    (OUT / "catalog.json").write_text(json.dumps(index, indent=2) + "\n")
    pd.DataFrame(observations).to_csv(OUT / "observations.csv", index=False)
    print(
        json.dumps(
            {
                k: index[k]
                for k in [
                    "signal_count",
                    "observation_rows",
                    "first_month",
                    "last_month",
                ]
            }
        )
    )
    return index


if __name__ == "__main__":
    build()
