"""Stage 2 — extract strictly typed intelligence from crawled Markdown."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable

from agentic_web_researcher.crawler import CrawledPage
from agentic_web_researcher.models import (
    CitedClaim,
    CompanyBrief,
    PricingTier,
    TechStackSignal,
)

TECH_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("language", re.compile(r"\b(Python|TypeScript|JavaScript|Go|Rust|Java)\b", re.I)),
    ("framework", re.compile(r"\b(React|Next\.js|FastAPI|Django|Flask|Vue\.js)\b", re.I)),
    ("data", re.compile(r"\b(PostgreSQL|Redis|MongoDB|Snowflake|Kafka)\b", re.I)),
    ("cloud", re.compile(r"\b(AWS|GCP|Azure|Vercel|Kubernetes|Docker)\b", re.I)),
]

AUDIENCE_HINTS = re.compile(
    r"(developers?|engineering teams?|enterprises?|startups?|SMBs?|"
    r"product teams?|security teams?|data teams?)",
    re.I,
)


class SchemaExtractor:
    """Deterministic structured extraction with verbatim quote spans."""

    def extract(self, target: str, pages: Iterable[CrawledPage]) -> CompanyBrief:
        page_list = list(pages)
        if not page_list:
            raise ValueError("No pages to extract from")

        primary = page_list[0]
        canonical = self._canonical_name(primary)
        tagline = self._extract_tagline(primary.markdown)
        positioning = self._extract_positioning(page_list)
        audience = self._extract_audience(page_list)
        pricing = self._extract_pricing(page_list)
        tech = self._extract_tech_stack(page_list)
        claims = self._extract_claims(page_list)

        return CompanyBrief(
            target=target,
            canonical_name=canonical,
            tagline=tagline,
            product_positioning=positioning,
            target_audience=audience,
            pricing_tiers=pricing,
            tech_stack=tech,
            claims=claims,
            source_urls=[p.url for p in page_list],
        )

    def _canonical_name(self, page: CrawledPage) -> str | None:
        for line in page.markdown.splitlines():
            stripped = line.strip()
            if stripped.startswith("# "):
                return stripped[2:].strip()
        return page.title or None

    def _extract_tagline(self, markdown: str) -> str | None:
        lines = [ln.strip() for ln in markdown.splitlines() if ln.strip()]
        for i, line in enumerate(lines):
            if line.startswith("# ") and i + 1 < len(lines):
                candidate = lines[i + 1]
                if not candidate.startswith("#") and len(candidate) < 200:
                    return candidate
        return None

    def _extract_positioning(self, pages: list[CrawledPage]) -> str | None:
        section_re = re.compile(
            r"(?:^|\n)#+\s*(?:product|positioning|overview|about)\s*\n+([\s\S]*?)(?=\n#|\Z)",
            re.I,
        )
        for page in pages:
            match = section_re.search(page.markdown)
            if match:
                block = match.group(1).strip()
                para = block.split("\n\n")[0].strip()
                if para:
                    return para[:500]
        for page in pages:
            for para in page.markdown.split("\n\n"):
                p = para.strip()
                if len(p) > 80 and "platform" in p.lower():
                    return p[:500]
        return None

    def _extract_audience(self, pages: list[CrawledPage]) -> list[str]:
        found: dict[str, None] = {}
        for page in pages:
            for m in AUDIENCE_HINTS.finditer(page.markdown):
                label = m.group(0).lower()
                if label.endswith("s") and not label.endswith("ss"):
                    normalized = label
                else:
                    normalized = label + "s" if not label.endswith("s") else label
                found[normalized] = None
        section_re = re.compile(r"#+\s*target audience\s*\n+([\s\S]*?)(?=\n#|\Z)", re.I)
        for page in pages:
            match = section_re.search(page.markdown)
            if match:
                for line in match.group(1).splitlines():
                    line = line.strip().lstrip("-* ").strip()
                    if line:
                        found[line.lower()] = None
        return sorted(found.keys())

    def _extract_pricing(self, pages: list[CrawledPage]) -> list[PricingTier]:
        tiers: list[PricingTier] = []
        table_re = re.compile(
            r"\|?\s*(plan|tier|name)\s*\|.*price.*\n\|[-| :]+\n((?:\|.*\n)+)",
            re.I,
        )
        bullet_re = re.compile(
            r"^[-*]\s*\*\*(?P<name>[^*]+)\*\*[^—–-]*[—–-]\s*(?P<price>\$[\d.,]+(?:/mo|/month)?)",
            re.M | re.I,
        )
        for page in pages:
            for match in table_re.finditer(page.markdown):
                rows = match.group(2).strip().splitlines()
                for row in rows:
                    cols = [c.strip() for c in row.strip("|").split("|")]
                    if len(cols) < 2:
                        continue
                    name, price = cols[0], cols[1]
                    features = cols[2:] if len(cols) > 2 else []
                    period = None
                    if "/mo" in price.lower() or "month" in price.lower():
                        period = "monthly"
                    tiers.append(
                        PricingTier(
                            name=name,
                            price=price,
                            billing_period=period,
                            features=features,
                            source_url=page.url,
                            quote=row.strip(),
                        )
                    )
            for match in bullet_re.finditer(page.markdown):
                tiers.append(
                    PricingTier(
                        name=match.group("name").strip(),
                        price=match.group("price").strip(),
                        billing_period="monthly"
                        if "mo" in match.group("price").lower()
                        else None,
                        source_url=page.url,
                        quote=match.group(0).strip(),
                    )
                )
        return _dedupe_pricing(tiers)

    def _extract_tech_stack(self, pages: list[CrawledPage]) -> list[TechStackSignal]:
        signals: list[TechStackSignal] = []
        for page in pages:
            for category, pattern in TECH_PATTERNS:
                for m in pattern.finditer(page.markdown):
                    tech = m.group(1)
                    start = max(0, m.start() - 40)
                    end = min(len(page.markdown), m.end() + 40)
                    quote = page.markdown[start:end].replace("\n", " ").strip()
                    signals.append(
                        TechStackSignal(
                            category=category,
                            technology=tech,
                            evidence=f"Mentioned in {page.title}",
                            source_url=page.url,
                            quote=quote,
                        )
                    )
        return _dedupe_tech(signals)

    def _extract_claims(self, pages: list[CrawledPage]) -> list[CitedClaim]:
        claims: list[CitedClaim] = []
        claim_line = re.compile(r"^[-*]\s+(.+)$", re.M)
        for page in pages:
            in_claims = False
            for line in page.markdown.splitlines():
                if re.match(r"#+\s*key claims\s*$", line.strip(), re.I):
                    in_claims = True
                    continue
                if in_claims and line.strip().startswith("#"):
                    in_claims = False
                if in_claims and line.strip().startswith(("-", "*")):
                    statement = line.strip().lstrip("-* ").strip()
                    if len(statement) < 12:
                        continue
                    cid = _claim_id(statement)
                    claims.append(
                        CitedClaim(
                            claim_id=cid,
                            statement=statement,
                            source_url=page.url,
                            quote=statement,
                        )
                    )
            for m in claim_line.finditer(page.markdown):
                text = m.group(1).strip()
                if text.lower().startswith(("claim:", "we ")) or "SOC 2" in text:
                    cid = _claim_id(text)
                    claims.append(
                        CitedClaim(
                            claim_id=cid,
                            statement=text,
                            source_url=page.url,
                            quote=text,
                        )
                    )
        return _dedupe_claims(claims)


def _claim_id(statement: str) -> str:
    return hashlib.sha256(statement.encode()).hexdigest()[:12]


def _dedupe_pricing(tiers: list[PricingTier]) -> list[PricingTier]:
    seen: set[tuple[str, str | None]] = set()
    out: list[PricingTier] = []
    for t in tiers:
        key = (t.name.lower(), t.price)
        if key in seen:
            continue
        seen.add(key)
        out.append(t)
    return out


def _dedupe_tech(signals: list[TechStackSignal]) -> list[TechStackSignal]:
    seen: set[tuple[str, str]] = set()
    out: list[TechStackSignal] = []
    for s in signals:
        key = (s.technology.lower(), s.source_url)
        if key in seen:
            continue
        seen.add(key)
        out.append(s)
    return out


def _dedupe_claims(claims: list[CitedClaim]) -> list[CitedClaim]:
    by_id: dict[str, CitedClaim] = {}
    for c in claims:
        if c.claim_id not in by_id:
            by_id[c.claim_id] = c
    return list(by_id.values())