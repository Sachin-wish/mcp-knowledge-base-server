"""Document loading and full-text search for the knowledge base.

The knowledge base is a directory tree of Markdown files. Each file may start
with a small YAML-style frontmatter block:

    ---
    title: Deploying to production
    tags: [deploy, production, ci]
    department: engineering
    updated: 2025-11-02
    ---

The index is intentionally dependency-free: tokenization + term-frequency
scoring is good enough for a company-sized corpus and keeps the server trivial
to deploy. Swap in a vector/embedding index later if you outgrow it.
"""

from __future__ import annotations

import math
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.DOTALL)

# A few common English stop words so queries like "how do I deploy" behave.
STOP_WORDS = {
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "for", "is", "are",
    "how", "do", "i", "we", "you", "what", "when", "where", "can", "with",
}


@dataclass
class Document:
    """A single knowledge-base article."""

    doc_id: str            # stable id: relative path without extension, e.g. "engineering/deploy-guide"
    title: str
    content: str           # markdown body (frontmatter stripped)
    tags: list[str] = field(default_factory=list)
    department: str = ""
    updated: str = ""
    path: Path | None = None

    # --- internal search fields (not part of the public payload) ---
    _tokens: list[str] = field(default_factory=list, repr=False)
    _tf: dict[str, float] = field(default_factory=dict, repr=False)

    def metadata(self) -> dict:
        return {
            "doc_id": self.doc_id,
            "title": self.title,
            "tags": self.tags,
            "department": self.department,
            "updated": self.updated,
        }


def _tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN_RE.findall(text.lower()) if t not in STOP_WORDS]


def _parse_frontmatter(raw: str) -> tuple[dict, str]:
    """Extract a tiny YAML-subset frontmatter block. Tolerates malformed input."""
    m = _FRONTMATTER_RE.match(raw)
    if not m:
        return {}, raw
    meta: dict = {}
    for line in m.group(1).splitlines():
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        value = value.strip()
        if value.startswith("[") and value.endswith("]"):
            meta[key.strip()] = [v.strip() for v in value[1:-1].split(",") if v.strip()]
        else:
            meta[key.strip()] = value
    return meta, raw[m.end():]


class KnowledgeBaseIndex:
    """Loads Markdown documents from a directory and answers search queries."""

    def __init__(self, root: str | Path):
        self.root = Path(root).expanduser().resolve()
        self.documents: dict[str, Document] = {}
        self._df: dict[str, int] = {}  # document frequency per token
        self.loaded_at: float = 0.0

    # ------------------------------------------------------------------ load

    def load(self) -> int:
        """(Re)scan the knowledge-base directory. Returns the document count."""
        if not self.root.is_dir():
            raise FileNotFoundError(f"Knowledge base directory not found: {self.root}")

        self.documents.clear()
        self._df.clear()

        for path in sorted(self.root.rglob("*.md")):
            doc = self._load_file(path)
            if doc is not None:
                self.documents[doc.doc_id] = doc

        # Document frequencies for IDF scoring.
        for doc in self.documents.values():
            for token in set(doc._tokens):
                self._df[token] = self._df.get(token, 0) + 1

        self.loaded_at = time.time()
        return len(self.documents)

    def _load_file(self, path: Path) -> Document | None:
        try:
            raw = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return None

        meta, body = _parse_frontmatter(raw)
        rel = path.relative_to(self.root).with_suffix("")
        doc_id = rel.as_posix()

        # Title: frontmatter > first markdown heading > filename.
        title = meta.get("title", "")
        if not title:
            heading = re.search(r"^#\s+(.+)$", body, re.MULTILINE)
            title = heading.group(1).strip() if heading else path.stem.replace("-", " ").title()

        tokens = _tokenize(title + " " + title + " " + body)  # title weighted 2x
        tf: dict[str, float] = {}
        for tok in tokens:
            tf[tok] = tf.get(tok, 0.0) + 1.0
        if tokens:
            n = float(len(tokens))
            tf = {k: v / n for k, v in tf.items()}

        return Document(
            doc_id=doc_id,
            title=title,
            content=body.strip(),
            tags=[str(t) for t in meta.get("tags", [])],
            department=str(meta.get("department", "")),
            updated=str(meta.get("updated", "")),
            path=path,
            _tokens=tokens,
            _tf=tf,
        )

    # ---------------------------------------------------------------- search

    def search(self, query: str, limit: int = 5, tag: str | None = None) -> list[dict]:
        """TF-IDF-ish keyword search. Returns ranked hits with snippets."""
        query_tokens = _tokenize(query)
        if not query_tokens:
            return []

        n_docs = max(len(self.documents), 1)
        scored: list[tuple[float, Document]] = []

        for doc in self.documents.values():
            if tag and tag.lower() not in [t.lower() for t in doc.tags]:
                continue
            score = 0.0
            for tok in query_tokens:
                tf = doc._tf.get(tok, 0.0)
                if tf == 0.0:
                    continue
                idf = math.log(1 + n_docs / (1 + self._df.get(tok, 0)))
                score += tf * idf
            if score > 0:
                scored.append((score, doc))

        scored.sort(key=lambda x: x[0], reverse=True)

        results = []
        for score, doc in scored[:limit]:
            results.append({
                **doc.metadata(),
                "score": round(score, 4),
                "snippet": self._snippet(doc, query_tokens),
            })
        return results

    @staticmethod
    def _snippet(doc: Document, query_tokens: list[str], width: int = 220) -> str:
        """Return a short excerpt centered on the first query-term hit."""
        text = re.sub(r"\s+", " ", doc.content)
        lower = text.lower()
        pos = min(
            (lower.find(tok) for tok in query_tokens if lower.find(tok) >= 0),
            default=0,
        )
        start = max(pos - width // 3, 0)
        end = min(start + width, len(text))
        prefix = "…" if start > 0 else ""
        suffix = "…" if end < len(text) else ""
        return f"{prefix}{text[start:end].strip()}{suffix}"

    # ------------------------------------------------------------------ misc

    def list_documents(self, tag: str | None = None, department: str | None = None) -> list[dict]:
        docs = sorted(self.documents.values(), key=lambda d: d.doc_id)
        out = []
        for doc in docs:
            if tag and tag.lower() not in [t.lower() for t in doc.tags]:
                continue
            if department and department.lower() != doc.department.lower():
                continue
            out.append(doc.metadata())
        return out

    def list_tags(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for doc in self.documents.values():
            for t in doc.tags:
                counts[t] = counts.get(t, 0) + 1
        return dict(sorted(counts.items()))

    def get(self, doc_id: str) -> Document | None:
        return self.documents.get(doc_id)
