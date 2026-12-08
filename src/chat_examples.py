# AI-assisted implementation; see ATTRIBUTION.md.
"""Small inference-time demonstrations, NOT fine-tuned weights."""
import json

EXAMPLES = [
    {
        "id": "outlook",
        "tags": ["outlook", "changed", "forecast", "rising", "falling", "recovery"],
        "question": "What changed in the example style, and what is its outlook?",
        "evidence": [
            {
                "id": "S1",
                "title": "Example style history and forecast",
                "text": "Illustrative data only. Search index: June 2023 40.0; July 2023 35.0; change -5.0 index points. From July 2023, August 2023 forecast 38.0, change +3.0. Unscored. Test evaluation covers 24 months. Training duration is not reported.",
            }
        ],
        "answer": {
            "abstained": False,
            "paragraphs": [
                {
                    "text": "The example style’s search index fell from 40.0 in June 2023 to 35.0 in July, a decline of 5.0 index points. Its August 2023 estimate is 38.0, suggesting a possible rebound of 3.0 points. This is an unscored projection from the July cutoff, not a confirmed recovery.",
                    "sources": ["S1"],
                }
            ],
        },
    },
    {
        "id": "training",
        "tags": ["train", "months", "tested", "accuracy", "reliable", "sample"],
        "question": "Does 24 test months mean the model was trained on 24 months?",
        "evidence": [
            {
                "id": "S1",
                "title": "Evaluation scope",
                "text": "Test targets cover 24 months. A training duration or training-row count is not supplied. Test performance does not report training size.",
            }
        ],
        "answer": {
            "abstained": False,
            "paragraphs": [
                {
                    "text": "No. The 24 months describe the test period used to evaluate predictions. The evidence does not report the training duration, so I cannot infer it from that number.",
                    "sources": ["S1"],
                }
            ],
        },
    },
    {
        "id": "outfit",
        "tags": ["outfit", "share", "percent", "wear", "pattern", "color"],
        "question": "Does a 20% floral share mean 20% of everyone wore floral?",
        "evidence": [
            {
                "id": "S1",
                "title": "Illustrative outfit sample",
                "text": "Floral: 20 of 100 sampled records with pattern labels; share 20%. Missing labels excluded. This source is not a nationally representative population sample.",
            }
        ],
        "answer": {
            "abstained": False,
            "paragraphs": [
                {
                    "text": "It means 20 of the 100 sampled records with a pattern label were assigned floral. It does not mean 20% of the population wore floral; missing labels and sampling limit that interpretation.",
                    "sources": ["S1"],
                }
            ],
        },
    },
    {
        "id": "causality",
        "tags": ["econom", "politic", "war", "cause", "election", "influence"],
        "question": "Did an election cause this style to rise?",
        "evidence": [
            {
                "id": "S1",
                "title": "Context limits",
                "text": "The forecast includes lagged numeric economic and geopolitical indicators. No specific-election causal effect is estimated. Predictive accuracy does not establish causality or absence of a relationship.",
            }
        ],
        "answer": {
            "abstained": True,
            "paragraphs": [
                {
                    "text": "The evidence cannot establish that an election caused this change. The model tests whether earlier numeric context helps forecasts; it does not estimate the effect of a specific event. That limitation does not prove there is no relationship.",
                    "sources": ["S1"],
                }
            ],
        },
    },
    {
        "id": "current",
        "tags": ["today", "current", "live", "latest", "now", "future"],
        "question": "Is that what people are wearing today?",
        "evidence": [
            {
                "id": "S1",
                "title": "Historical cutoff",
                "text": "Example source ends December 2018. January 2019 is an unscored projection. No live fashion observations are supplied.",
            }
        ],
        "answer": {
            "abstained": True,
            "paragraphs": [
                {
                    "text": "This evidence cannot tell us what people are wearing today. It ends in December 2018, and the January 2019 value is an unscored historical projection.",
                    "sources": ["S1"],
                }
            ],
        },
    },
    {
        "id": "scope",
        "tags": ["hair", "1970", "aesthetic", "unsupported", "sleek"],
        "question": "Can this predict whether big hair will replace sleek hair?",
        "evidence": [
            {
                "id": "S1",
                "title": "Available labels",
                "text": "Available measurements describe clothing colors, patterns, garments and layering. Hair volume and named abstract aesthetics are not labeled.",
            }
        ],
        "answer": {
            "abstained": True,
            "paragraphs": [
                {
                    "text": "Hair volume is not measured in this evidence, so I cannot forecast that comparison. I can help explore the supported clothing measurements instead.",
                    "sources": ["S1"],
                }
            ],
        },
    },
    {
        "id": "scaling",
        "tags": ["compare", "popular", "search", "index", "difference", "counts"],
        "question": "Does an index of 80 for one term and 40 for another mean twice as many searches?",
        "evidence": [
            {
                "id": "S1",
                "title": "Independent export scales",
                "text": "Illustrative terms have separately normalized indices 80 and 40. Independent exports cannot compare absolute search counts. Search indices are not outfit shares or sales.",
            }
        ],
        "answer": {
            "abstained": False,
            "paragraphs": [
                {
                    "text": "No. These indices were normalized separately, so 80 versus 40 does not establish twice as many searches. They describe relative interest within each export, not absolute search counts, outfit shares or sales.",
                    "sources": ["S1"],
                }
            ],
        },
    },
    {
        "id": "comparison",
        "tags": ["improve", "benefit", "model", "better", "error"],
        "question": "Does lower error prove the economy caused the fashion trend?",
        "evidence": [
            {
                "id": "S1",
                "title": "Matched illustrative evaluation",
                "text": "On identical held-out targets, history MAE 3.0, context MAE 2.8 index points. The comparison estimates predictive usefulness, not a causal event effect.",
            }
        ],
        "answer": {
            "abstained": False,
            "paragraphs": [
                {
                    "text": "The context model had lower error on these held-out targets, from 3.0 to 2.8 index points. That supports predictive usefulness in this evaluation, but it does not prove that the economy caused the trend.",
                    "sources": ["S1"],
                }
            ],
        },
    },
]


def select_examples(question, k=2):
    q = question.lower()
    ranked = sorted(
        enumerate(EXAMPLES),
        key=lambda pair: (-sum(tag in q for tag in pair[1]["tags"]), pair[0]),
    )
    return [row for _, row in ranked[:k]]


def messages_for(question):
    messages = []
    for row in select_examples(question):
        messages.append(
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "demonstration_only": True,
                        "question": row["question"],
                        "retrieved_evidence": row["evidence"],
                    },
                    ensure_ascii=False,
                ),
            }
        )
        messages.append(
            {
                "role": "assistant",
                "content": json.dumps(row["answer"], ensure_ascii=False),
            }
        )
    return messages
