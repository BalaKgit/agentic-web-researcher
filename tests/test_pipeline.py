from agentic_web_researcher.pipeline import ResearchPipeline


def test_end_to_end_demo_pipeline():
    report = ResearchPipeline().run("demo")
    assert report.pages_crawled >= 3
    assert report.brief.canonical_name == "Acme SaaS"
    assert report.verification_summary.total == len(report.brief.claims)