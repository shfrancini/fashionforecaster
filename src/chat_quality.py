# AI-assisted implementation; see ATTRIBUTION.md.
"""Targeted checks for observed answer failures."""
import re

SCRIPT_SWITCH = re.compile(
    r"[\u0400-\u052f\u0590-\u06ff\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]"
)
NUMBER = re.compile(r"(?<![A-Za-z])[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?")
TRAINING_COUNT = re.compile(
    r"\btrain(?:ed|ing)?\b[^.!?]{0,85}?\b\d+(?:\.\d+)?\s*(?:months?|years?|samples?|examples?|records?|rows?)\b",
    re.I,
)
TRAINING_DATES = re.compile(
    r"\b(?:trained (?:on|from|between)|training (?:period|window|dates?)(?: is| was|:)?)[^.!?]{0,45}\b(?:19|20)\d{2}\b",
    re.I,
)


def issues(answer, evidence):
    lookup = {s["id"]: s for s in evidence}
    problems = []
    for paragraph in answer["paragraphs"]:
        text = paragraph["text"]
        cited = [lookup[s] for s in paragraph["sources"] if s in lookup]
        if re.search(r"\d+\.\d{3,}", text):
            problems.append("excessive_decimal_precision")
        if re.search(
            r"suggests[^.!?]*(?:more accurate|reliable|dependable)[^.!?]*(?:predict|forecast|future)",
            text,
            re.I,
        ):
            problems.append("future_accuracy_not_established")
        if SCRIPT_SWITCH.search(text):
            problems.append("english_only")
        if re.search(r"\bS\d+\b", text):
            problems.append("citation_ids_only_in_sources_array")
        if len(text.split()) > 160:
            problems.append("answer_too_long")
        training_claim = TRAINING_COUNT.search(text) or TRAINING_DATES.search(text)
        if training_claim and not any(s.get("kind") == "training" for s in cited):
            problems.append("training_period_not_reported")
        # Universal index/share endpoints are permitted. Other numeric values
        # must appear in cited evidence, allowing ordinary one-decimal rounding.
        allowed = [0.0, 100.0] + [
            abs(float(n.replace(",", "")))
            for s in cited
            for n in NUMBER.findall(s["text"])
        ]
        for n in NUMBER.findall(text):
            if not any(
                abs(abs(float(n.replace(",", ""))) - a) <= 0.051 for a in allowed
            ):
                problems.append("number_not_in_cited_evidence")
                break
    return list(dict.fromkeys(problems))


REPAIR_INSTRUCTIONS = {
    "excessive_decimal_precision": "Use one decimal place for measurements and changes. Do not copy four-decimal evidence values into user prose.",
    "future_accuracy_not_established": "Lower historical test error does not establish that a particular future prediction is more accurate. State historical performance separately and say the future projection is unscored.",
    "english_only": "Write entirely in English. Do not include Chinese or other non-Latin script. Use rebound or recovery.",
    "citation_ids_only_in_sources_array": "Put citation IDs only in the sources array, never inside paragraph text.",
    "answer_too_long": "Use at most 160 words.",
    "training_period_not_reported": "No verified training size or duration is supplied. Held-out/test months are evaluation months, not training months. Omit training-size or training-date claims.",
    "number_not_in_cited_evidence": "Use only numbers supported by the cited evidence, rounded to one decimal. Do not copy numbers from demonstrations or invent calculations.",
}
