"""Render intelligence reports to Markdown (with citations) and JSON."""

from __future__ import annotations

import json
from pathlib import Path

from agentic_web_researcher.models import CitedClaim, IntelligenceReport

PIPELINE_MERMAID = """```mermaid
flowchart LR
  A[Target URL / Topic] --> B[Stage 1: Crawler]
  B --> C[Clean Markdown Corpus]
  C --> D[Stage 2: Schema Extractor]
  D --> E[Pydantic CompanyBrief]
  E --> F[Stage 3: Claim Verifier]
  F --> G[Intelligence Report]
  G --> H[brief.md + brief.json]
```"""


def render_markdown(report: IntelligenceReport) -> str:
    brief = report.brief
    footnotes: list[str] = []
    url_to_ref: dict[str, int] = {}

    def cite(url: str) -> str:
        if url not in url_to_ref:
            url_to_ref[url] = len(url_to_ref) + 1
            footnotes.append(f"[^{url_to_ref[url]}]: {url}")
        return f"[^{url_to_ref[url]}]"

    lines: list[str] = [
        f"# Intelligence Brief: {brief.canonical_name or brief.target}",
        "",
        f"_Generated {report.generated_at.isoformat()} · Pipeline v{report.pipeline_version} · "
        f"{report.pages_crawled} page(s) crawled_",
        "",
        "## Pipeline",
        "",
        PIPELINE_MERMAID,
        "",
        "## Product positioning",
        "",
        brief.product_positioning or "_No positioning section detected._",
        "",
        "## Target audience",
        "",
    ]
    if brief.target_audience:
        lines.extend(f"- {a}" for a in brief.target_audience)
    else:
        lines.append("_No audience signals extracted._")
    lines.extend(["", "## Pricing tiers", ""])

    if brief.pricing_tiers:
        lines.append("| Tier | Price | Period | Source |")
        lines.append("| --- | --- | --- | --- |")
        for tier in brief.pricing_tiers:
            lines.append(
                f"| {tier.name} | {tier.price or '—'} | {tier.billing_period or '—'} | "
                f"{cite(tier.source_url)} |"
            )
    else:
        lines.append("_No pricing tables found._")

    lines.extend(["", "## Tech stack signals", ""])
    if brief.tech_stack:
        for sig in brief.tech_stack:
            lines.append(
                f"- **{sig.technology}** ({sig.category}) — {sig.evidence} {cite(sig.source_url)}"
            )
    else:
        lines.append("_No technology mentions matched._")

    lines.extend(["", "## Claims & verification", ""])
    for claim in brief.claims:
        lines.append(_claim_block(claim, cite))
        lines.append("")

    lines.extend(
        [
            "## Verification summary",
            "",
            f"- **verified**: {report.verification_summary.verified}",
            f"- **single_source**: {report.verification_summary.single_source}",
            f"- **unverified**: {report.verification_summary.unverified}",
            "",
            "## Sources",
            "",
        ]
    )
    for url in brief.source_urls:
        lines.append(f"- {cite(url)}")
    lines.append("")
    lines.extend(footnotes)
    lines.append("")
    return "\n".join(lines)


def _claim_block(claim: CitedClaim, cite) -> str:
    status = claim.verification.value
    corro = ", ".join(claim.corroborating_urls) if claim.corroborating_urls else "none"
    return (
        f"> **{claim.statement}**  \n"
        f"> Status: `{status}` · Primary source: {cite(claim.source_url)}  \n"
        f"> Corroboration: {corro}  \n"
        f"> _{claim.confidence_note or ''}_"
    )


def write_outputs(report: IntelligenceReport, output_dir: Path) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    md_path = output_dir / "brief.md"
    json_path = output_dir / "brief.json"
    md_path.write_text(render_markdown(report), encoding="utf-8")
    json_path.write_text(json.dumps(report.model_dump_public(), indent=2), encoding="utf-8")
    return md_path, json_path