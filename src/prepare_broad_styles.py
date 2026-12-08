# AI-assisted implementation; see ATTRIBUTION.md.
"""Import precomputed, dated outfit attributes."""
import hashlib
import json
import pickle
import urllib.request
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
GEO_URL = "https://geostyle.cs.cornell.edu/static/data/barcaflickr_metadata.pkl"
GEO_SHA = "3e10a2dcbbff6601f2c8e2724f2c483844a93f90d73bdbfc1382cc61de4ea0f1"
URLS = {
    "spain_unemployment.csv": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=LRHUTTTTESM156S",
    "global_epu.xlsx": "https://www.policyuncertainty.com/media/Global_Policy_Uncertainty_Data.xlsx",
}


class ArrayOnly(pickle.Unpickler):
    def find_class(self, module, name):
        allowed = {
            ("numpy.core.multiarray", "_reconstruct"): np._core.multiarray._reconstruct,
            ("numpy", "ndarray"): np.ndarray,
            ("numpy", "dtype"): np.dtype,
        }
        if (module, name) not in allowed:
            raise pickle.UnpicklingError("Unexpected source object")
        return allowed[(module, name)]


def fetch(path, url):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        with urllib.request.urlopen(url, timeout=45) as response:
            payload = response.read()
        path.write_bytes(payload)
    return path


def main():
    raw = ROOT / "data/raw/style_expansion"
    source = fetch(raw / "geostyle/barcaflickr_metadata.pkl", GEO_URL)
    assert hashlib.sha256(source.read_bytes()).hexdigest() == GEO_SHA
    with source.open("rb") as stream:
        data = ArrayOnly(stream).load()
    assert set(data["classifications"]) == {"Barcelona"}
    totals, counts, weeks = {}, {}, []
    definitions = []
    for i, attribute in enumerate(data["attributes"]):
        for j, category in enumerate(data["categories"][i]):
            definitions.append(
                {
                    "id": f"{attribute}:{j}",
                    "attribute": attribute,
                    "category": category,
                    "label": attribute.replace("_", " ").capitalize()
                    + " · "
                    + category,
                    "attribute_index": i,
                    "category_index": j,
                    "weight": 1
                    / (len(data["attributes"]) * len(data["categories"][i])),
                }
            )
    for key, array in sorted(data["classifications"]["Barcelona"].items()):
        year, week = map(int, key.split("_"))
        # Source supplies week keys, not original timestamps. This mapping is an
        # explicit ISO-week assumption; monthly grouping uses the midpoint.
        midpoint = date.fromisocalendar(year, week, 1) + timedelta(days=3)
        month = str(midpoint.replace(day=1))
        assert array.ndim == 2 and array.shape[1] == len(data["attributes"])
        totals[month] = totals.get(month, 0) + len(array)
        weeks.append(
            {
                "source_week": key,
                "assumed_midpoint": str(midpoint),
                "month": month,
                "n": len(array),
            }
        )
        for item in definitions:
            i, j = item["attribute_index"], item["category_index"]
            assert np.all(
                (array[:, i] >= 0) & (array[:, i] < len(data["categories"][i]))
            )
            counts[(month, item["id"])] = counts.get((month, item["id"]), 0) + int(
                np.sum(array[:, i] == j)
            )
    observations = [
        {
            "month": month,
            "style_id": item["id"],
            "attribute": item["attribute"],
            "category": item["category"],
            "positive_instances": counts[(month, item["id"])],
            "person_instances": n,
            "share_pct": 100 * counts[(month, item["id"])] / n,
        }
        for month, n in sorted(totals.items())
        for item in definitions
    ]
    out = ROOT / "data/processed/broad_styles"
    out.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(observations).to_csv(out / "observations.csv", index=False)
    unemployment = pd.read_csv(
        fetch(raw / "context/spain_unemployment.csv", URLS["spain_unemployment.csv"]),
        na_values=["."],
    )
    unemployment.columns = ["month", "spain_unemployment"]
    unemployment["month"] = pd.to_datetime(unemployment["month"])
    epu = pd.read_excel(fetch(raw / "context/global_epu.xlsx", URLS["global_epu.xlsx"]))
    epu = epu[pd.to_numeric(epu["Year"], errors="coerce").notna()].copy()
    for column in ["Year", "Month", "GEPU_current"]:
        epu[column] = pd.to_numeric(epu[column], errors="raise")
    epu["month"] = pd.to_datetime(dict(year=epu.Year, month=epu.Month, day=1))
    epu = epu.rename(columns={"GEPU_current": "global_policy_uncertainty"})
    gpr = pd.read_excel(ROOT / "data/raw/data_gpr_export.xls")
    gpr = gpr.rename(columns={"GPR": "geopolitical_risk"})
    gpr["month"] = pd.to_datetime(gpr["month"])
    macro = (
        unemployment.set_index("month")
        .join(epu.set_index("month")[["global_policy_uncertainty"]], how="outer")
        .join(gpr.set_index("month")[["geopolitical_risk"]], how="outer")
        .sort_index()
    )
    macro = macro.loc["2011-01-01":"2018-05-01"]
    macro.index.name = "month"
    macro.to_csv(out / "macro.csv")
    config = {
        "collection": "GeoStyle Barcelona Flickr",
        "source": GEO_URL,
        "source_sha256": GEO_SHA,
        "license": "CC BY 4.0 per authors' project page",
        "n_person_instances": sum(totals.values()),
        "n_weeks": len(weeks),
        "n_months": len(totals),
        "first_month": min(totals),
        "last_month": max(totals),
        "definitions": definitions,
        "weeks": weeks,
        "context_sources": URLS,
        "week_mapping": "ISO-week Thursday midpoint assumed from YYYY_WW keys; not verified original capture timestamps",
        "limits": [
            "Predicted CNN attributes, not human-verified labels for this collection",
            "One city and sampled Flickr detections, not general-population style prevalence",
            "No hair-volume or abstract aesthetic labels",
            "Historical study, not current fashion predictions",
            "Latest-vintage macro data; not a verified historical release archive",
        ],
    }
    (out / "data_audit.json").write_text(json.dumps(config, indent=2) + "\n")
    (out / "audit.json").write_text(json.dumps(config, indent=2) + "\n")
    (out / "observations.json").write_text(
        pd.DataFrame(observations).to_json(orient="records") + "\n"
    )
    (out / "macro.json").write_text(
        macro.reset_index().to_json(orient="records", date_format="iso") + "\n"
    )
    print(
        json.dumps(
            {
                k: config[k]
                for k in [
                    "n_person_instances",
                    "n_weeks",
                    "n_months",
                    "first_month",
                    "last_month",
                ]
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
