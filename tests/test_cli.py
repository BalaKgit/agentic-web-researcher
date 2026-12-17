from pathlib import Path

from typer.testing import CliRunner

from agentic_web_researcher.cli import app
from agentic_web_researcher.pipeline import ResearchPipeline


def test_analyze_demo_writes_output(tmp_path: Path):
    runner = CliRunner()
    result = runner.invoke(app, ["analyze", "demo", "-o", str(tmp_path)])
    assert result.exit_code == 0, result.output
    assert "Saved" in result.output
    assert (tmp_path / "brief.md").is_file()
    assert (tmp_path / "brief.json").is_file()


def test_analyze_pipeline_failure_exits_with_message(monkeypatch):
    def fail_run(self, target, *, callbacks=None):
        raise RuntimeError(
            "Could not crawl 'bad.example' locally. "
            "Set FIRECRAWL_API_KEY or use demo / acme-saas for offline fixtures."
        )

    monkeypatch.setattr(ResearchPipeline, "run", fail_run)
    runner = CliRunner()
    result = runner.invoke(app, ["analyze", "bad.example"])
    assert result.exit_code == 1
    assert "Error:" in result.output
    assert "Could not crawl" in result.output
    assert "Traceback" not in result.output


def test_analyze_empty_corpus_exits_cleanly(monkeypatch):
    def empty_run(self, target, *, callbacks=None):
        raise ValueError("No pages to extract from")

    monkeypatch.setattr(ResearchPipeline, "run", empty_run)
    runner = CliRunner()
    result = runner.invoke(app, ["analyze", "demo"])
    assert result.exit_code == 1
    assert "No pages to extract from" in result.output