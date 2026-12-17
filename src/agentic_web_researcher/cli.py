"""Typer + Rich CLI for agentic-web-researcher."""

from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.console import Console
from rich.json import JSON
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.tree import Tree

from agentic_web_researcher import __version__
from agentic_web_researcher.models import CompanyBrief
from agentic_web_researcher.pipeline import PipelineCallbacks, ResearchPipeline
from agentic_web_researcher.renderer import write_outputs

app = typer.Typer(
    name="web-researcher",
    help="Deterministic multi-stage web research → cited intelligence briefs.",
    add_completion=False,
)
console = Console()


@app.command("analyze")
def analyze(
    target: str = typer.Argument(..., help="Company URL, domain, or fixture key (e.g. demo)"),
    output: Path = typer.Option(
        Path("research_output"),
        "--output",
        "-o",
        help="Directory for brief.md and brief.json",
    ),
) -> None:
    """Run the full research pipeline on a target."""
    tree = Tree(f"[bold]web-researcher[/bold] analyze {target!r}")
    stage_titles = {
        "crawl": "Stage 1 — Crawler",
        "extract": "Stage 2 — Schema extractor",
        "verify": "Stage 3 — Claim verifier",
        "render": "Render brief",
    }
    stages = {
        sid: tree.add(f"[dim]○[/dim] {title}") for sid, title in stage_titles.items()
    }

    def on_start(stage_id: str) -> None:
        stages[stage_id].label = f"[yellow]◐[/yellow] {stage_titles[stage_id]}"

    def on_complete(stage_id: str, label: str) -> None:
        stages[stage_id].label = f"[green]●[/green] {stage_titles[stage_id]} — {label}"

    pipeline = ResearchPipeline()
    callbacks = PipelineCallbacks(on_stage_start=on_start, on_stage_complete=on_complete)

    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
            transient=True,
        ) as progress:
            progress.add_task("Running pipeline…", total=None)
            report = pipeline.run(target, callbacks=callbacks)
    except (RuntimeError, ValueError) as exc:
        console.print(f"[bold red]Error:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc

    console.print(tree)
    md_path, json_path = write_outputs(report, output)
    console.print(f"\n[bold green]Saved[/bold green] {md_path} and {json_path}")


@app.command("demo")
def demo(
    output: Path = typer.Option(Path("research_output"), "--output", "-o"),
) -> None:
    """Offline end-to-end demo using bundled Acme SaaS fixtures (zero API keys)."""
    analyze(target="demo", output=output)


@app.command("schema")
def schema_cmd() -> None:
    """Print JSON Schema for the CompanyBrief intelligence model."""
    payload = json.loads(CompanyBrief.model_json_schema())
    console.print(JSON.from_data(payload))


@app.callback()
def main(version: bool = typer.Option(False, "--version", help="Show version and exit")) -> None:
    if version:
        console.print(f"agentic-web-researcher {__version__}")
        raise typer.Exit()


def entrypoint() -> None:
    app()


if __name__ == "__main__":
    entrypoint()