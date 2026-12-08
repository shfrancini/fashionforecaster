# AI-assisted implementation; see ATTRIBUTION.md.
"""Integrated data, chronological evidence and saved inference checks."""
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import joblib
import numpy as np
from threadpoolctl import threadpool_limits
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from prepare_unified import ROOT, OUT
from fit_unified import shared_matrix, feature_rows
from unified_chat import UnifiedChatService


class UnifiedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.threads = threadpool_limits(limits=1)
        cls.addClassCleanup(cls.threads.restore_original_limits)
        cls.catalog = json.loads((OUT / "catalog.json").read_text())
        cls.shared = shared_matrix(cls.catalog)
        cls.payload = json.loads((ROOT / "web/data/unified-styles.json").read_text())

    def test_sources_dates_units_and_sparse_data(self):
        self.assertEqual(self.catalog["signal_count"], 57)
        self.assertEqual(len({d["id"] for d in self.catalog["definitions"]}), 57)
        for source in self.catalog["sources"]:
            self.assertEqual(
                hashlib.sha256((ROOT / source["file"]).read_bytes()).hexdigest(),
                source["sha256"],
            )
        c = self.catalog["cohorts"]
        self.assertEqual(c["us_hemlines"]["audit"]["last_month"], "2024-12-01")
        self.assertEqual(c["us_directions"]["audit"]["last_month"], "2026-01-01")
        self.assertEqual(c["us_denim"]["audit"]["last_month"], "2026-11-01")
        for cohort in c.values():
            for _, part in pd.DataFrame(cohort["observations"]).groupby("style_id"):
                months = pd.to_datetime(part.month).sort_values()
                self.assertEqual(
                    len(months),
                    len(pd.date_range(months.min(), months.max(), freq="MS")),
                )
        second = next(
            d
            for d in self.catalog["definitions"]
            if d["category"] == "Secondhand Fashion"
        )
        self.assertGreater(second["zero_fraction"], 0.8)
        self.assertTrue(
            all(r["person_instances"] is None for r in c["us_hemlines"]["observations"])
        )
        # The two outfit sources remain separate, retaining their real row counts.
        self.assertEqual(
            self.catalog["search_feature_cohorts"]["us_outfits"]["audit"][
                "n_person_instances"
            ],
            1807,
        )
        self.assertEqual(
            self.catalog["search_feature_cohorts"]["barcelona_outfits"]["audit"][
                "n_person_instances"
            ],
            96965,
        )

    def test_future_source_changes_cannot_change_past_features(self):
        cohort = self.catalog["cohorts"]["us_hemlines"]
        origin = pd.Timestamp("2016-05-01")
        original = [
            r
            for r in feature_rows(cohort, self.shared, 3, "context")
            if r["origin"] == origin
        ]
        changed = self.shared.copy()
        changed.loc[changed.index > origin] = 99.0
        revised = json.loads(json.dumps(cohort))
        for row in revised["observations"]:
            if row["month"] > str(origin.date()):
                row["share_pct"] = 99.0
        for row in revised["macro"]:
            if row["month"][:10] > str(origin.date()):
                for key in row:
                    if key != "month":
                        row[key] = 999.0
        actual = [
            r
            for r in feature_rows(revised, changed, 3, "context")
            if r["origin"] == origin
        ]
        np.testing.assert_allclose(
            [r["x"] for r in original], [r["x"] for r in actual], equal_nan=True
        )
        self.assertTrue(
            all(
                r["latest_external_month"] == pd.Timestamp("2016-03-01")
                for r in original
            )
        )

    def test_saved_models_reproduce_forecasts_and_observed_cutoffs(self):
        for key, cohort in self.catalog["cohorts"].items():
            pred = pd.read_csv(
                OUT / key / "predictions.csv",
                parse_dates=["origin", "target", "max_training_target"],
            )
            known = pred[pred.max_training_target.notna()]
            self.assertTrue((known.max_training_target <= known.origin).all())
            future = pred[pred.block == "future"]
            self.assertTrue(future.actual.isna().all())
            test = pred[pred.block == "test"]
            self.assertTrue(
                (test.target >= pd.Timestamp(cohort["audit"]["test_start"])).all()
            )
            bundles = list((ROOT / "models/unified" / key).glob("*.joblib"))
            self.assertEqual(len(bundles), 12)
            for p in bundles:
                b = joblib.load(p)
                rows = [
                    r
                    for r in feature_rows(
                        cohort,
                        (
                            shared_matrix(
                                {"cohorts": self.catalog["search_feature_cohorts"]}
                            ).reindex(columns=b["shared_ids"])
                            if key != "combined_outfits"
                            else self.shared.reindex(columns=b["shared_ids"])
                        ),
                        b["horizon"],
                        b["features"],
                    )
                    if r["origin"] == pd.Timestamp(cohort["audit"]["last_month"])
                ]
                values = np.clip(
                    b["pipeline"].predict(np.array([r["x"] for r in rows]))
                    + np.array([r["current"] for r in rows]),
                    0,
                    100,
                )
                family = p.stem.split("_", 1)[1].removesuffix("_" + b["features"])
                method = family + ":" + b["features"]
                expected = (
                    future[(future.horizon == b["horizon"]) & (future.method == method)]
                    .set_index("style_id")
                    .loc[[r["style_id"] for r in rows]]
                    .prediction
                )
                np.testing.assert_allclose(values, expected, rtol=1e-8, atol=1e-8)

    def test_chat_compares_styles_years_units_and_coverage(self):
        service = UnifiedChatService()
        context = service.resolve(
            "Compare mini and maxi skirts in 2008 and three months from the cutoff",
            {},
            {},
        )
        self.assertEqual(
            set(context["style_ids"]),
            {"us_hemlines:mini_skirt", "us_hemlines:maxi_skirt"},
        )
        self.assertEqual(context["horizon"], 3)
        self.assertEqual(context["study"], "unified")
        sources = service.retrieve(
            "Compare mini and maxi skirts in 2008 and their reliability", context
        )
        text = " ".join(r["text"] for r in sources)
        self.assertIn("In 2008, 12 measured months", text)
        self.assertIn("index points", text)
        self.assertIn("2025-03", text)
        self.assertNotIn("annotated share", text)
        for source in sources:
            self.assertTrue((ROOT / source["path"]).exists(), source["path"])
        us = service.resolve(
            "floral clothing outlook",
            {"style_id": "combined_outfits:clothing_pattern:3"},
            {},
        )
        self.assertEqual(us["style_ids"], ["combined_outfits:clothing_pattern:3"])
        international = service.resolve("Barcelona floral outlook", {}, {})
        self.assertEqual(
            international["style_ids"], ["combined_outfits:clothing_pattern:3"]
        )
        with patch(
            "broad_chat.configuration",
            return_value={"provider": "none", "model": "", "api_key": ""},
        ):
            r = service.ask({"question": "How much data does this tool include?"})
            self.assertTrue(any(s["kind"] == "catalog" for s in r["sources"]))
            self.assertIn("different coverage", r["notice"])

    def test_improvement_answers_do_not_mix_style_and_cohort_errors(self):
        def unexpected_generation(*args):
            raise AssertionError(
                "Numerical improvement comparisons must use paired saved errors"
            )

        service = UnifiedChatService(generator=unexpected_generation)
        r = service.ask(
            {
                "question": "Does adding economic context improve this forecast compared with shared fashion evidence?",
                "context": {
                    "style_id": "us_hemlines:mini_skirt",
                    "horizon": 3,
                    "approach": "context",
                },
            }
        )
        self.assertEqual(r["mode"], "calculated")
        self.assertEqual(len(r["answer"]["paragraphs"]), 1)
        paragraph = r["answer"]["paragraphs"][0]
        self.assertIn("For Mini Skirt", paragraph["text"])
        self.assertIn("same held-out dates", paragraph["text"])
        self.assertEqual(
            paragraph["sources"], ["unified-us_hemlines:mini_skirt-comparison-3"]
        )
        cited = next(s for s in r["sources"] if s["id"] == paragraph["sources"][0])
        self.assertEqual(cited["style_id"], "us_hemlines:mini_skirt")
        self.assertIn("per-signal comparisons", cited["text"])

    def test_dated_comparisons_use_the_requested_years(self):
        service = UnifiedChatService(
            generator=lambda *args: self.fail("Year comparison must be calculated")
        )
        r = service.ask(
            {
                "question": "How did couture change between 2008 and 2010, and what is its three-month outlook?",
                "context": {
                    "style_id": "us_directions:couture",
                    "horizon": 3,
                    "approach": "context",
                },
            }
        )
        text = r["answer"]["paragraphs"][0]["text"]
        self.assertEqual(r["mode"], "calculated")
        self.assertIn("fell by 0.3 index points", text)
        self.assertIn("2026-04", text)
        self.assertIn("54.2", text)
        self.assertNotIn("decrease of 1.4", text)

    def test_context_explanation_does_not_invent_causal_influence(self):
        service = UnifiedChatService(
            generator=lambda *args: self.fail(
                "Context mechanisms must use verified configuration"
            )
        )
        r = service.ask(
            {
                "question": "What can the economic and geopolitical inputs tell us about couture trends?",
                "context": {
                    "style_id": "us_directions:couture",
                    "horizon": 3,
                    "approach": "context",
                },
            }
        )
        self.assertEqual(r["mode"], "calculated")
        self.assertIn("do not establish", r["answer"]["paragraphs"][0]["text"])
        self.assertIn("lagged two months", r["answer"]["paragraphs"][0]["text"])
        self.assertEqual(
            r["answer"]["paragraphs"][0]["sources"], ["unified-us_directions-world"]
        )

    def test_training_duration_question_uses_evaluation_scope_not_generation(self):
        service = UnifiedChatService(
            generator=lambda *args: self.fail(
                "Training scope must use verified metadata"
            )
        )
        r = service.ask(
            {
                "question": "Was this model trained on 61 months of data?",
                "context": {
                    "style_id": "us_directions:couture",
                    "horizon": 1,
                    "approach": "context",
                },
            }
        )
        self.assertEqual(r["mode"], "calculated")
        self.assertIn("61 target months", r["answer"]["paragraphs"][0]["text"])
        self.assertIn("not the training duration", r["answer"]["paragraphs"][0]["text"])
        self.assertEqual(
            r["answer"]["paragraphs"][0]["sources"],
            ["unified-us_directions:couture-1-context"],
        )


if __name__ == "__main__":
    unittest.main()
