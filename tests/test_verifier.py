from agentic_web_researcher.crawler import CrawlerAdapter
from agentic_web_researcher.extractor import SchemaExtractor
from agentic_web_researcher.models import ClaimVerificationStatus
from agentic_web_researcher.verifier import ClaimVerifier


def test_corroboration_marks_verified_claims():
    pages = CrawlerAdapter().crawl("demo")
    corpus = {p.url: p.markdown for p in pages}
    brief = SchemaExtractor().extract("demo", pages)
    verified_brief = ClaimVerifier().verify(brief, corpus_markdown=corpus)

    soc2 = next(c for c in verified_brief.claims if "SOC 2" in c.statement)
    assert soc2.verification == ClaimVerificationStatus.VERIFIED
    assert soc2.corroborating_urls

    workflow = next(c for c in verified_brief.claims if "10 million" in c.statement)
    assert workflow.verification == ClaimVerificationStatus.VERIFIED


def test_unique_claim_single_source():
    pages = CrawlerAdapter().crawl("demo")
    corpus = {p.url: p.markdown for p in pages}
    brief = SchemaExtractor().extract("demo", pages)
    verified_brief = ClaimVerifier().verify(brief, corpus_markdown=corpus)
    aes = next((c for c in verified_brief.claims if "AES-256" in c.statement), None)
    assert aes is not None
    assert aes.verification == ClaimVerificationStatus.SINGLE_SOURCE