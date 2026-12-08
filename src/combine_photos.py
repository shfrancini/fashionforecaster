# AI-assisted implementation; see ATTRIBUTION.md.
"""Pool matching photo labels by their observed counts."""
from collections import defaultdict
from copy import deepcopy


def pooled_cohort(data):
    keys = ["us_outfits", "barcelona_outfits"]
    groups = [data["cohorts"][k] for k in keys]
    definitions = [
        {d["id"].split(":", 1)[1]: d for d in c["audit"]["definitions"]} for c in groups
    ]
    assert definitions[0].keys() == definitions[1].keys()
    defs = []
    for key, d in definitions[0].items():
        other = definitions[1][key]
        if (d["attribute"], d["category"]) != (other["attribute"], other["category"]):
            raise ValueError("Incompatible photo labels")
        defs.append(
            d
            | {
                "id": "combined_outfits:" + key,
                "cohort": "combined_outfits",
                "location": "Combined photo sample",
            }
        )
    totals = defaultdict(
        lambda: {
            "positive_instances": 0,
            "person_instances": 0,
            "source_collections": [],
        }
    )
    for row in data["observations"]:
        source = row["style_id"].split(":", 1)[0]
        if source not in keys:
            continue
        identity = row["style_id"].split(":", 1)[1]
        a = totals[row["month"][:10], identity]
        positive, denominator = row["positive_instances"], row["person_instances"]
        if positive is None or denominator is None or denominator <= 0:
            raise ValueError("Missing photo counts")
        if not 0 <= positive <= denominator:
            raise ValueError("Invalid photo counts")
        a["positive_instances"] += positive
        a["person_instances"] += denominator
        a["source_collections"].append(source)
    lookup = {d["id"].split(":", 1)[1]: d for d in defs}
    rows = []
    for (month, identity), counts in sorted(totals.items()):
        d = lookup[identity]
        rows.append(
            {
                "month": month,
                "style_id": d["id"],
                "attribute": d["attribute"],
                "category": d["category"],
                **counts,
                "share_pct": 100
                * counts["positive_instances"]
                / counts["person_instances"],
            }
        )
    macro = [
        {
            "month": r["month"],
            "global_policy_uncertainty": r["global_policy_uncertainty"],
            "geopolitical_risk": r["geopolitical_risk"],
        }
        for r in groups[1]["macro"]
    ]
    audit = deepcopy(groups[1]["audit"]) | {
        "study_id": "combined_outfits",
        "collection": "Combined clothing photo sample",
        "location": "Combined photo sample",
        "definitions": defs,
        "n_person_instances": sum(c["audit"]["n_person_instances"] for c in groups),
        "first_month": min(r["month"] for r in rows),
        "last_month": max(r["month"] for r in rows),
        "n_months": len({r["month"] for r in rows}),
        "measurement": "Percentage of available clothing labels across pooled research-photo records. Monthly numerator and denominator are summed before calculating the share. Not a national estimate.",
        "context_names": {
            "global_policy_uncertainty": "Global economic policy uncertainty",
            "geopolitical_risk": "Global geopolitical risk",
        },
        "validation_start": "2016-01-01",
        "validation_end": "2016-12-01",
        "test_start": "2017-01-01",
        "pooling": "Matching labels only; sum positive and available-label counts, not an average of percentages. Sample composition changes with source availability.",
        "limits": [
            "Photo collections have different geography, sampling, and inherited label quality.",
            "Mixing weights vary over time; a change may reflect sample composition rather than a fashion shift.",
            "Combined-sample evaluation is exploratory; validation chooses model settings and test dates only assess those choices.",
        ],
    }
    return {"audit": audit, "observations": rows, "macro": macro}
