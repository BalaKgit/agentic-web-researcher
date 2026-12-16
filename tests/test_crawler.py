from agentic_web_researcher.crawler import CrawlerAdapter


def test_fixture_crawl_demo_target():
    crawler = CrawlerAdapter()
    pages = crawler.crawl("demo")
    assert len(pages) >= 3
    assert all(p.source == "fixture" for p in pages)
    assert any("Acme SaaS" in p.markdown for p in pages)


def test_html_to_markdown_via_local_monkeypatch(tmp_path, monkeypatch):
    html = """
    <html><head><title>Local Co</title></head>
    <body><h1>Local Co</h1><p>We use Python and React.</p>
    <a href="/about">About</a></body></html>
    """
    about = "<html><head><title>About</title></head><body><p>About page</p></body></html>"

    class FakeResponse:
        def __init__(self, url, text):
            self.url = url
            self.text = text
            self.headers = {"content-type": "text/html"}

        def raise_for_status(self):
            return None

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, url):
            if url.endswith("/about"):
                return FakeResponse("https://example.com/about", about)
            return FakeResponse("https://example.com/", html)

    monkeypatch.delenv("FIRECRAWL_API_KEY", raising=False)
    monkeypatch.setattr("agentic_web_researcher.crawler.httpx.Client", FakeClient)
    crawler = CrawlerAdapter(max_pages=2)
    pages = crawler.crawl("example.com")
    assert pages
    assert pages[0].source == "local"
    assert "Python" in pages[0].markdown