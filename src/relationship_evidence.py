# AI-assisted implementation; see ATTRIBUTION.md.
"""Exploratory same-month associations; never alter fitted forecast models."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAMES = {
    "geopolitical_risk": "Global geopolitical risk",
    "global_policy_uncertainty": "Global economic policy uncertainty",
    "spain_unemployment": "Spain unemployment",
}


def correlation(x, y):
    import numpy as np

    x, y = np.asarray(x, float), np.asarray(y, float)
    if len(x) < 3 or np.std(x) < 1e-10 or np.std(y) < 1e-10:
        return None
    return float(np.clip(np.corrcoef(x, y)[0, 1], -1, 1))


def seasonal_residual(values, months):
    import numpy as np

    values = np.asarray(values, float)
    return np.array(
        [v - np.mean(values[np.array(months) == m]) for v, m in zip(values, months)]
    )


def analyze_pair(observed, macro, indicator):
    import numpy as np

    pairs = sorted(
        (r["month"][:10], r["share_pct"], macro[r["month"][:10]][indicator])
        for r in observed
        if r["month"][:10] in macro
        and isinstance(macro[r["month"][:10]].get(indicator), (int, float))
        and np.isfinite(macro[r["month"][:10]][indicator])
        and np.isfinite(r["share_pct"])
    )
    if len(pairs) < 3:
        return None
    dates, x, y = zip(*pairs)
    dx, dy, calendar = [], [], []
    for i in range(1, len(pairs)):
        previous, current = dates[i - 1], dates[i]
        month_number = lambda d: int(d[:4]) * 12 + int(d[5:7])
        if month_number(current) - month_number(previous) != 1:
            continue  # Never difference across missing months.
        dx.append(x[i] - x[i - 1])
        dy.append(y[i] - y[i - 1])
        calendar.append(int(current[5:7]))
    raw = correlation(x, y)
    record = dict(
        raw_r=raw,
        n_levels=len(pairs),
        start=dates[0][:7],
        end=dates[-1][:7],
        n_changes=len(dx),
        adjusted_r=None,
        first_half_r=None,
        second_half_r=None,
        stable=False,
        shift_p=None,
    )
    # Four annual cycles minimum; shorter samples still expose raw association.
    if len(dx) < 48:
        return record
    a, b = seasonal_residual(dx, calendar), seasonal_residual(dy, calendar)
    adjusted = correlation(a, b)
    record["adjusted_r"] = adjusted
    if adjusted is None:
        return record
    middle = len(dx) // 2
    # Estimate seasonal means independently in each half to avoid full-period fitting.
    first = correlation(
        seasonal_residual(dx[:middle], calendar[:middle]),
        seasonal_residual(dy[:middle], calendar[:middle]),
    )
    second = correlation(
        seasonal_residual(dx[middle:], calendar[middle:]),
        seasonal_residual(dy[middle:], calendar[middle:]),
    )
    shifts = [correlation(a, np.roll(b, k)) for k in range(1, len(a))]
    record.update(
        adjusted_r=adjusted,
        first_half_r=first,
        second_half_r=second,
        stable=first is not None
        and second is not None
        and first * adjusted > 0
        and second * adjusted > 0,
        shift_p=(
            1 + sum(v is not None and abs(v) >= abs(adjusted) - 1e-12 for v in shifts)
        )
        / len(a),
    )
    return record


def adjust_bh(records):
    tested = sorted(
        (r for r in records if r["shift_p"] is not None), key=lambda r: r["shift_p"]
    )
    q = 1.0
    for rank in range(len(tested), 0, -1):
        r = tested[rank - 1]
        q = min(q, r["shift_p"] * len(tested) / rank)
        r["q"] = q
    for r in records:
        r.setdefault("q", None)
        r["passes_screen"] = bool(r["q"] is not None and r["q"] <= 0.05 and r["stable"])


def build(root=ROOT):
    path = root / "web/data/unified-styles.json"
    data = json.loads(path.read_text())
    observed = {}
    for row in data["observations"]:
        observed.setdefault(row["style_id"], []).append(row)
    records = []
    for d in data["audit"]["definitions"]:
        c = data["cohorts"][d["cohort"]]
        macro = {r["month"][:10]: r for r in c["macro"]}
        for indicator, label in c["audit"].get("context_names", NAMES).items():
            result = analyze_pair(observed[d["id"]], macro, indicator)
            if result:
                records.append(
                    dict(
                        style_id=d["id"],
                        style=d["category"],
                        attribute=d["attribute"],
                        cohort=d["cohort"],
                        collection=c["audit"]["collection"],
                        indicator=indicator,
                        indicator_name=label,
                        measurement=d["measurement"],
                        **result,
                    )
                )
    adjust_bh(records)
    records.sort(
        key=lambda r: -(abs(r["adjusted_r"]) if r["adjusted_r"] is not None else -1)
    )
    result = dict(
        payload_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        records=records,
        tested_pairs=sum(r["shift_p"] is not None for r in records),
        total_pairs=len(records),
        method="Same-month Pearson correlation; monthly differences with calendar-month means removed; minimum 48 consecutive-month changes. Two-sided circular-shift p-values and Benjamini–Hochberg correction across all eligible catalog pairs. Stability means matching signs in two independently adjusted chronological halves. Exploratory, approximate stationary-null tests; not causal or predictive evidence. Related labels are dependent. No lag search or model retuning.",
        limitations="Seasonal means are estimated from the analyzed period, not a forecast training split. Shifts assume approximate stationarity and wrap at boundaries; structural changes can invalidate that null. Missing-month gaps are not differenced. No correction establishes causality or independent replication. Short histories are excluded from adjusted rankings.",
    )
    (root / "web/data/relationship-evidence.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n"
    )
    return result


if __name__ == "__main__":
    result = build()
    print(
        f"Built {result['total_pairs']} pairs; {result['tested_pairs']} eligible; {sum(r['passes_screen'] for r in result['records'])} pass exploratory screen."
    )


def describe(record):
    r = record
    label = r["attribute"].replace("_", " ") + " / " + r["style"]
    prefix = f"{label} ({r['collection']}) and {r['indicator_name']}, {r['start']}–{r['end']}: "
    if r["adjusted_r"] is None:
        return (
            prefix
            + f"raw correlation {format(r['raw_r'], '.2f') if r['raw_r'] is not None else 'unavailable'} across {r['n_levels']} months. Not enough history or variation for the adjusted check (minimum 48 monthly changes)."
        )
    fmt = lambda v: f"{v:.2f}" if v is not None else "unavailable"
    return (
        prefix
        + f"raw correlation {fmt(r['raw_r'])}; seasonally adjusted monthly-change correlation {fmt(r['adjusted_r'])} across {r['n_changes']} changes. "
        + f"First half {fmt(r['first_half_r'])}, second half {fmt(r['second_half_r'])}; direction {'agrees' if r['stable'] else 'does not agree'} in both halves. "
        + f"Multiple-comparison adjusted q = {fmt(r['q'])}. "
        + ("Passes" if r["passes_screen"] else "Does not pass")
        + " the exploratory screen (q ≤ 0.05 and matching directions)."
    )


def answer(evidence, question, style_id=None):
    import re

    if not re.search(
        r"correlat|relationship|associat|move together|moves together|strongest.*(?:econom|geopolit)",
        question,
        re.I,
    ):
        return None
    if re.search(
        r"\b(?:19|20)\d{2}\b|caus|\bevent\b|\bwar\b|\belection\b|hair|sandals|today|live|\bnow\b",
        question,
        re.I,
    ):
        return None
    if re.search(
        r"overall|across all|all styles|which styles|which fashion item", question, re.I
    ):
        style_id = None
    pool = [
        r for r in evidence["records"] if style_id is None or r["style_id"] == style_id
    ]
    terms = [
        ("unemployment", "unemployment"),
        ("inflation", "inflation"),
        ("geopolitical risk", "geopolitical"),
        ("trade policy", "trade"),
        ("policy uncertainty", "policy"),
    ]
    mentioned = [key for text, key in terms if text in question.lower()]
    if mentioned:
        pool = [r for r in pool if any(key in r["indicator"] for key in mentioned)]
    ranked = sorted(
        [r for r in pool if r["adjusted_r"] is not None],
        key=lambda r: -abs(r["adjusted_r"]),
    )
    if not ranked:
        return [
            "Not enough eligible history for an adjusted relationship ranking in this selection. At least 48 monthly changes and variation are required."
        ] + ([describe(pool[0])] if pool else [])
    passing = sum(r["passes_screen"] for r in ranked)
    return (
        [
            f"{passing} of {len(ranked)} eligible pairs in this selection pass the exploratory screen. "
            + (
                "Passing is a reason to investigate, not proof of an effect."
                if passing
                else "The evidence does not establish a robust winner."
            )
            + " These are the largest measured associations, ranked by absolute adjusted correlation."
        ]
        + [describe(r) for r in ranked[:3]]
        + [
            f"Correction covers all {evidence['tested_pairs']} eligible catalog pairs. Monthly differences remove linear level trends; calendar-month means remove recurring seasonal changes. Circular-shift tests assume approximate stationarity. This exploratory same-month analysis establishes neither cause nor forecasting value. Compare held-out errors separately to assess prediction."
        ]
    )
