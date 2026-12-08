# AI-assisted implementation; see ATTRIBUTION.md.
"""Check the measured tuning evidence and unchanged saved application models."""
import json
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from metrics import score
from tune_unified import OUT, compare, protected_hashes


class TuningEvidenceTests(unittest.TestCase):
    def test_three_settings_have_matching_validation_targets_and_real_scores(self):
        dest = OUT / "supplementary"
        trials = pd.read_csv(dest / "expanded_ridge_tuning.csv")
        records = pd.read_csv(dest / "expanded_ridge_predictions.csv")
        catalog = json.loads((OUT / "catalog.json").read_text())
        self.assertEqual(len(trials), 72)
        for (cohort, horizon, features), group in trials.groupby(
            ["cohort", "horizon", "features"]
        ):
            self.assertEqual(set(group.alpha), {1, 10, 100})
            self.assertEqual(group.tuning_origins.nunique(), 1)
            self.assertEqual(group.selected_in_experiment.sum(), 1)
            self.assertEqual(
                group.loc[group.MAE.idxmin(), "alpha"],
                group.loc[group.selected_in_experiment, "alpha"].iloc[0],
            )
            expected = None
            for row in group.itertuples():
                part = records[
                    (records.cohort == cohort)
                    & (records.horizon == horizon)
                    & (records.features == features)
                    & (records.alpha == row.alpha)
                ]
                keys = set(zip(part.style_id, part.origin, part.target))
                if expected is None:
                    expected = keys
                self.assertEqual(keys, expected)
                self.assertEqual(len(keys), len(part))
                audit = catalog["cohorts"][cohort]["audit"]
                self.assertTrue((part.target >= audit["validation_start"]).all())
                self.assertTrue((part.target <= audit["validation_end"]).all())
                self.assertTrue((part.target < audit["test_start"]).all())
                self.assertTrue((part.max_training_target <= part.origin).all())
                for name, value in score(part.to_dict("records")).items():
                    self.assertAlmostEqual(value, getattr(row, name), places=9)
                if row.alpha in (10, 100):
                    old = pd.read_csv(OUT / cohort / "validation_trials.csv")
                    match = old[
                        (old.horizon == horizon)
                        & (old.features == features)
                        & (old.family == "ridge")
                        & (old.param == row.alpha)
                    ]
                    np.testing.assert_allclose(match.MAE.iloc[0], row.MAE, atol=1e-9)

    def test_saved_models_and_browser_evidence_are_unchanged(self):
        manifest = json.loads(
            (OUT / "supplementary/expanded_ridge_manifest.json").read_text()
        )
        self.assertEqual(manifest["protected_artifacts"], protected_hashes())
        self.assertFalse(manifest["test_outcomes_used_for_scoring_or_selection"])

    def test_two_settings_are_rejected(self):
        with self.assertRaises(ValueError):
            compare(
                [], pd.Timestamp("2018-01-01"), pd.Timestamp("2020-12-01"), (10, 100)
            )


if __name__ == "__main__":
    unittest.main()
