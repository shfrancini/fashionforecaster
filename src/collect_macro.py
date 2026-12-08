# AI-assisted implementation; see ATTRIBUTION.md.
"""Collect public macro observations."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SERIES = {
    "UNRATE": "unemployment_pct",
    "CPIAUCSL": "cpi_index",
    "USEPUNEWSINDXM": "news_policy_uncertainty",
    "EPUTRADE": "trade_policy_uncertainty",
}
GPR_URL = "https://www.matteoiacoviello.com/gpr_files/data_gpr_export.xls"
GPR_COLUMNS = {
    "GPR": "geopolitical_risk",
    "GPRT": "geopolitical_threats",
    "GPRA": "geopolitical_acts",
    "GPRC_USA": "us_geopolitical_risk",
}


def load_source(path: Path, url: str, refresh: bool) -> bytes:
    """Retain source bytes; never replace a valid cache with an error page."""
    if path.exists() and not refresh:
        return path.read_bytes()
    with urlopen(
        Request(url, headers={"User-Agent": "FashionContextResearch/0.1"}), timeout=45
    ) as response:
        payload = response.read()
    if path.suffix == ".csv":
        frame = pd.read_csv(io.BytesIO(payload))
        if not ({"observation_date", "DATE"} & set(frame.columns)):
            raise ValueError(f"Unexpected CSV response for {path.name}")
    else:
        frame = pd.read_excel(io.BytesIO(payload))
        if not {"month", *GPR_COLUMNS}.issubset(frame.columns):
            raise ValueError("Unexpected GPR spreadsheet columns")
    path.write_bytes(payload)
    return payload


def build(root: Path = ROOT, refresh: bool = False, end: str = "2026-11-01") -> dict:
    """Assemble a monthly grid without filling unpublished/missing observations."""
    raw = root / "data/raw"
    out = root / "data/processed"
    raw.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    sources, frames = [], []
    for code, name in SERIES.items():
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={code}"
        path = raw / f"{code}.csv"
        payload = load_source(path, url, refresh)
        frame = pd.read_csv(io.BytesIO(payload), na_values=["."])
        frame.columns = ["month", name]
        frame["month"] = pd.to_datetime(frame["month"])
        frame[name] = pd.to_numeric(frame[name], errors="raise")
        frames.append(frame.set_index("month"))
        sources.append(source_record(path, url, payload, frame))
    path = raw / "data_gpr_export.xls"
    payload = load_source(path, GPR_URL, refresh)
    frame = pd.read_excel(io.BytesIO(payload), usecols=["month", *GPR_COLUMNS]).rename(
        columns=GPR_COLUMNS
    )
    frame["month"] = pd.to_datetime(frame["month"])
    frames.append(frame.set_index("month"))
    sources.append(source_record(path, GPR_URL, payload, frame))
    combined = pd.concat(frames, axis=1).sort_index()
    if combined.index.has_duplicates:
        raise ValueError("Duplicate observation months")
    combined = combined.reindex(pd.date_range(combined.index.min(), end, freq="MS"))
    combined["inflation_yoy_pct"] = (
        combined["cpi_index"].pct_change(12, fill_method=None) * 100
    )
    combined = combined.loc["2004-01-01":end]
    combined.index.name = "month"
    combined.to_csv(out / "macro_monthly.csv", float_format="%.8f")
    audit = {
        "assembled_at_utc": datetime.now(timezone.utc).isoformat(),
        "rows": len(combined),
        "first_month": str(combined.index.min().date()),
        "last_month": str(combined.index.max().date()),
        "missing_by_column": combined.isna().sum().astype(int).to_dict(),
        "forecast_ready": False,
        "warning": "Latest-vintage observation-month data. Publication dates, historical vintages, and Google Trends scaling must be addressed before real-time backtest claims.",
        "sources": sources,
    }
    (out / "macro_audit.json").write_text(json.dumps(audit, indent=2) + "\n")
    return audit


def source_record(path: Path, url: str, payload: bytes, frame: pd.DataFrame) -> dict:
    """Document source identity and the observed retrieval timestamp."""
    return {
        "file": f"data/raw/{path.name}",
        "url": url,
        "retrieved_at_utc": datetime.fromtimestamp(
            path.stat().st_mtime, timezone.utc
        ).isoformat(),
        "sha256": hashlib.sha256(payload).hexdigest(),
        "bytes": len(payload),
        "rows": len(frame),
        "first_month": str(frame["month"].min().date()),
        "last_month": str(frame["month"].max().date()),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Fetch fresh sources; otherwise use included originals",
    )
    args = parser.parse_args()
    result = build(refresh=args.refresh)
    print(
        json.dumps(
            {key: value for key, value in result.items() if key != "sources"}, indent=2
        )
    )
