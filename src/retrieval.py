# AI-assisted implementation; see ATTRIBUTION.md.
"""Index structured evidence records by their stable identifiers."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Retriever:
    def __init__(self, corpus):
        self.corpus = corpus
        self.by_id = {record["id"]: record for record in corpus}
        if len(self.by_id) != len(corpus):
            raise ValueError("Evidence identifiers must be unique")
