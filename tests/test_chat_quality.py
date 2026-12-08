# AI-assisted implementation; see ATTRIBUTION.md.
"""Regressions for actual mixed-language and training/test-scope failures."""
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from llm_client import generate, ProviderError
from chat_quality import issues
from chat_examples import EXAMPLES

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = [
    {
        "id": "real-outlook",
        "kind": "outlook",
        "title": "Couture search outlook",
        "text": "Couture search index December 2025 33.0; January 2026 28.0; change -5.0 index points. February 2026 forecast 33.9, change +5.9. Unscored projection. Held-out evaluation covers 61 target months. Training duration is not reported.",
    }
]
CONFIG = {"provider": "llamacpp", "model": "qwen3-4b"}
CONTEXT = {"study": "unified", "horizon": 1}
GOOD = "The search index fell from 33.0 in December 2025 to 28.0 in January 2026, a decline of 5.0 points. The February 2026 estimate is 33.9, a possible recovery of 5.9 points. This is an unscored projection, not a confirmed rebound."


def response(text):
    return {
        "choices": [
            {
                "finish_reason": "stop",
                "message": {
                    "content": json.dumps(
                        {
                            "abstained": False,
                            "paragraphs": [{"text": text, "sources": ["S1"]}],
                        }
                    )
                },
            }
        ]
    }


class ChatQualityTests(unittest.TestCase):
    def test_reported_script_switch_is_repaired_before_return(self):
        with patch(
            "llm_client.post_json",
            side_effect=[response("Expected 回升 in search activity."), response(GOOD)],
        ) as client:
            answer = generate(
                CONFIG, "What changed and what is its outlook?", EVIDENCE, [], CONTEXT
            )
        self.assertEqual(client.call_count, 2)
        self.assertEqual(answer["paragraphs"][0]["text"], GOOD)
        self.assertNotIn("回升", answer["paragraphs"][0]["text"])
        self.assertIn(
            "entirely in English", client.call_args.args[1]["messages"][0]["content"]
        )

    def test_test_months_cannot_be_returned_as_training_duration(self):
        with patch(
            "llm_client.post_json",
            side_effect=[
                response("The model was trained on 61 months of data."),
                response(
                    "The 61 months describe held-out evaluation, not training duration."
                ),
            ],
        ) as client:
            answer = generate(
                CONFIG, "Was it trained on 61 months?", EVIDENCE, [], CONTEXT
            )
        self.assertEqual(client.call_count, 2)
        self.assertIn("held-out evaluation", answer["paragraphs"][0]["text"])

    def test_two_bad_outputs_fail_closed_instead_of_showing_bad_text(self):
        with patch(
            "llm_client.post_json", return_value=response("Expected 回升.")
        ) as client:
            with self.assertRaisesRegex(ProviderError, "after one correction attempt"):
                generate(CONFIG, "Outlook?", EVIDENCE, [], CONTEXT)
        self.assertEqual(client.call_count, 2)

    def test_demonstration_values_are_not_current_facts(self):
        with patch(
            "llm_client.post_json",
            side_effect=[response("The current index is 40.0."), response(GOOD)],
        ) as client:
            answer = generate(
                CONFIG,
                "What changed in this style and its outlook?",
                EVIDENCE,
                [],
                CONTEXT,
            )
        self.assertEqual(client.call_count, 2)
        messages = client.call_args.args[1]["messages"]
        self.assertTrue(
            any("demonstration_only" in m["content"] for m in messages[:-1])
        )
        current = json.loads(messages[-1]["content"])
        self.assertEqual(current["retrieved_evidence"][0]["text"], EVIDENCE[0]["text"])
        self.assertNotIn("40.0", answer["paragraphs"][0]["text"])

    def test_citation_format_check_is_not_weakened_by_examples(self):
        bad = {
            "choices": [
                {
                    "finish_reason": "stop",
                    "message": {
                        "content": json.dumps(
                            {
                                "abstained": False,
                                "paragraphs": [
                                    {"text": "A forecast.", "sources": ["S99"]}
                                ],
                            }
                        )
                    },
                }
            ]
        }
        with patch("llm_client.post_json", return_value=bad):
            with self.assertRaisesRegex(ProviderError, "source-format"):
                generate(CONFIG, "Outlook?", EVIDENCE, [], CONTEXT)

    def test_history_is_trimmed_before_current_source_evidence(self):
        history = [
            {"role": "user", "content": "Old question " + ("x" * 7000)}
            for _ in range(8)
        ]
        with patch("llm_client.post_json", return_value=response(GOOD)) as client:
            generate(CONFIG, "Outlook?", EVIDENCE, history, CONTEXT)
        messages = client.call_args.args[1]["messages"]
        self.assertLessEqual(sum(len(m["content"]) for m in messages), 24000)
        self.assertIn(EVIDENCE[0]["text"], messages[-1]["content"])

    def test_prompt_examples_have_valid_outputs_and_unique_ids(self):
        self.assertEqual(len({row["id"] for row in EXAMPLES}), len(EXAMPLES))
        for row in EXAMPLES:
            self.assertFalse(issues(row["answer"], row["evidence"]), row["id"])

    def test_english_thousands_separators_preserve_numeric_grounding(self):
        sources = [{"id": "count", "text": "1807 sampled records."}]
        answer = {
            "abstained": False,
            "paragraphs": [
                {"text": "The source has 1,807 sampled records.", "sources": ["count"]}
            ],
        }
        self.assertFalse(issues(answer, sources))


if __name__ == "__main__":
    unittest.main()
