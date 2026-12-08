# AI-assisted implementation; see ATTRIBUTION.md.
"""Bounded conversation sessions and selection resolution."""
import re
import secrets
import time

from llm_client import ProviderError, configuration, public_status


class BroadChatService:
    def status(self):
        return public_status(configuration(self.root)) | {
            "study": "broad",
            "dataset_file": self.datafile,
            "corpus_chunks": len(self.retriever.corpus),
            "scope": self.audit["collection"]
            + "; "
            + self.audit["first_month"][:7]
            + "–"
            + self.audit["last_month"][:7],
        }

    def resolve(self, question, ui, previous):
        context = {
            "study": "broad",
            "horizon": 1,
            "approach": "context",
            "style_id": "clothing_pattern:3",
        } | previous
        for key in ["style_id", "horizon", "approach"]:
            if key in ui:
                context[key] = ui[key]
        if context["style_id"] not in {d["id"] for d in self.definitions}:
            raise ValueError("Choose an available style")
        if context["horizon"] not in [1, 3] or context["approach"] not in [
            "history",
            "context",
        ]:
            raise ValueError("Invalid forecast setting")
        if re.search(r"\b(three|3)[ -]months?\b", question, re.I):
            context["horizon"] = 3
        elif re.search(r"\b(one|1|next)[ -]months?\b", question, re.I):
            context["horizon"] = 1
        words = set(re.findall(r"[a-z]+", question.lower()))
        matches = []
        for d in self.definitions:
            label = d["category"].lower()
            if label in ["yes", "no", "one layer"]:
                continue
            label_words = set(re.findall(r"[a-z]+", label))
            if label_words and label_words <= words:
                matches.append(d["id"])
        context["style_ids"] = list(dict.fromkeys(matches))[:3] or [context["style_id"]]
        if len(context["style_ids"]) == 1:
            context["style_id"] = context["style_ids"][0]
        return context

    def ask(self, body):
        if not isinstance(body, dict):
            raise ValueError("Expected an object")
        question = body.get("question", "")
        ui = body.get("context", {})
        if (
            not isinstance(question, str)
            or not 1 <= len(question.strip()) <= 2000
            or not isinstance(ui, dict)
        ):
            raise ValueError("Enter a question of 1–2,000 characters")
        with self.lock:
            now = time.time()
            self.sessions = {
                k: v for k, v in self.sessions.items() if now - v["updated"] < 7200
            }
            sid = body.get("session_id")
            session = self.sessions.get(sid) if isinstance(sid, str) else None
            if session is None:
                if len(self.sessions) >= 128:
                    self.sessions.pop(
                        min(self.sessions, key=lambda k: self.sessions[k]["updated"])
                    )
                sid = "broad-" + secrets.token_urlsafe(24)
                session = {
                    "context": {},
                    "messages": [],
                    "last_question": "",
                    "turns": 0,
                    "updated": now,
                }
                self.sessions[sid] = session
            context = self.resolve(question, ui, session["context"])
            sources = self.retrieve(question, context, session["last_question"])
            answer = None
            issue = None
            config = configuration(self.root)
            if config["provider"] != "none" and body.get("generate", True):
                try:
                    answer = self.generator(
                        config, question, sources, session["messages"], context
                    )
                except ProviderError as e:
                    issue = str(e)
            session["messages"].append({"role": "user", "content": question})
            if answer:
                session["messages"].append(
                    {
                        "role": "assistant",
                        "content": " ".join(p["text"] for p in answer["paragraphs"]),
                    }
                )
            session["messages"] = session["messages"][-8:]
            while sum(len(m["content"]) for m in session["messages"]) > 14000:
                session["messages"].pop(0)
            session.update(
                context=context,
                last_question=question,
                turns=session["turns"] + 1,
                updated=time.time(),
            )
            return {
                "session_id": sid,
                "answer": answer,
                "sources": sources,
                "context": context,
                "mode": "generated" if answer else "evidence_only",
                "issue": issue,
                "turn": session["turns"],
                "notice": "Based on the saved sample through "
                + self.audit["last_month"][:7]
                + ". Projections are historical estimates, not current trends.",
            }

    def clear(self, sid):
        with self.lock:
            self.sessions.pop(sid, None)
