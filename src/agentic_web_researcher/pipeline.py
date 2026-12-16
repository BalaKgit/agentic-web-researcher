"""Orchestrates crawl → extract → verify into an intelligence report."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from agentic_web_researcher.crawler import CrawlerAdapter
from agentic_web_researcher.extractor import SchemaExtractor
from agentic_web_researcher.models import IntelligenceReport
from agentic_web_researcher.verifier import ClaimVerifier


@dataclass
class PipelineCallbacks:
    on_stage_start: Callable[[str], None] | None = None
    on_stage_complete: Callable[[str, str], None] | None = None


class ResearchPipeline:
    def __init__(
        self,
        crawler: CrawlerAdapter | None = None,
        extractor: SchemaExtractor | None = None,
        verifier: ClaimVerifier | None = None,
    ) -> None:
        self.crawler = crawler or CrawlerAdapter()
        self.extractor = extractor or SchemaExtractor()
        self.verifier = verifier or ClaimVerifier()

    def run(self, target: str, *, callbacks: PipelineCallbacks | None = None) -> IntelligenceReport:
        cb = callbacks or PipelineCallbacks()

        self._stage(cb, "crawl", "Fetching and normalizing source pages")
        pages = self.crawler.crawl(target)

        self._stage(cb, "extract", "Extracting typed intelligence schemas")
        brief = self.extractor.extract(target, pages)

        self._stage(cb, "verify", "Cross-checking claims across sources")
        corpus = {p.url: p.markdown for p in pages}
        brief = self.verifier.verify(brief, corpus_markdown=corpus)
        summary = self.verifier.summarize(brief)

        self._stage(cb, "render", "Report ready for serialization")

        return IntelligenceReport(
            brief=brief,
            verification_summary=summary,
            pages_crawled=len(pages),
        )

    def _stage(self, cb: PipelineCallbacks, stage_id: str, label: str) -> None:
        if cb.on_stage_start:
            cb.on_stage_start(stage_id)
        if cb.on_stage_complete:
            cb.on_stage_complete(stage_id, label)