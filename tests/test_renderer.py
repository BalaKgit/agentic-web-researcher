import re

from agentic_web_researcher.pipeline import ResearchPipeline
from agentic_web_researcher.renderer import render_markdown, write_outputs


def test_markdown_renders_footnote_citations(tmp_path):
    report = ResearchPipeline().run("demo")
    md = render_markdown(report)
    assert "[^1]" in md
    assert re.search(r"\[\^1\]: https?://", md)
    assert "verified" in md
    assert "```mermaid" in md

    md_path, json_path = write_outputs(report, tmp_path)
    assert md_path.is_file()
    assert json_path.is_file()
    assert "CompanyBrief" not in json_path.read_text(encoding="utf-8")