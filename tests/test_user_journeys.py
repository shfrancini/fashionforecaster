# AI-assisted implementation; see ATTRIBUTION.md.
"""Natural user requests and source boundaries, independent of model accuracy."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from unified_chat import UnifiedChatService
from user_intents import requested_horizon


class UserJourneyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        def no_generation(*args):
            raise AssertionError(
                "This task must have a verified, source-specific response"
            )

        cls.service = UnifiedChatService(generator=no_generation)

    def ask(self, q, **kwargs):
        return self.service.ask({"question": q, "generate": False, **kwargs})

    def test_natural_model_switches_use_requested_pipeline(self):
        cases = [
            ("Switch to own history and show the forecast", "history"),
            ("Show the forecast without world context", "cross_source"),
            ("Use shared fashion evidence for the outlook", "cross_source"),
            ("Show the forecast with economic context", "context"),
        ]
        first = self.ask("Couture outlook")
        for q, approach in cases:
            r = self.ask(q, session_id=first["session_id"])
            self.assertEqual(r["context"]["approach"], approach, q)
            self.assertEqual(r["mode"], "calculated")
            self.assertIn(
                "-" + approach + "-assessment",
                r["answer"]["paragraphs"][0]["sources"][-1],
            )
            assessment = self.service.assessments["us_directions:couture", 1, approach]
            self.assertIn(
                f'{assessment["prediction"]:.1f}', r["answer"]["paragraphs"][0]["text"]
            )

    def test_unsupported_month_horizons_are_not_replaced(self):
        for n in ["two", "2", "four", "9", "12"]:
            r = self.ask(f"What is the {n}-month outlook?")
            self.assertTrue(r["answer"]["abstained"], n)
            self.assertIn("not substituted", r["answer"]["paragraphs"][0]["text"])
        self.assertEqual(
            requested_horizon("Was this trained on 61 months of data?"), None
        )
        self.assertEqual(requested_horizon("Use the last 12 months of history"), None)

    def test_definitions_follow_the_requested_measurement_not_dropdown(self):
        r = self.ask(
            "What does the Google Trends index mean?",
            context={"style_id": "combined_outfits:clothing_pattern:3"},
        )
        self.assertEqual(
            r["answer"]["paragraphs"][0]["sources"], ["unified-search-scale"]
        )
        self.assertIn("0 to 100", r["answer"]["paragraphs"][0]["text"])
        self.assertEqual(r["measurement_notes"], [])
        r = self.ask(
            "What do outfit percentage points mean?",
            context={"style_id": "us_directions:couture"},
        )
        self.assertEqual(
            r["answer"]["paragraphs"][0]["sources"], ["unified-outfit-scale"]
        )

    def test_punctuated_us_is_not_international(self):
        r = self.ask(
            "Show the U.S. floral outlook",
            context={"style_id": "combined_outfits:clothing_pattern:3"},
        )
        self.assertEqual(
            r["context"]["style_ids"], ["combined_outfits:clothing_pattern:3"]
        )
        self.assertTrue(all(s["cohort"] != "barcelona_outfits" for s in r["sources"]))

    def test_single_year_comparison_uses_only_requested_year(self):
        r = self.ask("Compare mini and maxi skirts in 2008")
        self.assertEqual(r["mode"], "calculated")
        self.assertFalse(r["answer"]["abstained"])
        self.assertEqual(len(r["answer"]["paragraphs"]), 2)
        text = " ".join(p["text"] for p in r["answer"]["paragraphs"])
        self.assertIn("0.1", text)
        self.assertIn("0.6", text)
        self.assertNotIn("2024", text)
        self.assertNotIn("2025", text)
        self.assertTrue(
            all(s["kind"] == "annual" and s["year"] == "2008" for s in r["sources"])
        )

    def test_no_definition_wall_for_unavailable_forecasts(self):
        r = self.ask("What is the two-month outlook?")
        self.assertEqual(r["measurement_notes"], [])

    def test_unsupported_targets_do_not_turn_into_couture_yearly_history(self):
        r = self.ask("What was the hair outlook in 2008?")
        self.assertTrue(r["answer"]["abstained"])
        self.assertNotIn("Couture", r["answer"]["paragraphs"][0]["text"])
        self.assertEqual(r["measurement_notes"], [])

    def test_short_horizon_followup_is_calculated_and_preserves_model(self):
        first = self.ask("Switch to own history and show the forecast")
        r = self.ask("What about three months?", session_id=first["session_id"])
        self.assertEqual(r["context"]["horizon"], 3)
        self.assertEqual(r["context"]["approach"], "history")
        self.assertEqual(r["mode"], "calculated")
        self.assertIn("3-month estimate", r["answer"]["paragraphs"][0]["text"])

    def test_invalid_requests_fail_cleanly(self):
        for body in [
            None,
            {},
            {"question": 13},
            {"question": " "},
            {"question": "a" * 2001},
        ]:
            with self.assertRaises(ValueError):
                self.service.ask(body)


if __name__ == "__main__":
    unittest.main()
