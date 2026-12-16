"""Stage 1 — crawl web sources into clean Markdown."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from markdownify import markdownify as md

FIXTURE_ROOT = Path(__file__).resolve().parent / "fixtures"


@dataclass(frozen=True)
class CrawledPage:
    url: str
    title: str
    markdown: str
    source: str  # "firecrawl" | "fixture" | "local"


class CrawlerAdapter:
    """Firecrawl when configured; otherwise fixtures or local HTML fetch."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        timeout: float = 30.0,
        max_pages: int = 8,
    ) -> None:
        self.api_key = api_key or os.environ.get("FIRECRAWL_API_KEY")
        self.timeout = timeout
        self.max_pages = max_pages

    def crawl(self, target: str) -> list[CrawledPage]:
        target = target.strip()
        if self._is_fixture_target(target):
            return self._crawl_fixtures(target)
        if self.api_key:
            pages = self._crawl_firecrawl(target)
            if pages:
                return pages
        return self._crawl_local(target)

    def _is_fixture_target(self, target: str) -> bool:
        slug = self._fixture_slug(target)
        return (FIXTURE_ROOT / slug).is_dir()

    def _fixture_slug(self, target: str) -> str:
        t = target.lower().strip()
        if t in ("demo", "fixture:acme", "acme-saas"):
            return "acme-saas"
        if t.startswith("fixture:"):
            return t.split(":", 1)[1]
        parsed = urlparse(target if "://" in target else f"https://{target}")
        host = (parsed.netloc or parsed.path).lower()
        host = host.removeprefix("www.")
        if host in ("acme-saas.example", "acme-saas.example.com", "demo.local"):
            return "acme-saas"
        return re.sub(r"[^a-z0-9-]+", "-", host).strip("-") or "acme-saas"

    def _crawl_fixtures(self, target: str) -> list[CrawledPage]:
        slug = self._fixture_slug(target)
        base = FIXTURE_ROOT / slug
        if not base.is_dir():
            raise FileNotFoundError(f"No fixture pack for target: {target}")
        pages: list[CrawledPage] = []
        for path in sorted(base.glob("*.md")):
            meta_path = path.with_suffix(".meta.json")
            url = f"https://{slug.replace('-', '.')}.example/{path.stem}"
            if meta_path.is_file():
                import json

                meta = json.loads(meta_path.read_text(encoding="utf-8"))
                url = meta.get("url", url)
                title = meta.get("title", path.stem.replace("-", " ").title())
            else:
                title = path.stem.replace("-", " ").title()
            pages.append(
                CrawledPage(
                    url=url,
                    title=title,
                    markdown=path.read_text(encoding="utf-8"),
                    source="fixture",
                )
            )
        return pages[: self.max_pages]

    def _crawl_firecrawl(self, target: str) -> list[CrawledPage]:
        url = target if urlparse(target).scheme else f"https://{target}"
        try:
            from firecrawl import FirecrawlApp  # type: ignore[import-untyped]
        except ImportError:
            return self._crawl_firecrawl_http(url)
        app = FirecrawlApp(api_key=self.api_key)
        result = app.scrape_url(url, params={"formats": ["markdown"]})
        md_text = ""
        title = url
        if isinstance(result, dict):
            md_text = result.get("markdown") or result.get("data", {}).get("markdown") or ""
            meta = result.get("metadata") or result.get("data", {}).get("metadata") or {}
            title = meta.get("title") or title
        if not md_text:
            return []
        return [CrawledPage(url=url, title=title, markdown=md_text, source="firecrawl")]

    def _crawl_firecrawl_http(self, url: str) -> list[CrawledPage]:
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        body = {"url": url, "formats": ["markdown"]}
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post("https://api.firecrawl.dev/v1/scrape", headers=headers, json=body)
            if resp.status_code >= 400:
                return []
            data = resp.json()
        md_text = data.get("data", {}).get("markdown") or data.get("markdown") or ""
        meta = data.get("data", {}).get("metadata") or {}
        title = meta.get("title") or url
        if not md_text:
            return []
        return [CrawledPage(url=url, title=title, markdown=md_text, source="firecrawl")]

    def _crawl_local(self, target: str) -> list[CrawledPage]:
        seed = target if urlparse(target).scheme else f"https://{target}"
        visited: set[str] = set()
        queue = [seed]
        pages: list[CrawledPage] = []
        base_host = urlparse(seed).netloc

        with httpx.Client(
            timeout=self.timeout,
            follow_redirects=True,
            headers={"User-Agent": "agentic-web-researcher/0.1 (+https://github.com)"},
        ) as client:
            while queue and len(pages) < self.max_pages:
                url = queue.pop(0)
                if url in visited:
                    continue
                visited.add(url)
                try:
                    resp = client.get(url)
                    resp.raise_for_status()
                except httpx.HTTPError:
                    continue
                content_type = resp.headers.get("content-type", "")
                if "html" not in content_type and "<html" not in resp.text[:500].lower():
                    continue
                soup = BeautifulSoup(resp.text, "html.parser")
                title_tag = soup.find("title")
                title = title_tag.get_text(strip=True) if title_tag else url
                markdown = _html_to_markdown(resp.text)
                pages.append(
                    CrawledPage(
                        url=str(resp.url),
                        title=title,
                        markdown=markdown,
                        source="local",
                    )
                )
                for link in soup.find_all("a", href=True):
                    href = urljoin(str(resp.url), link["href"])
                    parsed = urlparse(href)
                    if parsed.scheme not in ("http", "https"):
                        continue
                    if parsed.netloc != base_host:
                        continue
                    clean = f"{parsed.scheme}://{parsed.netloc}{parsed.path}".rstrip("/")
                    if clean not in visited and clean not in queue:
                        queue.append(clean)
        if not pages:
            raise RuntimeError(
                f"Could not crawl {target!r} locally. "
                "Set FIRECRAWL_API_KEY or use demo / acme-saas for offline fixtures."
            )
        return pages


def _html_to_markdown(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "noscript"]):
        tag.decompose()
    text = md(str(soup), heading_style="ATX", bullets="-")
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text