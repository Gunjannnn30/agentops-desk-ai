from __future__ import annotations

import hashlib
import math
import re
from collections import Counter

from sqlalchemy.orm import Session

from app.models.entities import PolicyChunk, PolicyDocument, PolicyVersion

_STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "had", "not", "but", "you", "your", "can", "will", "would",
    "should", "may", "must", "into", "about", "order", "please", "hello", "hi",
}


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]{2,}", (text or "").lower())
    return [w for w in words if w not in _STOP_WORDS]


def content_sha256(content: str) -> str:
    return hashlib.sha256(content.strip().encode("utf-8")).hexdigest()


def split_into_sections(content: str, fallback_title: str) -> list[tuple[str, str]]:
    """Split markdown-like policy text into titled section chunks."""
    lines = content.strip().splitlines()
    sections: list[tuple[str, list[str]]] = []
    current_title = fallback_title
    current_lines: list[str] = []

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("##"):
            if current_lines:
                body = "\n".join(current_lines).strip()
                if body:
                    sections.append((current_title, [body]))
                current_lines = []
            current_title = stripped.lstrip("#").strip() or fallback_title
        else:
            current_lines.append(line)

    if current_lines:
        body = "\n".join(current_lines).strip()
        if body:
            sections.append((current_title, [body]))

    if not sections and content.strip():
        return [(fallback_title, content.strip())]
    return [(title, "\n".join(body_parts)) for title, body_parts in sections]


def reindex_policy_version(db: Session, doc: PolicyDocument, version: PolicyVersion) -> int:
    db.query(PolicyChunk).filter(PolicyChunk.policy_version_id == version.id).delete()
    sections = split_into_sections(version.content, doc.title)
    for idx, (section_title, body) in enumerate(sections):
        tokens = tokenize(f"{doc.title} {doc.category} {section_title} {body}")
        top_keywords = " ".join(k for k, _ in Counter(tokens).most_common(25))
        db.add(
            PolicyChunk(
                workspace_id=doc.workspace_id,
                policy_document_id=doc.id,
                policy_version_id=version.id,
                section_title=section_title,
                chunk_index=idx,
                content=body,
                keywords=top_keywords,
            )
        )
    db.flush()
    return len(sections)


def search_policies(
    db: Session,
    *,
    workspace_id: str,
    query: str,
    category: str | None = None,
    top_k: int = 3,
) -> list[dict]:
    """Weighted TF-IDF / lexical retrieval over active policy document versions."""
    docs = (
        db.query(PolicyDocument)
        .filter(PolicyDocument.workspace_id == workspace_id, PolicyDocument.is_active.is_(True))
        .all()
    )
    if not docs:
        return []

    doc_map = {d.id: d for d in docs}
    # Load chunks only from each active doc's current version
    version_rows = (
        db.query(PolicyVersion)
        .filter(
            PolicyVersion.workspace_id == workspace_id,
            PolicyVersion.policy_document_id.in_(list(doc_map.keys())),
        )
        .all()
    )
    current_version_ids = {
        v.id
        for v in version_rows
        if v.version_number == doc_map[v.policy_document_id].current_version_number
    }
    if not current_version_ids:
        return []

    chunks = (
        db.query(PolicyChunk)
        .filter(
            PolicyChunk.workspace_id == workspace_id,
            PolicyChunk.policy_version_id.in_(list(current_version_ids)),
        )
        .all()
    )
    version_map = {v.id: v for v in version_rows}

    query_tokens = tokenize(f"{query} {category or ''}")
    if not query_tokens:
        query_tokens = ["refund", "policy"]

    # Document frequency for simple IDF weighting
    n_docs = max(len(chunks), 1)
    df: Counter[str] = Counter()
    chunk_tokens_list: list[list[str]] = []
    for ch in chunks:
        doc = doc_map[ch.policy_document_id]
        toks = tokenize(f"{doc.title} {doc.slug} {ch.section_title} {ch.content} {ch.keywords}")
        chunk_tokens_list.append(toks)
        for tok in set(toks):
            df[tok] += 1

    scored: list[tuple[float, PolicyChunk]] = []
    for ch, toks in zip(chunks, chunk_tokens_list, strict=True):
        doc = doc_map[ch.policy_document_id]
        counts = Counter(toks)
        score = 0.0
        for qt in set(query_tokens):
            if counts[qt] > 0:
                idf = math.log((n_docs + 1) / (df[qt] + 1)) + 1.0
                score += (1 + math.log(counts[qt])) * idf
        if category and doc.category == category:
            score += 2.2
        if category and doc.slug == category.replace("_", "-"):
            score += 1.5
        if category == "general_inquiry" and doc.slug == "escalation-rules":
            score += 2.5
        if score > 0:
            scored.append((score, ch))

    scored.sort(key=lambda item: item[0], reverse=True)
    results: list[dict] = []
    for score, ch in scored[:top_k]:
        doc = doc_map[ch.policy_document_id]
        ver = version_map[ch.policy_version_id]
        excerpt = ch.content.strip()
        if len(excerpt) > 360:
            excerpt = excerpt[:360].rsplit(" ", 1)[0] + "..."
        results.append(
            {
                "policy_id": doc.id,
                "slug": doc.slug,
                "title": doc.title,
                "version_number": ver.version_number,
                "section_title": ch.section_title,
                "excerpt": excerpt,
                "score": round(score, 3),
            }
        )
    return results
