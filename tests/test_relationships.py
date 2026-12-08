# AI-assisted implementation; see ATTRIBUTION.md.
"""Independent synthetic checks of exploratory relationship calculations."""
import sys
import json
import unittest
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from relationship_evidence import analyze_pair, adjust_bh, answer, ROOT


def series(x, y, skip=()):
    dates = [f"{2000+i//12}-{i%12+1:02d}-01" for i in range(len(x))]
    observed = [
        {"month": d, "share_pct": float(v)}
        for i, (d, v) in enumerate(zip(dates, x))
        if i not in skip
    ]
    macro = {d: {"test": float(v)} for d, v in zip(dates, y)}
    return observed, macro


class Relationships(unittest.TestCase):
    def test_shared_linear_trend_is_not_adjusted_evidence(self):
        x = np.arange(120, dtype=float)
        r = analyze_pair(*series(x, 3 * x + 5), "test")
        self.assertAlmostEqual(r["raw_r"], 1)
        self.assertIsNone(r["adjusted_r"])

    def test_inverse_changes_are_recovered_with_sign(self):
        rng = np.random.default_rng(42)
        x = np.cumsum(rng.normal(size=120))
        y = -2 * x
        r = analyze_pair(*series(x, y), "test")
        self.assertAlmostEqual(r["adjusted_r"], -1)
        self.assertTrue(r["stable"])
        self.assertLess(r["shift_p"], 0.02)

    def test_half_period_check_rejects_a_sign_reversal(self):
        rng = np.random.default_rng(7)
        dx = rng.normal(size=144)
        dy = dx.copy()
        dy[72:] *= -1
        x = np.cumsum(dx)
        y = np.cumsum(dy)
        r = analyze_pair(*series(x, y), "test")
        self.assertGreater(r["first_half_r"], 0.9)
        self.assertLess(r["second_half_r"], -0.9)
        self.assertFalse(r["stable"])

    def test_gaps_not_differenced_and_short_series_excluded(self):
        x = np.arange(60.0) ** 2
        r = analyze_pair(*series(x, x, skip=(20,)), "test")
        self.assertEqual(r["n_changes"], 57)
        r = analyze_pair(*series(x[:30], x[:30]), "test")
        self.assertIsNone(r["adjusted_r"])

    def test_multiple_comparison_correction_known_values(self):
        rows = [{"shift_p": p, "stable": True} for p in [0.01, 0.04, 0.03, None]]
        adjust_bh(rows)
        self.assertAlmostEqual(rows[0]["q"], 0.03)
        self.assertAlmostEqual(rows[1]["q"], 0.04)
        self.assertAlmostEqual(rows[2]["q"], 0.04)
        self.assertIsNone(rows[3]["q"])

    def test_saved_evidence_scopes_counts_and_exclusions(self):
        e = json.loads((ROOT / "web/data/relationship-evidence.json").read_text())
        self.assertEqual(e["total_pairs"], len(e["records"]))
        self.assertEqual(
            e["tested_pairs"], sum(r["adjusted_r"] is not None for r in e["records"])
        )
        self.assertEqual(
            {r["cohort"] for r in e["records"]},
            {"combined_outfits", "us_directions", "us_hemlines", "us_denim"},
        )
        text = " ".join(
            answer(
                e,
                "Overall which fashion item has strongest correlation to economic conditions?",
            )
        )
        self.assertIn("robust winner", text)
        self.assertIn("adjusted q", text)
        self.assertIsNone(answer(e, "Which war caused this correlation in 2014?"))


if __name__ == "__main__":
    unittest.main()
