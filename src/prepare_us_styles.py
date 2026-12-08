# AI-assisted implementation; see ATTRIBUTION.md.
"""Audit dated US StreetStyle annotations."""
import hashlib
import json
from collections import Counter
from pathlib import Path
import urllib.request
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "https://csex57.github.io/f2019/clothing/raw_data/final_city_info.json"
SHA = "d429ba8c5c167e408af0e81020b9cb0c6e8e83c5daec12bafb2ea158188eb964"
CITIES = {"Los Angeles": "15", "New York City": "19"}


def main():
    path = (
        ROOT
        / "data/raw/style_expansion/us_candidate/streetstyle27k_city_annotations.json"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        with urllib.request.urlopen(SOURCE, timeout=45) as r:
            path.write_bytes(r.read())
    assert hashlib.sha256(path.read_bytes()).hexdigest() == SHA
    data = json.loads(path.read_text())
    assert sum(map(len, data.values())) == 27084
    definitions = json.loads(
        (ROOT / "data/processed/broad_styles/data_audit.json").read_text()
    )["definitions"]
    groups = list(dict.fromkeys(d["attribute"] for d in definitions))
    lookup = {}
    for d in definitions:
        lookup[(d["attribute"], d["category"].casefold())] = d["id"]
    counts = Counter()
    denominators = Counter()
    months = Counter()
    missing = Counter()
    city_month = Counter()
    ids = set()
    invalid = Counter()
    for city, expected in CITIES.items():
        for row in data[city]:
            assert len(row) == 25 and row[3] == expected
            assert row[0] not in ids
            ids.add(row[0])
            lat, lon = map(float, row[5:7])
            assert 24 < lat < 50 and -125 < lon < -65
            stamp = pd.Timestamp(row[2])
            month = stamp.strftime("%Y-%m-01")
            assert row[4] == f"{stamp.year}_{stamp.month}"
            months[month] += 1
            city_month[(city, month)] += 1
            for i, attribute in enumerate(groups):
                label = row[13 + i].strip()
                if not label:
                    missing[attribute] += 1
                    continue
                key = (attribute, label.casefold())
                if key not in lookup:
                    invalid[key] += 1
                    continue
                denominators[(month, attribute)] += 1
                counts[(month, lookup[key])] += 1
    assert not invalid, invalid
    observations = []
    for month in sorted(months):
        for d in definitions:
            n = denominators[(month, d["attribute"])]
            assert n > 0
            positive = counts[(month, d["id"])]
            observations.append(
                {
                    "month": month,
                    "style_id": d["id"],
                    "attribute": d["attribute"],
                    "category": d["category"],
                    "positive_instances": positive,
                    "person_instances": n,
                    "share_pct": 100 * positive / n,
                }
            )
    out = ROOT / "data/processed/us_styles"
    out.mkdir(exist_ok=True)
    pd.DataFrame(observations).to_csv(out / "observations.csv", index=False)
    macro = pd.read_csv(
        ROOT / "data/processed/macro_monthly.csv", parse_dates=["month"]
    ).set_index("month")
    selected = macro[
        ["unemployment_pct", "news_policy_uncertainty", "geopolitical_risk"]
    ].rename(columns={"news_policy_uncertainty": "us_policy_uncertainty"})
    selected.loc["2011-01-01":"2015-12-01"].to_csv(out / "macro.csv")
    audit = {
        "study_id": "us_styles",
        "collection": "StreetStyle-27K US city sample",
        "location": "US city sample",
        "cities": list(CITIES),
        "source": SOURCE,
        "original_research": "http://streetstyle.cs.cornell.edu/",
        "source_sha256": SHA,
        "source_rows": 27084,
        "n_person_instances": len(ids),
        "n_months": len(months),
        "first_month": min(months),
        "last_month": max(months),
        "definitions": definitions,
        "measurement": "Available outfit-attribute annotations in sampled person records. Annotation provenance follows StreetStyle-27K; the mirror was not independently relabeled.",
        "missing_by_attribute": dict(missing),
        "month_counts": dict(sorted(months.items())),
        "city_month_counts": [
            {"city": c, "month": m, "n": n} for (c, m), n in sorted(city_month.items())
        ],
        "context_names": {
            "unemployment_pct": "US unemployment",
            "us_policy_uncertainty": "US economic policy uncertainty",
            "geopolitical_risk": "Global geopolitical risk",
        },
        "validation_start": "2015-01-01",
        "validation_end": "2015-06-01",
        "test_start": "2015-07-01",
        "limits": [
            "1,807 records from two cities are not nationally representative",
            "Only 30 monthly bins; forecasts have limited validation and substantial sampling noise",
            "Missing labels excluded separately per attribute; denominators vary",
            "Original annotations accessed through a public academic visualization mirror",
            "No hair-volume or abstract aesthetic labels",
            "Revised macro observations and an assumed two-month lag are not historical publication vintages",
        ],
    }
    (out / "data_audit.json").write_text(json.dumps(audit, indent=2) + "\n")
    (out / "audit.json").write_text(json.dumps(audit, indent=2) + "\n")
    (out / "observations.json").write_text(
        pd.DataFrame(observations).to_json(orient="records") + "\n"
    )
    (out / "macro.json").write_text(
        selected.loc["2011-01-01":"2015-12-01"]
        .reset_index()
        .to_json(orient="records", date_format="iso")
        + "\n"
    )
    print(
        json.dumps(
            {
                k: audit[k]
                for k in [
                    "n_person_instances",
                    "n_months",
                    "first_month",
                    "last_month",
                    "missing_by_attribute",
                ]
            }
        )
    )


if __name__ == "__main__":
    main()
