# AI-assisted implementation; see ATTRIBUTION.md.
"""Current chat lifecycle and submission-evidence regressions."""
import json
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from unified_chat import UnifiedChatService


class CurrentConversationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.service = UnifiedChatService()

    def ask(self, question, **kwargs):
        return self.service.ask({"question": question, "generate": False, **kwargs})

    def test_followup_preserves_style_and_changes_horizon(self):
        first = self.ask(
            "What is the couture outlook?",
            context={"style_id": "us_directions:couture", "horizon": 1},
        )
        second = self.ask("And in three months?", session_id=first["session_id"])
        self.assertEqual(second["context"]["style_ids"], ["us_directions:couture"])
        self.assertEqual(second["context"]["horizon"], 3)
        outlooks = [s for s in second["sources"] if s["kind"] == "outlook"]
        self.assertEqual(len(outlooks), 1)
        self.assertEqual(outlooks[0]["horizon"], 3)
        self.assertEqual(second["turn"], 2)

    def test_style_and_geography_change_does_not_reuse_old_outlook(self):
        first = self.ask("Couture outlook")
        second = self.ask("Barcelona floral outlook", session_id=first["session_id"])
        expected = "combined_outfits:clothing_pattern:3"
        self.assertEqual(second["context"]["style_ids"], [expected])
        self.assertTrue(
            all(
                s["style_id"] == expected
                for s in second["sources"]
                if s["kind"] in ["movement", "outlook"]
            )
        )
        third = self.ask("And in three months?", session_id=first["session_id"])
        self.assertEqual(third["context"]["style_ids"], [expected])

    def test_sessions_are_independent_and_clear_removes_history(self):
        first = self.ask("Couture outlook")
        other = self.ask("Mini skirt outlook")
        self.assertNotEqual(first["session_id"], other["session_id"])
        again = self.ask("And in three months?", session_id=first["session_id"])
        self.assertEqual(again["context"]["style_ids"], ["us_directions:couture"])
        self.service.clear(first["session_id"])
        reset = self.ask("What is the outlook?", session_id=first["session_id"])
        self.assertNotEqual(reset["session_id"], first["session_id"])
        self.assertEqual(reset["turn"], 1)

    def test_history_bound_and_expiry(self):
        first = self.ask("Couture outlook")
        for _ in range(12):
            self.ask("What is its outlook?", session_id=first["session_id"])
        session = self.service.sessions[first["session_id"]]
        self.assertLessEqual(len(session["messages"]), 8)
        self.assertLessEqual(sum(len(m["content"]) for m in session["messages"]), 14000)
        session["updated"] = time.time() - 7201
        expired = self.ask("What is its outlook?", session_id=first["session_id"])
        self.assertNotEqual(expired["session_id"], first["session_id"])
        self.assertEqual(expired["turn"], 1)


if __name__ == "__main__":
    unittest.main()
