# agentic-web-researcher

Production-grade, open-source Python CLI and library for **deterministic multi-stage web research**. Given a company URL or technical topic, it crawls sources into clean Markdown, extracts strictly typed [Pydantic v2](https://docs.pydantic.dev/) intelligence schemas, cross-checks claims across pages, and writes a cited **brief.md** + **brief.json**.

Inspired by [Firecrawl](https://firecrawl.dev/) and agent frameworks like LangGraph / PydanticAI — with a focus on reproducible pipelines and zero-API-key offline demos.

## Architecture

```mermaid
flowchart TB
  subgraph inputs [Input]
    T[Target URL / fixture key]
  end
  subgraph s1 [Stage 1 — Crawler]
    FC[Firecrawl API]
    FX[Offline fixtures]
    LOC[HTML → Markdown fallback]
  end
  subgraph s2 [Stage 2 — Extractor]
    PB[CompanyBrief · PricingTier · TechStackSignal · CitedClaim]
  end
  subgraph s3 [Stage 3 — Verifier]
    CV[verified · single_source · unverified]
  end
  subgraph out [Output]
    MD[brief.md + footnotes]
    JS[brief.json]
  end
  T --> s1
  FC --> s1
  FX --> s1
  LOC --> s1
  s1 --> s2 --> s3 --> out
```

![web-researcher demo workflow](assets/demo.gif)

![Rich pipeline progress tree from web-researcher demo](assets/cli-pipeline.svg)

## Zero-API-key quickstart

Requires [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/your-org/agentic-web-researcher.git
cd agentic-web-researcher
uv sync --all-groups
uv run web-researcher demo
```

Outputs land in `./research_output/brief.md` and `brief.json`.

```bash
# Analyze a live site (local HTML crawl — no API key)
uv run web-researcher analyze https://example.com -o ./research_output

# Print JSON Schema for CompanyBrief
uv run web-researcher schema
```

If crawling or extraction fails (for example, no reachable HTML pages), the CLI prints a short error and exits with code `1` instead of a Python traceback.

### Optional: Firecrawl

```bash
export FIRECRAWL_API_KEY=fc-...
uv run web-researcher analyze https://company.example -o ./out
```

When `FIRECRAWL_API_KEY` is set, Stage 1 prefers Firecrawl; otherwise fixtures (`demo`, `acme-saas`) or local crawling apply.

## Sample brief excerpt

From `research_output/brief.md` after `uv run web-researcher demo`:

```markdown
# Intelligence Brief: Acme SaaS

## Product positioning

Acme SaaS is a **multi-tenant agentic operations platform** that helps developers
and enterprises ship reliable automations…

## Claims & verification

> **We are SOC 2 Type II certified and support SSO for enterprises.**
> Status: `verified` · Primary source: [^2]
> Corroboration: https://acme.saas.example/security

> **Our platform processes over 10 million workflow runs per month.**
> Status: `verified` · Primary source: [^2]

## Verification summary

- **verified**: 2
- **single_source**: 3
- **unverified**: 0
```

## Library usage

```python
from agentic_web_researcher import ResearchPipeline

report = ResearchPipeline().run("demo")
print(report.brief.product_positioning)
print(report.verification_summary)
```

## Development

```bash
uv run ruff check .
uv run pytest -q
```

CI runs Ruff + pytest on Python 3.11–3.13 (see `.github/workflows/ci.yml`).

## License

MIT — see [LICENSE](LICENSE).