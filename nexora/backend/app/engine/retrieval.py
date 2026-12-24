"""Lightweight local BM25 retrieval over project files and user memories.

This is knowledge retrieval — separate from conversation context windows and
from neural-network training/fine-tuning.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

TOKEN_RE = re.compile(r"[a-zA-Z0-9_+#.-]{2,}")


@dataclass
class Doc:
    doc_id: str
    source: str
    title: str
    text: str
    metadata: dict


def tokenize(text: str) -> list[str]:
    return [t.lower() for t in TOKEN_RE.findall(text)]


def chunk_text(text: str, lines_per_chunk: int = 30) -> list[tuple[int, str]]:
    lines = text.splitlines()
    if not lines:
        return []
    out = []
    for i in range(0, len(lines), lines_per_chunk):
        out.append((i + 1, "\n".join(lines[i : i + lines_per_chunk])))
    return out


class BM25Index:
    """Okapi BM25 with standard parameters (k1=1.5, b=0.75)."""

    def __init__(self, docs: list[Doc], k1: float = 1.5, b: float = 0.75):
        self.docs = docs
        self.k1 = k1
        self.b = b
        self.tokens = [tokenize(d.title + " " + d.text) for d in docs]
        self.lengths = [len(t) for t in self.tokens]
        self.avgdl = (sum(self.lengths) / len(self.lengths)) if self.lengths else 0.0
        df: Counter = Counter()
        for toks in self.tokens:
            df.update(set(toks))
        n = len(docs) or 1
        self.idf = {term: math.log(1 + (n - freq + 0.5) / (freq + 0.5)) for term, freq in df.items()}

    def search(self, query: str, top_k: int = 5) -> list[tuple[Doc, float]]:
        q = tokenize(query)
        if not q or not self.docs:
            return []
        scores: list[tuple[int, float]] = []
        for idx, toks in enumerate(self.tokens):
            tf = Counter(toks)
            dl = self.lengths[idx] or 1
            score = 0.0
            for term in q:
                if term not in tf:
                    continue
                freq = tf[term]
                denom = freq + self.k1 * (1 - self.b + self.b * dl / (self.avgdl or 1))
                score += self.idf.get(term, 0.0) * (freq * (self.k1 + 1)) / denom
            if score > 0:
                scores.append((idx, score))
        scores.sort(key=lambda pair: pair[1], reverse=True)
        return [(self.docs[i], score) for i, score in scores[:top_k]]


def _project_docs(project_id: str | None) -> list[Doc]:
    from ..db import db

    with db() as conn:
        if project_id:
            rows = conn.execute(
                "SELECT path, content FROM project_files WHERE project_id=?", (project_id,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT path, content FROM project_files").fetchall()
    docs: list[Doc] = []
    for row in rows:
        for start_line, chunk in chunk_text(row["content"]):
            docs.append(
                Doc(
                    doc_id=f"{row['path']}:{start_line}",
                    source="project_file",
                    title=row["path"],
                    text=chunk,
                    metadata={"path": row["path"], "start_line": start_line},
                )
            )
    return docs


def _memory_docs() -> list[Doc]:
    from ..db import db

    with db() as conn:
        rows = conn.execute("SELECT id, content, tags FROM memories").fetchall()
    return [
        Doc(
            doc_id=f"memory:{r['id']}",
            source="memory",
            title="Memory",
            text=r["content"],
            metadata={"id": r["id"]},
        )
        for r in rows
    ]


def retrieve(query: str, project_id: str | None = None, top_k: int = 4) -> list[dict]:
    docs = _project_docs(project_id) + _memory_docs()
    index = BM25Index(docs)
    return [
        {
            "doc_id": d.doc_id,
            "source": d.source,
            "title": d.title,
            "text": d.text[:1200],
            "score": round(score, 3),
            "metadata": d.metadata,
        }
        for d, score in index.search(query, top_k=top_k)
    ]


def format_retrieval_context(results: list[dict], max_chars: int = 2400) -> str:
    parts = []
    budget = max_chars
    for r in results:
        loc = f" (lines {r['metadata']['start_line']}+)" if r["metadata"].get("start_line") else ""
        block = f"[{r['source']}] {r['title']}{loc}:\n{r['text']}"
        if len(block) > budget:
            block = block[: max(0, budget)]
        if budget <= 0:
            break
        parts.append(block)
        budget -= len(block)
    return "Retrieved knowledge (BM25 local index):\n" + "\n\n".join(parts) if parts else ""
