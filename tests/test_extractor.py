from agentic_web_researcher.crawler import CrawlerAdapter
from agentic_web_researcher.extractor import SchemaExtractor
from agentic_web_researcher.models import CompanyBrief


def test_company_brief_validation_from_demo():
    pages = CrawlerAdapter().crawl("demo")
    brief = SchemaExtractor().extract("demo", pages)
    assert isinstance(brief, CompanyBrief)
    assert brief.canonical_name == "Acme SaaS"
    assert len(brief.pricing_tiers) >= 3
    assert any(t.name.lower() == "business" for t in brief.pricing_tiers)
    assert len(brief.tech_stack) >= 2
    assert len(brief.claims) >= 2