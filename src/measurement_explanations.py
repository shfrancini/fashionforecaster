# AI-assisted implementation; see ATTRIBUTION.md.
"""Plain-language measurement definitions shared by chat and source records."""
SEARCH_SCALE = (
    "Search interest is a Google Trends score from 0 to 100, not a percentage of people or a search count. "
    "100 marks the peak within the original query’s time, place and comparison settings. "
    "A change of 0.1 is 0.1 index points, not 0.1%."
)
ANNUAL_SCALE = (
    "A yearly average combines the recorded monthly scores, so decimals such as 0.1 can appear. "
    "Here, source values reported as <1 are approximated as 0.5 before averaging. "
    "Near-zero averages are coarse, low-volume signals, not precise popularity measurements."
)
OUTFIT_SCALE = (
    "Outfit share is the percentage of sampled records assigned an available clothing label, not the percentage of the population. "
    "A rise from 10% to 11% is an increase of 1 percentage point. Missing labels are excluded from the denominator."
)
GOOGLE_HELP = "https://support.google.com/trends/answer/4365533?hl=en"


def glossary_records():
    records = []
    for kind, text in [
        ("search", SEARCH_SCALE + " " + ANNUAL_SCALE),
        ("outfit", OUTFIT_SCALE),
    ]:
        records.append(
            {
                "id": "unified-" + kind + "-scale",
                "title": ("Search index" if kind == "search" else "Outfit share")
                + ": what the numbers mean",
                "text": text,
                "path": "docs/MEASUREMENTS.md",
                "kind": "measurement",
                "style_id": None,
                "horizon": None,
                "approach": None,
                "cohort": None,
                "year": None,
                "block": None,
                "model_id": None,
                "start_line": None,
                "end_line": None,
            }
        )
    return records
