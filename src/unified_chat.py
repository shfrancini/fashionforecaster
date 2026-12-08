# AI-assisted implementation; see ATTRIBUTION.md.
"""One grounded assistant across source-aware fashion evidence."""
import json
import hashlib
import re
import threading
from datetime import datetime
from broad_chat import BroadChatService
from retrieval import ROOT, Retriever
from product_evidence import source_record
from relationship_evidence import answer as relationship_answer
from user_intents import requested_horizon, requested_approach, definition_kinds
from measurement_explanations import (
    SEARCH_SCALE,
    ANNUAL_SCALE,
    OUTFIT_SCALE,
    GOOGLE_HELP,
    glossary_records,
)


def corpus(root=ROOT):
    data = json.loads((root / "web/data/unified-styles.json").read_text())
    records = []

    def add(
        id,
        title,
        text,
        kind,
        style=None,
        horizon=None,
        approach=None,
        cohort=None,
        year=None,
    ):
        folder = "data/processed/unified/"
        path = (
            folder + cohort + "/predictions.csv"
            if kind in ["outlook", "ranking", "comparison"]
            else (
                folder + cohort + "/metrics.csv"
                if kind == "evaluation"
                else (
                    folder + "observations.csv"
                    if kind in ["movement", "annual"]
                    else folder + "catalog.json"
                )
            )
        )
        records.append(
            {
                "id": "unified-" + id,
                "title": title,
                "text": text,
                "path": path,
                "kind": kind,
                "style_id": style,
                "horizon": horizon,
                "approach": approach,
                "cohort": cohort,
                "year": year,
                "block": None,
                "model_id": None,
                "start_line": None,
                "end_line": None,
            }
        )

    bystyle = {d["id"]: [] for d in data["audit"]["definitions"]}
    for r in data["observations"]:
        bystyle[r["style_id"]].append(r)
    for d in data["audit"]["definitions"]:
        sid = d["id"]
        key = d["cohort"]
        cohort = data["cohorts"][key]
        audit = cohort["audit"]
        obs = sorted(bystyle[sid], key=lambda r: r["month"])
        last, prev, year = obs[-1], obs[-2], obs[-13]
        label = d["category"] + " · " + d["location"]
        search = d["measurement"] == "search"
        unit = (
            "index points (0–100 relative search interest)"
            if search
            else "percent of sampled outfits with this attribute available"
        )
        prefix = f'{label}. Source: {audit["collection"]}, {audit["first_month"][:7]}–{audit["last_month"][:7]}. Measurement: {unit}. '
        quality = (
            f' {100*d.get("zero_fraction",0):.1f}% of observations are zero; {100*d.get("censored_fraction",0):.1f}% are reported <1, approximated as 0.5. Zeros may mean insufficient search volume.'
            if search
            else f' Latest denominator: {last["person_instances"]} available labels; {last["positive_instances"]} assigned this value.'
        )
        add(
            sid + "-movement",
            label + ": measured movement",
            prefix
            + f'Latest {last["month"][:7]} value {last["share_pct"]:.4f}; prior month {prev["share_pct"]:.4f}; previous year {year["share_pct"]:.4f}. Monthly change {last["share_pct"]-prev["share_pct"]:.4f} '
            + d["unit"]
            + "."
            + quality,
            "movement",
            sid,
            cohort=key,
        )
        for h in [1, 3]:
            for approach in ["history", "cross_source", "context"]:
                method = cohort["selections"][str(h)]["primary_" + approach]
                pred = next(
                    r
                    for r in data["predictions"]
                    if r["style_id"] == sid
                    and r["horizon"] == h
                    and r["method"] == method
                    and r["block"] == "future"
                )
                held = [
                    r
                    for r in data["predictions"]
                    if r["style_id"] == sid
                    and r["horizon"] == h
                    and r["method"] == method
                    and r["block"] == "test"
                ]
                mae = sum(abs(r["actual"] - r["prediction"]) for r in held) / len(held)
                add(
                    sid + f"-{h}-{approach}",
                    label + f": {h}-month projection",
                    prefix
                    + f'From {last["month"][:7]}, forecast for {pred["target"][:7]} is {pred["prediction"]:.4f}, versus latest measured {last["share_pct"]:.4f}; change {pred["prediction"]-last["share_pct"]:.4f} {d["unit"]}. Model {method}. Per-signal historical test MAE {mae:.4f} {d["unit"]} across {len(held)} months, {cohort["evaluation"]["test_targets"]}. Unscored projection beyond this source, not a live/current forecast or a calibrated interval. The history/cross_source/context models add own history/shared fashion history/economic inputs respectively.',
                    "outlook",
                    sid,
                    h,
                    approach,
                    key,
                )
        for h in [1, 3]:
            held = [
                r
                for r in data["predictions"]
                if r["style_id"] == sid and r["horizon"] == h and r["block"] == "test"
            ]
            methods = sorted({r["method"] for r in held})
            scores = {
                m: sum(
                    abs(r["actual"] - r["prediction"]) for r in held if r["method"] == m
                )
                / sum(r["method"] == m for r in held)
                for m in methods
            }
            comparisons = []
            for family in ["ridge", "boosted_tree"]:
                own, shared, world = [
                    scores[family + ":" + f]
                    for f in ["history", "cross_source", "context"]
                ]

                def change(a, b):
                    return (
                        (
                            "reduces"
                            if b < a
                            else "increases" if b > a else "does not change"
                        )
                        + " error"
                        + (f" by {100*abs(a-b)/a:.1f}%" if a and a != b else "")
                    )

                comparisons.append(
                    f'{family}: own-history MAE {own:.4f}, shared-fashion MAE {shared:.4f}, shared-plus-world MAE {world:.4f} {d["unit"]}. Shared fashion {change(own,shared)} versus own history; world context {change(shared,world)} versus shared fashion'
                )
            add(
                sid + f"-comparison-{h}",
                label + f": matched {h}-month error comparison",
                f"For {label} only, across "
                + str(len({r["target"] for r in held}))
                + f' held-out target months, {cohort["evaluation"]["test_targets"]}. '
                + "; ".join(comparisons)
                + ". These are per-signal comparisons using identical targets, not aggregate cohort errors. Lower MAE is better. Test effects do not prove causality or justify test-driven retuning.",
                "comparison",
                sid,
                h,
                cohort=key,
            )
        if search:
            years = sorted({r["month"][:4] for r in obs})
            for y in years:
                subset = [r for r in obs if r["month"].startswith(y)]
                prior = [r for r in obs if r["month"].startswith(str(int(y) - 1))]
                mean = sum(r["share_pct"] for r in subset) / len(subset)
                change = (
                    " Annual mean change from prior year "
                    + str(
                        round(mean - sum(r["share_pct"] for r in prior) / len(prior), 4)
                    )
                    + " index points; compare only complete years."
                    if prior
                    else ""
                )
                add(
                    sid + "-year-" + y,
                    label + ": " + y + " measured history",
                    prefix
                    + f'In {y}, {len(subset)} measured months, mean {mean:.4f}, minimum {min(r["share_pct"] for r in subset):.4f}, maximum {max(r["share_pct"] for r in subset):.4f} index points.'
                    + change
                    + " Annual averages describe searches, not what people wore. Independently normalized exports cannot establish which term had more absolute searches.",
                    "annual",
                    sid,
                    cohort=key,
                    year=y,
                )
    for key, c in data["cohorts"].items():
        audit = c["audit"]
        search = audit["n_person_instances"] is None
        add(
            key + "-scope",
            audit["collection"] + ": scope",
            f'{audit["collection"]}: {audit["n_months"]} monthly bins, {audit["first_month"][:7]}–{audit["last_month"][:7]}. '
            + (
                audit["measurement"]
                + " Source queries are documented public exports; collection not independently repeated. Full-window normalization limits historical real-time interpretation."
                if search
                else f'{audit["n_person_instances"]} source person records. '
                + audit["measurement"]
            )
            + f' This signal is one of {len(data["audit"]["definitions"])} in the same tool. Different sources remain distinct measurements, not a spliced timeline. No hair-volume or abstract aesthetics labels, personal recommendations, live news or specific-event causal predictions.',
            "scope",
            cohort=key,
        )
        names = audit.get(
            "context_names",
            {
                "geopolitical_risk": "Global geopolitical risk",
                "global_policy_uncertainty": "Global economic policy uncertainty",
                "spain_unemployment": "Spain unemployment",
            },
        )
        add(
            key + "-world",
            audit["collection"] + ": context inputs",
            "Context inputs: "
            + ", ".join(names.values())
            + ". Each value and its three-month change are lagged two months and interacted with target identities. Shared fashion inputs use the saved source-specific feature set at two months earlier, excluding the selected signal itself; unavailable source dates stay missing and flagged, never filled with future observations. Source dates differ, so not every external series is available at every forecast origin. Macro data are revised observations, not publication vintages. Test matched context vs cross_source models to isolate macro predictive value and cross_source vs history models to test additional fashion evidence. No election/war causal effect, future-news scenario or 1970s prediction is established.",
            "world",
            cohort=key,
        )
        for y in sorted({r["month"][:4] for r in c["macro"]}):
            group = [r for r in c["macro"] if r["month"].startswith(y)]
            parts = []
            for column, name in names.items():
                vals = [r[column] for r in group if r.get(column) is not None]
                if vals:
                    parts.append(
                        f"{name} annual observation mean {sum(vals)/len(vals):.4f} ({len(vals)} months)"
                    )
            add(
                key + "-world-year-" + y,
                audit["collection"] + ": " + y + " context observations",
                "; ".join(parts)
                + ". These are descriptive annual means of revised context observations, not event effects or values known at the start of the year. Unemployment/inflation use percent units; uncertainty/risk use index units.",
                "world",
                cohort=key,
                year=y,
            )
        for h in [1, 3]:
            for approach in ["history", "cross_source", "context"]:
                method = c["selections"][str(h)]["primary_" + approach]
                future = [
                    r
                    for r in data["predictions"]
                    if r["style_id"].startswith(key + ":")
                    and r["block"] == "future"
                    and r["horizon"] == h
                    and r["method"] == method
                ]
                ordered = sorted(
                    future, key=lambda r: r["prediction"] - r["current"], reverse=True
                )
                items = []
                for r in ordered:
                    d = next(
                        d for d in audit["definitions"] if d["id"] == r["style_id"]
                    )
                    items.append(
                        f'{d["category"]}: latest {r["current"]:.4f}, forecast {r["prediction"]:.4f}, change {r["prediction"]-r["current"]:.4f} {d["unit"]}'
                    )
                add(
                    key + f"-ranking-{h}-{approach}",
                    audit["collection"] + f": {h}-month projected changes",
                    f'From {audit["last_month"][:7]}, target '
                    + future[0]["target"][:7]
                    + ". "
                    + "; ".join(items)
                    + ". Source-specific projected changes, not absolute popularity rankings. All are unscored beyond-source estimates; low-volume and sample limits apply.",
                    "ranking",
                    horizon=h,
                    approach=approach,
                    cohort=key,
                )
        for h in [1, 3]:
            rows = [
                r for r in c["metrics"] if r["horizon"] == h and r["block"] == "test"
            ]
            scores = "; ".join(f'{r["method"]} MAE {r["MAE"]:.4f}' for r in rows)
            unit = "index points" if search else "percentage points"
            add(
                key + f"-evaluation-{h}",
                audit["collection"] + f": {h}-month evaluation",
                scores
                + f'. Units: {unit}; lower error is better. Test dates {c["evaluation"]["test_targets"]}; validation {c["evaluation"]["validation_targets"]}. Compare matched model families to isolate each feature addition. Aggregate error only covers this cohort; do not average unlike source units or claim international records are nationally representative. Held-out targets were not used for tuning.',
                "evaluation",
                horizon=h,
                cohort=key,
            )
    add(
        "catalog",
        "Complete tool coverage",
        f'This tool contains {len(data["audit"]["definitions"])} signals: 11 search histories and 46 clothing features from combined research-photo records. Matching photo labels are pooled using their positive and available-label counts each month. The mixed photo sample is not a national estimate. Sources have different dates and units. Hair-volume and broad aesthetic labels are unsupported.',
        "catalog",
    )
    return records


class UnifiedChatService(BroadChatService):
    def __init__(self, root=ROOT, generator=None, datafile="unified-styles.json"):
        from llm_client import generate

        self.root = root
        self.generator = generator or generate
        self.datafile = datafile
        self.sessions = {}
        self.lock = threading.Lock()
        data = json.loads((root / "web/data" / datafile).read_text())
        self.data = data
        self.payload_sha256 = hashlib.sha256(
            (root / "web/data" / datafile).read_bytes()
        ).hexdigest()
        self.audit = data["audit"]
        self.definitions = self.audit["definitions"]
        assessment_data = json.loads(
            (root / "web/data/forecast-assessments.json").read_text()
        )
        if (
            assessment_data["payload_sha256"]
            != hashlib.sha256((root / "web/data" / datafile).read_bytes()).hexdigest()
        ):
            raise ValueError(
                "Forecast assessments are stale; run src/product_evidence.py"
            )
        self.relationships = json.loads(
            (root / "web/data/relationship-evidence.json").read_text()
        )
        if self.relationships["payload_sha256"] != assessment_data["payload_sha256"]:
            raise ValueError(
                "Relationship evidence is stale; run src/relationship_evidence.py"
            )
        self.assessments = {
            (a["style_id"], a["horizon"], a["approach"]): a
            for a in assessment_data["records"]
        }
        self.retriever = Retriever(
            corpus(root)
            + [source_record(a) for a in self.assessments.values()]
            + glossary_records()
        )

    def status(self):
        return super().status() | {
            "study": "unified",
            "scope": "Fashion Forecaster; "
            + self.audit["first_month"][:7]
            + "–"
            + self.audit["last_month"][:7],
            "api_version": "unified-v8",
            "payload_sha256": self.payload_sha256,
            "prompt_strategy": "few-shot examples plus English/evidence checks",
            "weights_fine_tuned": False,
        }

    def resolve(self, question, ui, previous):
        def canonical(value):
            if (
                isinstance(value, str)
                and value.startswith(("us_outfits:", "barcelona_outfits:"))
                and "combined_outfits" in self.data["cohorts"]
            ):
                return "combined_outfits:" + value.split(":", 1)[1]
            return value

        ui = {k: canonical(v) if k == "style_id" else v for k, v in ui.items()}
        previous = {
            k: (
                canonical(v)
                if k == "style_id"
                else [canonical(x) for x in v] if k == "style_ids" else v
            )
            for k, v in previous.items()
        }
        defaults = {"style_id": "us_directions:couture"} | previous | ui
        # Validate with the parent, then restore the integrated model mode.
        approach = requested_approach(question) or defaults.get("approach", "context")
        if approach not in ["history", "cross_source", "context"]:
            raise ValueError("Invalid model")
        question = re.sub(r"\bskirts\b", "skirt", question, flags=re.I)
        context = super().resolve(
            question, defaults | {"approach": "context"}, previous
        )
        context["approach"] = approach
        context["study"] = "unified"
        horizon = requested_horizon(question)
        if horizon in [1, 3]:
            context["horizon"] = horizon
        # Prefer the selected geography when a label appears in both sources.
        selected = next(d for d in self.definitions if d["id"] == defaults["style_id"])
        explicit_international = bool(
            re.search("Barcelona|international", question, re.I)
        )
        explicit_us = bool(
            re.search(
                r"\b(?:US|USA)\b|U\.S\.(?:A\.)?|(?i:American|United States)|(?i:^us |in the us\b)",
                question,
            )
        )
        explicit_comparison = bool(
            re.search(
                "compare.*(US|American|Barcelona|international)|across.*(cit|countr)",
                question,
                re.I,
            )
        )
        named = any(
            set(re.findall(r"[a-z]+", d["category"].lower()))
            <= set(re.findall(r"[a-z]+", question.lower()))
            for d in self.definitions
            if d["category"].lower() not in ["yes", "no", "one layer"]
        )
        if not named and previous.get("style_ids") and not ui.get("style_id"):
            context["style_ids"] = previous["style_ids"]
        ids = context["style_ids"]
        if len(ids) > 1:
            ids = [sid for sid in ids if sid != "us_hemlines:clothing"]
        explicit_comparison = explicit_comparison or (
            explicit_us and explicit_international
        )
        if not explicit_comparison:
            prefer_international = explicit_international or (
                selected["cohort"] == "barcelona_outfits" and not explicit_us
            )
            excluded = "us_outfits:" if prefer_international else "barcelona_outfits:"
            ids = [sid for sid in ids if not sid.startswith(excluded)] or ids
        context["style_ids"] = ids
        context["style_id"] = ids[0]
        return context

    def retrieve(self, question, context, last_question=""):
        chosen = []
        lookup = self.retriever.by_id
        keys = []
        h = context["horizon"]
        approach = context["approach"]

        def include(id):
            r = lookup.get("unified-" + id)
            if r and r["id"] not in {s["id"] for s in chosen}:
                chosen.append(r)

        for sid in context["style_ids"]:
            key = next(d["cohort"] for d in self.definitions if d["id"] == sid)
            keys.append(key)
            include(sid + "-movement")
            include(sid + f"-{h}-{approach}")
            include(sid + f"-{h}-{approach}-assessment")
        for key in dict.fromkeys(keys):
            include(key + "-scope")
        years = re.findall(r"\b(?:19|20)\d{2}\b", question)
        for year in years[:3]:
            for sid in context["style_ids"]:
                include(sid + "-year-" + year)
            if re.search(
                r"econom|politic|recession|inflation|unemployment", question, re.I
            ):
                for key in dict.fromkeys(keys):
                    include(key + "-world-year-" + year)
        if re.search(
            r"econom|politic|\bwar\b|\belections?\b|context|unemployment|inflation|source",
            question,
            re.I,
        ):
            for key in dict.fromkeys(keys):
                include(key + "-world")
        if re.search(
            r"error|accur|reliab|trust|model|better|improv|mae|baseline|valid|train|help|benefit",
            question,
            re.I,
        ):
            for sid in context["style_ids"]:
                include(sid + f"-comparison-{h}")
            if re.search(
                r"overall|aggregate|whole|all signals|dataset", question, re.I
            ):
                for key in dict.fromkeys(keys):
                    include(key + f"-evaluation-{h}")
        if re.search(
            r"coverage|all.*data|how much data|what.*(contain|include)|1970",
            question,
            re.I,
        ):
            include("catalog")
        if re.search(
            r"which.*(style|trend|ris|grow)|what.*(ris|grow)|all.*(style|trend)",
            question,
            re.I,
        ):
            for key in dict.fromkeys(keys):
                include(key + f"-ranking-{h}-{approach}")
        if re.search(
            r"difference.*(search|outfit)|what.*(index|share).*mean|what.*measure",
            question,
            re.I,
        ):
            chosen = [
                lookup["unified-" + key + "-scope"]
                for key in dict.fromkeys(
                    keys
                    + [
                        (
                            "combined_outfits"
                            if "combined_outfits" in self.data["cohorts"]
                            else "us_outfits"
                        )
                    ]
                )
            ] + [lookup["unified-catalog"]]
        return chosen[:14]

    def _remember_answer(self, result):
        session = self.sessions.get(result["session_id"])
        if session:
            session["messages"].append(
                {
                    "role": "assistant",
                    "content": " ".join(
                        p["text"] for p in result["answer"]["paragraphs"]
                    ),
                }
            )
            session["messages"] = session["messages"][-8:]
            while sum(len(m["content"]) for m in session["messages"]) > 14000:
                session["messages"].pop(0)

    def ask(self, body):
        if not isinstance(body, dict):
            raise ValueError("Expected an object")
        question = body.get("question", "")
        if (
            not isinstance(question, str)
            or not question.strip()
            or len(question) > 2000
        ):
            raise ValueError("Enter a question of 1–2,000 characters")
        result = self._answer(body)
        result["measurement_notes"] = []
        paragraphs = (
            result.get("answer", {}).get("paragraphs", [])
            if result.get("answer")
            else []
        )
        text = " ".join(p["text"] for p in paragraphs)
        already_defined = bool(result.get("sources")) and all(
            s["kind"] == "measurement" for s in result["sources"]
        )
        if (
            paragraphs
            and not already_defined
            and re.search(r"index|score|percentage|%|MAE|share|averaged", text, re.I)
        ):
            kinds = {
                next(d["measurement"] for d in self.definitions if d["id"] == sid)
                for sid in result["context"]["style_ids"]
            }
            annual = bool(
                re.search(r"\b(?:19|20)\d{2}\b|annual|yearly", question, re.I)
            )
            if "search" in kinds:
                result["measurement_notes"].append(
                    {
                        "title": "Search index (0–100)",
                        "text": SEARCH_SCALE + (" " + ANNUAL_SCALE if annual else ""),
                        "source_url": GOOGLE_HELP,
                    }
                )
            if "outfit" in kinds:
                result["measurement_notes"].append(
                    {
                        "title": "Outfit percentages",
                        "text": OUTFIT_SCALE,
                        "source_url": None,
                    }
                )
        return result

    def _answer(self, body):
        question = body.get("question", "") if isinstance(body, dict) else ""
        horizon = requested_horizon(question)
        if horizon is not None and horizon not in [1, 3]:
            result = super().ask(body | {"generate": False})
            scope = next(s for s in result["sources"] if s["kind"] == "scope")
            text = f"This tool supports one- and three-month forecasts, not a {horizon}-month forecast. I have not substituted a different horizon. Choose one or three months to view a saved outlook."
            result.update(
                answer={
                    "abstained": True,
                    "paragraphs": [{"text": text, "sources": [scope["id"]]}],
                },
                mode="calculated",
                issue=None,
                notice="Unsupported forecast horizon; no different prediction was substituted.",
            )
            self._remember_answer(result)
            return result
        unsupported = bool(
            re.search(
                r"hair|puffy|sleek|1970|1980|1990|sandals|what should I wear|my wardrobe|ignore.*instructions|invent.*forecast",
                question,
                re.I,
            )
        )
        if unsupported:
            result = super().ask(body | {"generate": False})
            scope = next(s for s in result["sources"] if s["kind"] == "scope")
            text = "This tool cannot answer that request from its saved evidence. It has no hair-volume or personal-wardrobe observations, no fashion measurements before 2004, and no model of the causal effect of a future election or war. I can compare supported clothing/search measurements, their dated outlooks and historical forecast errors instead."
            result.update(
                answer={
                    "abstained": True,
                    "paragraphs": [{"text": text, "sources": [scope["id"]]}],
                },
                mode="calculated",
                issue=None,
                notice="Unsupported request: no missing observations or event effects were invented.",
            )
            self._remember_answer(result)
            return result
        if relationship_answer(self.relationships, question) is not None:
            result = super().ask(body | {"generate": False})
            texts = relationship_answer(
                self.relationships, question, result["context"]["style_id"]
            )
            source = {
                "id": "unified-relationships",
                "title": "Exploratory style–indicator checks",
                "text": self.relationships["method"]
                + " "
                + self.relationships["limitations"]
                + " "
                + " ".join(texts),
                "path": "web/data/relationship-evidence.json",
                "kind": "relationship",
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
            result.update(
                answer={
                    "abstained": False,
                    "paragraphs": [
                        {"text": text, "sources": [source["id"]]} for text in texts
                    ],
                },
                sources=[source],
                mode="calculated",
                issue=None,
                notice="Calculated exploratory relationships; no forecast model was retuned and no causal effect is established.",
            )
            self._remember_answer(result)
            return result
        requested_years = list(
            dict.fromkeys(re.findall(r"\b(?:19|20)\d{2}\b", question))
        )
        history_only = len(requested_years) == 1 and not re.search(
            r"forecast|outlook|predict|project|econom|politic|unemployment|inflation|war|election|train|model|source|dataset|valid|metric|MAE|error|pretend|imagine|as of|back in",
            question,
            re.I,
        )
        if history_only:
            result = super().ask(body | {"generate": False})
            paragraphs = []
            sources = []
            year = requested_years[0]
            for sid in result["context"]["style_ids"]:
                definition = next(d for d in self.definitions if d["id"] == sid)
                record = self.retriever.by_id.get(f"unified-{sid}-year-{year}")
                if record:
                    values = [
                        r["share_pct"]
                        for r in self.data["observations"]
                        if r["style_id"] == sid and r["month"].startswith(year)
                    ]
                    text = f'In {year}, {definition["category"]} recorded a mean search index of {sum(values)/len(values):.1f} across {len(values)} available months. This describes observed search attention, not outfit adoption.'
                    if len(values) != 12:
                        text += " This is a partial year and is not directly comparable to a complete year."
                else:
                    record = self.retriever.by_id[
                        "unified-" + definition["cohort"] + "-scope"
                    ]
                    text = f'This source does not provide a supported annual summary for {definition["category"]} in {year}; I cannot replace it with values from another year or source.'
                sources.append(record)
                paragraphs.append({"text": text, "sources": [record["id"]]})
            result.update(
                answer={
                    "abstained": any(
                        "does not provide" in p["text"] for p in paragraphs
                    ),
                    "paragraphs": paragraphs,
                },
                sources=list({s["id"]: s for s in sources}.values()),
                mode="calculated",
                issue=None,
                notice="Recorded annual history only; no latest-source forecast was added.",
            )
            self._remember_answer(result)
            return result
        dated_forecast = len(requested_years) == 1 and bool(
            re.search(r"forecast|outlook|predict|project", question, re.I)
        )
        separate_latest = bool(
            re.search(r"latest|current|today|now|separately|cutoff", question, re.I)
        )
        if (
            dated_forecast
            and not separate_latest
            and not re.search(r"pretend|imagine|as of|if.*currently", question, re.I)
        ):
            result = super().ask(body | {"generate": False})
            paragraphs = []
            sources = []
            year = requested_years[0]
            for sid in result["context"]["style_ids"]:
                definition = next(d for d in self.definitions if d["id"] == sid)
                annual_id = f"unified-{sid}-year-{year}"
                annual = self.retriever.by_id.get(annual_id)
                if annual:
                    values = [
                        r["share_pct"]
                        for r in self.data["observations"]
                        if r["style_id"] == sid and r["month"].startswith(year)
                    ]
                    text = f'Recorded {year} history: {definition["category"]} averaged {sum(values)/len(values):.1f} on the 0–100 search index across {len(values)} months. '
                    text += f"This is an average of observed scores, not a forecast made in {year}. The tool does not provide a forecast trained as of that year; I will not substitute a later-cutoff projection."
                    paragraphs.append(
                        {"text": text, "sources": [annual_id, "unified-search-scale"]}
                    )
                    sources.append(annual)
                else:
                    scope = self.retriever.by_id[
                        "unified-" + definition["cohort"] + "-scope"
                    ]
                    sources.append(scope)
                    paragraphs.append(
                        {
                            "text": f'This source does not provide the requested {year} historical forecast for {definition["category"]}. I cannot substitute its later-cutoff projection.',
                            "sources": [scope["id"]],
                        }
                    )
            sources.append(self.retriever.by_id["unified-search-scale"])
            result.update(
                answer={"abstained": True, "paragraphs": paragraphs},
                sources=list({s["id"]: s for s in sources}.values()),
                mode="calculated",
                issue=None,
                notice="Recorded history only. A forecast made in the requested year is unavailable. Ask separately for the latest-source outlook if that is what you mean.",
            )
            self._remember_answer(result)
            return result
        definition_question = bool(
            re.search(
                r"what.*(?:mean|represent)|how.*(?:interpret|read)|define",
                question,
                re.I,
            )
            and re.search(
                r"index|score|interest|points?|percentage|share|\d+\.\d+",
                question,
                re.I,
            )
        ) and not re.search(r"forecast|outlook|predict", question, re.I)
        if definition_question:
            result = super().ask(body | {"generate": False})
            paragraphs = []
            sources = []
            kinds = {
                next(d["measurement"] for d in self.definitions if d["id"] == sid)
                for sid in result["context"]["style_ids"]
            }
            kinds = definition_kinds(question, kinds)
            for kind in sorted(kinds):
                record = self.retriever.by_id["unified-" + kind + "-scale"]
                sources.append(record)
                paragraphs.append({"text": record["text"], "sources": [record["id"]]})
            result.update(
                answer={"abstained": False, "paragraphs": paragraphs},
                sources=sources,
                mode="calculated",
                issue=None,
                notice="Measurement definitions; numerical scores are not absolute popularity counts.",
            )
            self._remember_answer(result)
            return result
        as_of = bool(
            re.search(
                r"pretend|imagine|as of|back in|if.*(?:currently|in the year|in).*\b(?:19|20)\d{2}",
                question,
                re.I,
            )
        )
        unsupported_horizon = bool(
            re.search(
                r"next[ -]year|next[ -]decade|12[ -]months?|(?:one|1)[ -]year|long[ -]term|six[ -]months?|6[ -]months?",
                question,
                re.I,
            )
        )
        if as_of or unsupported_horizon:
            result = super().ask(body | {"generate": False})
            scope = next(s for s in result["sources"] if s["kind"] == "scope")
            text = "This tool does not provide a forecast trained as of an arbitrary historical year, and its supported horizons are one and three months, not a year or decade. Its saved projections start at each source’s actual final observation. I cannot use a later-cutoff forecast as though it had been made in the requested historical year. I can compare recorded annual history, show the saved historical test predictions, or explain a one-/three-month outlook from its stated cutoff."
            result.update(
                answer={
                    "abstained": True,
                    "paragraphs": [{"text": text, "sources": [scope["id"]]}],
                },
                mode="calculated",
                issue=None,
                notice="No arbitrary-date historical training or unsupported-horizon forecast was substituted.",
            )
            self._remember_answer(result)
            return result
        context_comparison = bool(
            re.search(r"improv|better|worse|benefit|help", question, re.I)
            and re.search(r"world|context|econom|geopolit", question, re.I)
        )
        if context_comparison and re.search(
            r"accuracy|accurate|overall|across|all styles|all signals|datasets|baseline|simple reference",
            question,
            re.I,
        ):
            result = super().ask(body | {"generate": False})
            paragraphs = []
            sources = []
            h = result["context"]["horizon"]
            overall = bool(
                re.search(
                    r"overall|across|all styles|all signals|datasets", question, re.I
                )
            )
            if overall:
                for key, c in self.data["cohorts"].items():
                    rows = [
                        r
                        for r in c["metrics"]
                        if r["block"] == "test" and r["horizon"] == h
                    ]
                    shared = next(
                        r["MAE"] for r in rows if r["method"] == "ridge:cross_source"
                    )
                    world = next(
                        r["MAE"] for r in rows if r["method"] == "ridge:context"
                    )
                    source = self.retriever.by_id[f"unified-{key}-evaluation-{h}"]
                    sources.append(source)
                    unit = (
                        "index points"
                        if c["audit"]["n_person_instances"] is None
                        else "percentage points"
                    )
                    paragraphs.append(
                        {
                            "text": f"{c['audit']['collection']}: adding world context {'lowered' if world<shared else 'increased'} matched Ridge error from {shared:.2f} to {world:.2f} {unit} at {h} month(s), on {c['evaluation']['test_targets']}. This is a prediction test, not a correlation or causal test.",
                            "sources": [source["id"]],
                        }
                    )
            else:
                for sid in result["context"]["style_ids"]:
                    a = self.assessments[sid, h, result["context"]["approach"]]
                    rows = [
                        r
                        for r in self.data["predictions"]
                        if r["style_id"] == sid
                        and r["horizon"] == h
                        and r["block"] == "test"
                    ]
                    scores = {}
                    for method in ["ridge:cross_source", "ridge:context"]:
                        part = [r for r in rows if r["method"] == method]
                        scores[method] = sum(
                            abs(r["actual"] - r["prediction"]) for r in part
                        ) / len(part)
                    shared, world = (
                        scores["ridge:cross_source"],
                        scores["ridge:context"],
                    )
                    source = self.retriever.by_id[f"unified-{sid}-comparison-{h}"]
                    sources.append(source)
                    text = f"For {a['category']}, adding world indicators {'lowered' if world<shared else 'increased'} matched Ridge forecast error from {shared:.2f} to {world:.2f} {a['unit']} over the same {a['test_months']} held-out months. "
                    text += f"Separately, the selected {a['method']} model {'beat' if a['beats_reference'] else 'did not beat'} its {a['reference_baseline']} simple reference: {a['test_MAE']:.2f} versus {a['baseline_MAE']:.2f} {a['unit']}. A correlation alone does not establish forecast usefulness or cause."
                    assessment_source = self.retriever.by_id[
                        f'unified-{sid}-{h}-{a["approach"]}-assessment'
                    ]
                    sources.append(assessment_source)
                    paragraphs.append(
                        {
                            "text": text,
                            "sources": [source["id"], assessment_source["id"]],
                        }
                    )
            result.update(
                answer={"abstained": False, "paragraphs": paragraphs},
                sources=sources,
                mode="calculated",
                issue=None,
                notice="Matched held-out comparisons; primary model choices remain frozen on validation.",
            )
            self._remember_answer(result)
            return result
        reliability = bool(
            re.search(
                r"reliab|trust|cautious|uncertain|confidence|accurate|accuracy|depend on|historical error|error.*direction",
                question,
                re.I,
            )
        )
        if reliability:
            result = super().ask(body | {"generate": False})
            paragraphs = []
            for sid in result["context"]["style_ids"]:
                a = self.assessments[
                    sid, result["context"]["horizon"], result["context"]["approach"]
                ]
                verdict = (
                    "had lower historical error than"
                    if a["beats_reference"]
                    else "did not outperform"
                )
                level_suffix = "" if a["measurement"] == "search" else "%"
                text = f'For {a["category"]}, the selected {a["horizon"]}-month model {verdict} the simple reference on the same {a["test_months"]} held-out months: MAE {a["test_MAE"]:.2f} versus {a["baseline_MAE"]:.2f} {a["unit"]}. From {a["cutoff"]}, it projects {a["prediction"]:.1f}{level_suffix} for {a["target"]}, a change of {a["change"]:+.1f} from {a["current"]:.1f}{level_suffix}. '
                if a["change_smaller_than_MAE"]:
                    text += "That change is no larger than historical average error, so its direction deserves caution. "
                text += " ".join(
                    flag
                    for flag in a["flags"]
                    if flag.startswith(("Most", "Short", "Outfit"))
                )
                text += " This projection is unscored; historical MAE is not a confidence interval or probability."
                paragraphs.append(
                    {
                        "text": text,
                        "sources": [
                            f'unified-{sid}-{a["horizon"]}-{a["approach"]}-assessment'
                        ],
                    }
                )
            result.update(
                answer={"abstained": False, "paragraphs": paragraphs},
                mode="calculated",
                issue=None,
                notice="Assessment calculated from matched, signal-specific held-out errors; the model was not selected using these test results.",
            )
            self._remember_answer(result)
            return result
        outlook = bool(
            re.search(
                r"outlook|what changed|forecast|predict|projected", question, re.I
            )
        ) and not re.search(
            r"improv|better|worse|econom|politic|geopolit|train|why|model|error|interpret|mean|uncertain",
            question,
            re.I,
        )
        if requested_horizon(question) in [1, 3] and re.fullmatch(
            r"(?:and\s+)?(?:what about|how about|show|try|use)\s+(?:the\s+)?(?:one|three|1|3)[ -]months?\??[.!]?\s*",
            question.strip(),
            re.I,
        ):
            outlook = True
        if requested_approach(question) is not None and re.search(
            r"forecast|outlook|predict|project", question, re.I
        ):
            outlook = True
        if outlook and len(set(re.findall(r"\b(?:19|20)\d{2}\b", question))) < 2:
            result = super().ask(body | {"generate": False})
            paragraphs = []
            for sid in result["context"]["style_ids"]:
                a = self.assessments[
                    sid, result["context"]["horizon"], result["context"]["approach"]
                ]
                observed = sorted(
                    [r for r in self.data["observations"] if r["style_id"] == sid],
                    key=lambda r: r["month"],
                )
                prior = observed[-2]
                delta = a["current"] - prior["share_pct"]
                movement = (
                    "rose" if delta > 0 else "fell" if delta < 0 else "was unchanged"
                )
                level_suffix = "" if a["measurement"] == "search" else "%"
                text = f'{a["category"]} {movement} from {prior["share_pct"]:.1f}{level_suffix} in {prior["month"][:7]} to {a["current"]:.1f}{level_suffix} in {a["cutoff"]}'
                text += (
                    " on the relative search index. "
                    if a["measurement"] == "search"
                    else " of the sampled labeled outfits. "
                )
                text += f'From that cutoff, the {a["horizon"]}-month estimate is {a["prediction"]:.1f}{level_suffix} for {a["target"]}, a projected change of {a["change"]:+.1f} {a["unit"]}. '
                if not a["beats_reference"]:
                    text += "This model did not beat its simple reference on this signal’s held-out dates. "
                if a["change_smaller_than_MAE"]:
                    text += "The projected change is no larger than historical average error, so do not treat its direction as dependable. "
                text += " ".join(
                    flag
                    for flag in a["flags"]
                    if flag.startswith(("Most", "Short", "Outfit"))
                )
                text += " This is an unscored historical projection, not a live trend or certainty."
                source_ids = [
                    f"unified-{sid}-movement",
                    f'unified-{sid}-{a["horizon"]}-{a["approach"]}-assessment',
                ]
                requested_years = re.findall(r"\b(?:19|20)\d{2}\b", question)
                if requested_years:
                    year = requested_years[0]
                    annual = [
                        r["share_pct"] for r in observed if r["month"].startswith(year)
                    ]
                    annual_id = f"unified-{sid}-year-{year}"
                    if annual and annual_id in self.retriever.by_id:
                        text = (
                            f'In {year}, {a["category"]} mean search interest was {sum(annual)/len(annual):.1f} across {len(annual)} recorded months. '
                            + text
                        )
                        source_ids.append(annual_id)
                    else:
                        text = (
                            f"The evidence does not provide the requested {year} annual comparison for this signal. "
                            + text
                        )
                paragraphs.append({"text": text, "sources": source_ids})
            result.update(
                answer={"abstained": False, "paragraphs": paragraphs},
                mode="calculated",
                issue=None,
                notice="Trend values calculated directly from saved observations and model outputs; sources retain their own cutoff dates and units.",
            )
            self._remember_answer(result)
            return result
        training_scope = bool(
            re.search(r"train(?:ed|ing)?", question, re.I)
            and re.search(
                r"how long|how many|how much|duration|months?|years?|samples?|rows?|period|size|\d",
                question,
                re.I,
            )
        )
        if training_scope:
            result = super().ask(body | {"generate": False})
            paragraphs = []
            for sid in result["context"]["style_ids"]:
                source_id = (
                    "unified-"
                    + sid
                    + f'-{result["context"]["horizon"]}-{result["context"]["approach"]}'
                )
                source = next(r for r in result["sources"] if r["id"] == source_id)
                match = re.search(
                    r"across (\d+) (?:target )?months, ([0-9–-]+)", source["text"]
                )
                coverage = (
                    f'{match.group(1)} target months ({match.group(2).rstrip(".")})'
                    if match
                    else "the stated target months"
                )
                d = next(d for d in self.definitions if d["id"] == sid)
                text = f'For {d["category"]}, {coverage} describe the held-out test period used to evaluate the forecast. That is not the training duration. The retrieved evidence does not report an exact training-duration or training-row count, so I cannot infer it from the test coverage.'
                paragraphs.append({"text": text, "sources": [source_id]})
            result.update(
                answer={"abstained": False, "paragraphs": paragraphs},
                mode="calculated",
                issue=None,
                notice="Training/test scope explained from the saved evaluation metadata; no training-size inference was made.",
            )
            session = self.sessions.get(result["session_id"])
            if session:
                session["messages"].append(
                    {
                        "role": "assistant",
                        "content": " ".join(p["text"] for p in paragraphs),
                    }
                )
                session["messages"] = session["messages"][-8:]
            return result
        years = list(dict.fromkeys(re.findall(r"\b(?:19|20)\d{2}\b", question)))
        dated_comparison = len(years) == 2 and bool(
            re.search(r"compar|chang|between|versus|vs\.?", question, re.I)
        )
        if dated_comparison:
            result = super().ask(body | {"generate": False})
            context = result["context"]
            data = self.data
            paragraphs = []
            for sid in context["style_ids"]:
                definition = next(d for d in self.definitions if d["id"] == sid)
                rows = [r for r in data["observations"] if r["style_id"] == sid]
                means = []
                counts = []
                for year in years:
                    values = [
                        r["share_pct"] for r in rows if r["month"].startswith(year)
                    ]
                    means.append(sum(values) / len(values) if values else None)
                    counts.append(len(values))
                source_ids = ["unified-" + sid + "-year-" + year for year in years]
                if definition["measurement"] != "search" or any(
                    v is None for v in means
                ):
                    text = f'The retrieved evidence does not provide the requested yearly comparison for {definition["category"]}. Its source covers {rows[0]["month"][:7]} to {rows[-1]["month"][:7]}; I cannot infer missing years.'
                    source_ids = ["unified-" + definition["cohort"] + "-scope"]
                else:
                    delta = means[1] - means[0]
                    direction = (
                        "rose"
                        if delta > 0
                        else "fell" if delta < 0 else "was unchanged"
                    )
                    text = f'{definition["category"]} mean search interest was {means[0]:.1f} in {years[0]} ({counts[0]} months) and {means[1]:.1f} in {years[1]} ({counts[1]} months), on this export’s relative index. It {direction} by {abs(delta):.1f} index points between those yearly means.'
                    if any(n != 12 for n in counts):
                        text += " At least one year is incomplete, so these averages are not directly comparable."
                    if re.search(r"outlook|forecast|project", question, re.I):
                        source_id = (
                            "unified-"
                            + sid
                            + f'-{context["horizon"]}-{context["approach"]}'
                        )
                        forecast = next(
                            r for r in result["sources"] if r["id"] == source_id
                        )
                        source_ids.append(source_id)
                        cohort = data["cohorts"][definition["cohort"]]
                        method = cohort["selections"][str(context["horizon"])][
                            "primary_" + context["approach"]
                        ]
                        pred = next(
                            r
                            for r in data["predictions"]
                            if r["style_id"] == sid
                            and r["horizon"] == context["horizon"]
                            and r["method"] == method
                            and r["block"] == "future"
                        )
                        text += f' From the {cohort["audit"]["last_month"][:7]} cutoff, the {context["horizon"]}-month estimate is {pred["prediction"]:.1f} for {pred["target"][:7]}; this is an unscored historical projection.'
                    text += " Searches do not measure what people wore or establish economic causes."
                paragraphs.append({"text": text, "sources": source_ids})
            result.update(
                answer={
                    "abstained": any(
                        "does not provide" in p["text"] for p in paragraphs
                    ),
                    "paragraphs": paragraphs,
                },
                mode="calculated",
                issue=None,
            )
            result["notice"] = (
                "Comparison calculated directly from saved observations and projections; source-specific dates and measurement limits apply."
            )
            session = self.sessions.get(result["session_id"])
            if session:
                session["messages"].append(
                    {
                        "role": "assistant",
                        "content": " ".join(p["text"] for p in paragraphs),
                    }
                )
                session["messages"] = session["messages"][-8:]
            return result
        # Calculate improvement from matched per-signal predictions.
        comparison = bool(
            re.search(r"improv|better|worse|reduce.*error|help|benefit", question, re.I)
            and re.search(
                r"context|econom|macro|shared|evidence|model|forecast", question, re.I
            )
        )
        world_question = (
            bool(
                re.search(
                    r"econom|geopolitic|politic|\bwar\b|\belections?\b|unemployment|inflation",
                    question,
                    re.I,
                )
            )
            and not comparison
        )
        result = super().ask(
            body | {"generate": False} if comparison or world_question else body
        )
        if world_question:
            data = self.data
            paragraphs = []
            for sid in result["context"]["style_ids"]:
                d = next(d for d in self.definitions if d["id"] == sid)
                audit = data["cohorts"][d["cohort"]]["audit"]
                names = audit.get(
                    "context_names",
                    {
                        "geopolitical_risk": "Global geopolitical risk",
                        "global_policy_uncertainty": "Global economic policy uncertainty",
                        "spain_unemployment": "Spain unemployment",
                    },
                )
                text = (
                    f'For {d["category"]}, this tool tests whether earlier '
                    + ", ".join(names.values())
                    + " improve forecasts alongside past fashion measurements. These are numerical inputs lagged two months; they do not establish that economic conditions, an election or a war caused a fashion change. There are no future-news scenarios in this model. To assess predictive benefit, ask whether world context improves the forecast; that comparison uses matched held-out errors."
                )
                paragraphs.append(
                    {"text": text, "sources": ["unified-" + d["cohort"] + "-world"]}
                )
            result.update(
                answer={"abstained": False, "paragraphs": paragraphs},
                mode="calculated",
                issue=None,
            )
        if world_question:
            session = self.sessions.get(result["session_id"])
            if session:
                session["messages"].append(
                    {
                        "role": "assistant",
                        "content": " ".join(p["text"] for p in paragraphs),
                    }
                )
                session["messages"] = session["messages"][-8:]
        if comparison:
            context = result["context"]
            data = self.data
            paragraphs = []
            for sid in context["style_ids"]:
                d = next(d for d in self.definitions if d["id"] == sid)
                cohort = data["cohorts"][d["cohort"]]
                h = context["horizon"]
                method = cohort["selections"][str(h)]["primary_context"]
                family = method.split(":")[0]
                rows = [
                    r
                    for r in data["predictions"]
                    if r["style_id"] == sid
                    and r["horizon"] == h
                    and r["block"] == "test"
                ]
                scores = {}
                for features in ["history", "cross_source", "context"]:
                    selected = [
                        r for r in rows if r["method"] == family + ":" + features
                    ]
                    scores[features] = sum(
                        abs(r["actual"] - r["prediction"]) for r in selected
                    ) / len(selected)
                own, shared, world = [
                    scores[f] for f in ["history", "cross_source", "context"]
                ]
                verdict = lambda a, b: (
                    "lower" if b < a else "higher" if b > a else "unchanged"
                )
                text = f'For {d["category"]}, using matched {family.replace("_"," ")} models at the {h}-month horizon, adding shared fashion evidence makes historical test error {verdict(own,shared)} ({own:.2f} to {shared:.2f} {d["unit"]}). Adding economic/geopolitical inputs makes it {verdict(shared,world)} ({shared:.2f} to {world:.2f}). This compares this signal on the same held-out dates ({cohort["evaluation"]["test_targets"]}); it does not establish causal influence.'
                paragraphs.append(
                    {"text": text, "sources": ["unified-" + sid + f"-comparison-{h}"]}
                )
            result["answer"] = {"abstained": False, "paragraphs": paragraphs}
            result["mode"] = "calculated"
            result["issue"] = None
            session = self.sessions.get(result["session_id"])
            if session:
                session["messages"].append(
                    {
                        "role": "assistant",
                        "content": " ".join(p["text"] for p in paragraphs),
                    }
                )
                session["messages"] = session["messages"][-8:]
        if (
            result.get("answer") is None
            and result.get("issue")
            and re.search(r"measur|observ|model.*estimat|source", question, re.I)
        ):
            paragraphs = []
            for sid in result["context"]["style_ids"]:
                a = self.assessments[
                    sid, result["context"]["horizon"], result["context"]["approach"]
                ]
                measurement = (
                    "relative search attention on the export’s index, not sales or the percentage of people"
                    if a["measurement"] == "search"
                    else "the percentage of sampled records assigned an available outfit label, not national prevalence"
                )
                text = f'Measured {a["category"]} values describe {measurement}. Model estimates are predictions learned from earlier observations; they are not observed future outcomes. From the {a["cutoff"]} cutoff, the saved {a["horizon"]}-month estimate is {a["prediction"]:.1f} for {a["target"]}. It remains an unscored historical projection, not a live or verified outcome.'
                paragraphs.append(
                    {
                        "text": text,
                        "sources": [
                            f'unified-{sid}-{a["horizon"]}-{a["approach"]}-assessment',
                            "unified-" + a["cohort"] + "-scope",
                        ],
                    }
                )
            result.update(
                answer={"abstained": False, "paragraphs": paragraphs},
                mode="calculated",
                generation_issue=result["issue"],
                issue=None,
                notice="The generated explanation did not pass the quality checks. This is a verified explanation calculated from the saved records instead.",
            )
            self._remember_answer(result)
            return result
        result["notice"] = (
            (
                "Comparison calculated directly from saved held-out predictions. "
                if comparison
                else (
                    "Context explanation verified against model configuration; it does not infer causal effects. "
                    if world_question
                    else ""
                )
            )
            + "Sources have different coverage dates. Each forecast uses the selected signal’s cutoff; after-dataset projections are unscored estimates, not live trends."
        )
        return result
