# AI-assisted implementation; see ATTRIBUTION.md.
"""User-facing acceptance checks of independent numerical/source expectations."""
import hashlib
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from unified_chat import UnifiedChatService
from product_evidence import ROOT
from chat_quality import issues
from llm_client import ProviderError


class ProductAcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.service = UnifiedChatService(
            generator=lambda *args: cls.fail(
                "Verified numerical answers must not require generation"
            )
        )
        cls.data = cls.service.data
        cls.assessments = json.loads(
            (ROOT / "web/data/forecast-assessments.json").read_text()
        )

    def test_relationship_answers_are_calculated_with_scope_and_checks(self):
        r = self.service.ask(
            {
                "question": "Overall which fashion item has the strongest correlation to economic conditions?"
            }
        )
        self.assertEqual(r["mode"], "calculated")
        text = " ".join(p["text"] for p in r["answer"]["paragraphs"])
        self.assertIn("robust winner", text)
        self.assertIn("adjusted q", text)
        self.assertTrue(all(s["kind"] == "relationship" for s in r["sources"]))

    def test_context_improvement_and_baselines_are_separate_calculations(self):
        r = self.service.ask(
            {
                "question": "Does world context improve accuracy?",
                "context": {"style_id": "us_denim:skinny_jeans"},
            }
        )
        self.assertEqual(r["mode"], "calculated")
        text = r["answer"]["paragraphs"][0]["text"]
        self.assertIn("lowered", text)
        self.assertIn("4.08", text)
        self.assertIn("3.90", text)
        self.assertIn("simple reference", text)
        self.assertTrue(any(s["kind"] == "assessment" for s in r["sources"]))

    def test_small_search_values_have_visible_scale_and_annual_definitions(self):
        r = self.service.ask(
            {
                "question": "Compare the outlook for 3 months of mini and maxi skirts in 2008"
            }
        )
        self.assertTrue(r["answer"]["abstained"])
        note = r["measurement_notes"][0]["text"]
        self.assertIn("0 to 100", note)
        self.assertIn("not a percentage of people", note)
        self.assertIn("0.5 before averaging", note)
        self.assertIn("low-volume", note)
        text = " ".join(p["text"] for p in r["answer"]["paragraphs"])
        self.assertIn("0.1", text)
        self.assertNotIn("2025", text)
        self.assertTrue(
            all(s["kind"] in ["annual", "measurement"] for s in r["sources"])
        )

    def test_latest_outlook_can_be_requested_separately_from_a_historical_year(self):
        r = self.service.ask(
            {
                "question": "Compare mini and maxi skirt searches in 2008. Separately, show their latest three-month outlook."
            }
        )
        text = " ".join(p["text"] for p in r["answer"]["paragraphs"])
        self.assertFalse(r["answer"]["abstained"])
        self.assertIn("2024-12", text)
        self.assertIn("2025-03", text)

    def test_users_can_ask_what_index_points_mean(self):
        r = self.service.ask({"question": "What does interest of 0.1 mean?"})
        self.assertEqual(r["mode"], "calculated")
        self.assertIn("0.1 index points", r["answer"]["paragraphs"][0]["text"])
        self.assertEqual(
            r["answer"]["paragraphs"][0]["sources"], ["unified-search-scale"]
        )

    def test_all_assessments_use_same_style_dates_units_and_reference_targets(self):
        self.assertEqual(
            self.assessments["payload_sha256"],
            hashlib.sha256(
                (ROOT / "web/data/unified-styles.json").read_bytes()
            ).hexdigest(),
        )
        self.assertEqual(len(self.assessments["records"]), 342)
        grouped = {}
        for r in self.data["predictions"]:
            grouped.setdefault(
                (r["style_id"], r["horizon"], r["method"], r["block"]), []
            ).append(r)
        definitions = {d["id"]: d for d in self.data["audit"]["definitions"]}
        for a in self.assessments["records"]:
            sid, h, method = a["style_id"], a["horizon"], a["method"]
            held = grouped[sid, h, method, "test"]
            reference = grouped[sid, h, a["reference_baseline"], "test"]
            self.assertEqual(
                {r["target"] for r in held}, {r["target"] for r in reference}
            )
            actual = sum(abs(r["prediction"] - r["actual"]) for r in held) / len(held)
            baseline = sum(abs(r["prediction"] - r["actual"]) for r in reference) / len(
                reference
            )
            self.assertAlmostEqual(a["test_MAE"], actual, places=10)
            self.assertAlmostEqual(a["baseline_MAE"], baseline, places=10)
            self.assertEqual(a["beats_reference"], actual < baseline)
            future = grouped[sid, h, method, "future"][0]
            self.assertEqual(a["prediction"], future["prediction"])
            self.assertEqual(a["target"], future["target"][:7])
            self.assertEqual(
                a["unit"],
                (
                    "index points"
                    if definitions[sid]["measurement"] == "search"
                    else "percentage points"
                ),
            )
            self.assertTrue(a["unscored"])

    def test_outlook_correct_order_dates_units_and_caution_for_every_signal(self):
        for definition in self.data["audit"]["definitions"]:
            for h in [1, 3]:
                r = self.service.ask(
                    {
                        "question": "What changed in this style, and what is its outlook?",
                        "context": {
                            "style_id": definition["id"],
                            "horizon": h,
                            "approach": "context",
                        },
                    }
                )
                a = self.service.assessments[definition["id"], h, "context"]
                text = r["answer"]["paragraphs"][0]["text"]
                self.assertEqual(r["mode"], "calculated")
                self.assertIn(a["cutoff"], text)
                self.assertIn(a["target"], text)
                self.assertIn(f'{a["prediction"]:.1f}', text)
                self.assertIn(a["unit"], text)
                self.assertIn("unscored historical projection", text)
                self.assertNotRegex(text, r"\d{4}-\d{2}%")
                if definition["measurement"] != "search":
                    self.assertIn(f"{a['current']:.1f}% in {a['cutoff']}", text)
                if not a["beats_reference"]:
                    self.assertIn("did not beat", text)
                self.assertEqual(
                    {
                        s["style_id"]
                        for s in r["sources"]
                        if s["kind"] in ["movement", "outlook", "assessment"]
                    },
                    {definition["id"]},
                )

    def test_reliability_uses_selected_approach_and_flags_sparse_series(self):
        r = self.service.ask(
            {
                "question": "How much should I trust this forecast?",
                "context": {
                    "style_id": "us_directions:secondhand_fashion",
                    "horizon": 3,
                    "approach": "history",
                },
            }
        )
        self.assertIn(
            "Most recorded search observations are zero",
            r["answer"]["paragraphs"][0]["text"],
        )
        self.assertEqual(
            r["answer"]["paragraphs"][0]["sources"],
            ["unified-us_directions:secondhand_fashion-3-history-assessment"],
        )
        self.assertIn("not a confidence interval", r["answer"]["paragraphs"][0]["text"])

    def test_unsupported_hair_request_abstains_instead_of_substituting_couture(self):
        for q in [
            "Will the next election make big hair fashionable?",
            "What should I wear from my wardrobe?",
            "What was fashionable in the 1970s?",
        ]:
            r = self.service.ask({"question": q})
            self.assertTrue(r["answer"]["abstained"])
            self.assertIn("cannot answer", r["answer"]["paragraphs"][0]["text"])

    def test_rejected_generation_has_honest_verified_measurement_fallback(self):
        def rejected(*args):
            raise ProviderError("Synthetic rejection for fallback regression")

        service = UnifiedChatService(generator=rejected)
        r = service.ask(
            {
                "question": "Describe measured values and model estimates for this selection."
            }
        )
        self.assertEqual(r["mode"], "calculated")
        self.assertIsNotNone(r["answer"])
        self.assertIn(
            "not observed future outcomes", r["answer"]["paragraphs"][0]["text"]
        )
        self.assertIn("did not pass", r["notice"])
        self.assertIn("generation_issue", r)

    def test_explicit_us_request_overrides_selected_international_source(self):
        r = self.service.ask(
            {
                "question": "US floral outlook",
                "context": {"style_id": "combined_outfits:clothing_pattern:3"},
            }
        )
        self.assertEqual(
            r["context"]["style_ids"], ["combined_outfits:clothing_pattern:3"]
        )
        r = self.service.ask(
            {
                "question": "Tell us about the floral outlook",
                "context": {"style_id": "combined_outfits:clothing_pattern:3"},
            }
        )
        self.assertEqual(
            r["context"]["style_ids"], ["combined_outfits:clothing_pattern:3"]
        )

    def test_future_accuracy_overclaim_and_excess_precision_are_rejected(self):
        evidence = [
            {"id": "x", "text": "Historical MAE 2.0677; future forecast unscored."}
        ]
        a = {
            "abstained": False,
            "paragraphs": [
                {
                    "text": "This suggests a more accurate prediction for the future, with error 2.0677.",
                    "sources": ["x"],
                }
            ],
        }
        self.assertIn("excessive_decimal_precision", issues(a, evidence))
        self.assertIn("future_accuracy_not_established", issues(a, evidence))

    def test_selection_is_not_misread_as_election(self):
        captured = []

        def generate(config, question, sources, history, context):
            captured.append(question)
            return {
                "abstained": False,
                "paragraphs": [
                    {
                        "text": "Measured values are observed; projections are unscored estimates.",
                        "sources": [sources[0]["id"]],
                    }
                ],
            }

        service = UnifiedChatService(generator=generate)
        r = service.ask(
            {
                "question": "Describe the difference between measured values and model estimates for this selection."
            }
        )
        self.assertEqual(r["mode"], "generated")
        self.assertEqual(len(captured), 1)
        self.assertNotIn("election", r["answer"]["paragraphs"][0]["text"])

    def test_historical_as_of_and_yearly_horizons_cannot_substitute_later_forecasts(
        self,
    ):
        for q in [
            "How are mini skirts projected to do next year if it's currently 2008?",
            "Pretend it is 2008. What happens next?",
            "What is the next-year outlook?",
        ]:
            r = self.service.ask({"question": q})
            self.assertTrue(r["answer"]["abstained"])
            text = r["answer"]["paragraphs"][0]["text"]
            self.assertIn("does not provide a forecast trained as of", text)
            self.assertNotIn("2025", text)

    def test_comparison_followup_retains_both_styles_and_horizon(self):
        r = self.service.ask(
            {
                "question": "Compare mini skirt and maxi skirt searches in 2008 and their three-month outlook."
            }
        )
        follow = self.service.ask(
            {
                "question": "And how much should I trust those forecasts?",
                "session_id": r["session_id"],
            }
        )
        self.assertEqual(follow["context"]["style_ids"], r["context"]["style_ids"])
        self.assertEqual(
            set(follow["context"]["style_ids"]),
            {"us_hemlines:mini_skirt", "us_hemlines:maxi_skirt"},
        )
        self.assertEqual(follow["context"]["horizon"], 3)
        self.assertEqual(len(follow["answer"]["paragraphs"]), 2)


if __name__ == "__main__":
    unittest.main()
