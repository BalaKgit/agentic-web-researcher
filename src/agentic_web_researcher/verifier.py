"""Stage 3 — cross-check claims across sources and assign confidence."""

from __future__ import annotations

import re
from difflib import SequenceMatcher

from agentic_web_researcher.models import (
    CitedClaim,
    ClaimVerificationStatus,
    CompanyBrief,
    VerificationSummary,
)

STOPWORDS = frozenset(
    [
        "a",
        "an",
        "the",
        "and",
        "or",
        "for",
        "to",
        "of",
        "in",
        "on",
        "with",
        "is",
        "are",
        "we",
        "our",
        "your",
        "their",
        "this",
        "that",
    ]
)


class ClaimVerifier:
    """Score claims by multi-page corroboration."""

    def __init__(self, similarity_threshold: float = 0.72) -> None:
        self.similarity_threshold = similarity_threshold

    def verify(
        self,
        brief: CompanyBrief,
        *,
        corpus_markdown: dict[str, str] | None = None,
    ) -> CompanyBrief:
        corpus = corpus_markdown or {}
        updated: list[CitedClaim] = []
        for claim in brief.claims:
            updated.append(self._verify_claim(claim, brief.claims, corpus))
        return brief.model_copy(update={"claims": updated})

    def summarize(self, brief: CompanyBrief) -> VerificationSummary:
        summary = VerificationSummary()
        for claim in brief.claims:
            if claim.verification == ClaimVerificationStatus.VERIFIED:
                summary.verified += 1
            elif claim.verification == ClaimVerificationStatus.SINGLE_SOURCE:
                summary.single_source += 1
            else:
                summary.unverified += 1
        return summary

    def _verify_claim(
        self,
        claim: CitedClaim,
        all_claims: list[CitedClaim],
        corpus: dict[str, str],
    ) -> CitedClaim:
        tokens = _token_set(claim.statement)
        corroborating: list[str] = []

        for other in all_claims:
            if other.claim_id == claim.claim_id:
                continue
            if other.source_url == claim.source_url:
                continue
            score = _similarity(tokens, _token_set(other.statement))
            if score >= self.similarity_threshold:
                corroborating.append(other.source_url)

        for url, text in corpus.items():
            if url == claim.source_url:
                continue
            if _statement_in_corpus(claim.statement, text):
                corroborating.append(url)

        corroborating = sorted(set(corroborating))
        if corroborating:
            status = ClaimVerificationStatus.VERIFIED
            note = f"Corroborated by {len(corroborating)} additional source(s)."
        elif claim.source_url:
            status = ClaimVerificationStatus.SINGLE_SOURCE
            note = "Only found on one crawled page; no independent corroboration."
        else:
            status = ClaimVerificationStatus.UNVERIFIED
            note = "No source attribution."

        return claim.model_copy(
            update={
                "verification": status,
                "corroborating_urls": corroborating,
                "confidence_note": note,
            }
        )


def _token_set(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {w for w in words if w not in STOPWORDS and len(w) > 2}


def _similarity(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    intersection = len(a & b)
    union = len(a | b)
    jaccard = intersection / union if union else 0.0
    return jaccard


def _statement_in_corpus(statement: str, corpus: str) -> bool:
    stmt_norm = re.sub(r"\s+", " ", statement.lower()).strip()
    corp_norm = re.sub(r"\s+", " ", corpus.lower())
    if stmt_norm in corp_norm:
        return True
    ratio = SequenceMatcher(None, stmt_norm, corp_norm).ratio()
    if ratio > 0.35 and len(stmt_norm) > 20:
        for sentence in re.split(r"[.!?]\s+", corpus):
            if SequenceMatcher(None, stmt_norm, sentence.lower()).ratio() >= 0.72:
                return True
    keywords = [w for w in _token_set(statement) if len(w) > 4]
    if len(keywords) >= 3:
        hits = sum(1 for k in keywords if k in corp_norm)
        if hits / len(keywords) >= 0.7:
            return True
    return False