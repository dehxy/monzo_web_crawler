import threading

import pytest

from crawler import WebCrawler
from fetcher import FetchResult


def make_fake_fetcher(pages: dict[str, FetchResult | None]):
    "Build an in-memory fetch function that records every URL it was called with."
    fetched: list[str] = []
    lock = threading.Lock()

    def fake_fetch(url: str) -> FetchResult | None:
        with lock:
            fetched.append(url)
        return pages.get(url)

    return fake_fetch, fetched


def test_crawl_handles_cycles() -> None:
    fetch_fn, fetched = make_fake_fetcher(
        {
            "https://crawlme.monzo.com/": FetchResult(
                url="https://crawlme.monzo.com/",
                html='<a href="/b">B</a><a href="/">Self</a>',
            ),
            "https://crawlme.monzo.com/b": FetchResult(
                url="https://crawlme.monzo.com/b",
                html='<a href="/">Back</a>',
            ),
        }
    )

    crawler = WebCrawler(fetch_fn=fetch_fn, max_workers=4)
    results = list(crawler.crawl("https://crawlme.monzo.com/"))

    assert {p.url for p in results} == {
        "https://crawlme.monzo.com/",
        "https://crawlme.monzo.com/b",
    }
    assert len(fetched) == 2


def test_crawl_stays_on_exact_subdomain() -> None:
    fetch_fn, fetched = make_fake_fetcher(
        {
            "https://crawlme.monzo.com/": FetchResult(
                url="https://crawlme.monzo.com/",
                html="""
                <a href="/internal">Internal</a>
                <a href="https://monzo.com/">Parent domain</a>
                <a href="https://community.monzo.com/">Other subdomain</a>
                <a href="https://facebook.com/monzo">External</a>
                """,
            ),
            "https://crawlme.monzo.com/internal": FetchResult(
                url="https://crawlme.monzo.com/internal",
                html="<p>Leaf</p>",
            ),
        }
    )

    crawler = WebCrawler(fetch_fn=fetch_fn, max_workers=4)
    results = {p.url: p.links for p in crawler.crawl("https://crawlme.monzo.com/")}

    assert set(results.keys()) == {
        "https://crawlme.monzo.com/",
        "https://crawlme.monzo.com/internal",
    }
    assert set(fetched) == {
        "https://crawlme.monzo.com/",
        "https://crawlme.monzo.com/internal",
    }
    assert results["https://crawlme.monzo.com/"] == [
        "https://crawlme.monzo.com/internal",
        "https://monzo.com/",
        "https://community.monzo.com/",
        "https://facebook.com/monzo",
    ]


def test_crawl_deduplicates_relative_links_and_fragments() -> None:
    fetch_fn, fetched = make_fake_fetcher(
        {
            "https://crawlme.monzo.com/": FetchResult(
                url="https://crawlme.monzo.com/",
                html="""
                <a href="/about">One</a>
                <a href="/about/">Two</a>
                <a href="about#team">Three</a>
                <a href="./about#contact">Four</a>
                <a href="mailto:help@monzo.com">Ignored</a>
                """,
            ),
            "https://crawlme.monzo.com/about": FetchResult(
                url="https://crawlme.monzo.com/about",
                html="<p>About</p>",
            ),
        }
    )

    crawler = WebCrawler(fetch_fn=fetch_fn, max_workers=4)
    results = list(crawler.crawl("https://crawlme.monzo.com/"))

    assert {p.url for p in results} == {
        "https://crawlme.monzo.com/",
        "https://crawlme.monzo.com/about",
    }
    assert fetched.count("https://crawlme.monzo.com/about") == 1


def test_crawl_ignores_cross_domain_redirects() -> None:
    fetch_fn, fetched = make_fake_fetcher(
        {
            "https://crawlme.monzo.com/": FetchResult(
                url="https://crawlme.monzo.com/",
                html='<a href="/out">Out</a><a href="/stay">Stay</a>',
            ),
            "https://crawlme.monzo.com/out": FetchResult(
                url="https://monzo.com/careers",
                html='<a href="https://monzo.com/secret">Secret</a>',
            ),
            "https://crawlme.monzo.com/stay": FetchResult(
                url="https://crawlme.monzo.com/stay",
                html="<p>Internal</p>",
            ),
        }
    )

    crawler = WebCrawler(fetch_fn=fetch_fn, max_workers=4)
    results = list(crawler.crawl("https://crawlme.monzo.com/"))

    assert {p.url for p in results} == {
        "https://crawlme.monzo.com/",
        "https://crawlme.monzo.com/stay",
    }
    assert "https://monzo.com/secret" not in fetched


def test_crawl_deduplicates_same_host_redirects_and_resolves_relative_links() -> None:
    fetch_fn, _ = make_fake_fetcher(
        {
            "https://crawlme.monzo.com/": FetchResult(
                url="https://crawlme.monzo.com/",
                html='<a href="/docs">Docs</a>',
            ),
            "https://crawlme.monzo.com/docs": FetchResult(
                url="https://crawlme.monzo.com/docs/",
                html='<a href="guide">Guide</a><a href="/docs-alias">Alias</a>',
            ),
            "https://crawlme.monzo.com/docs/guide": FetchResult(
                url="https://crawlme.monzo.com/docs/guide",
                html="<p>Guide</p>",
            ),
            "https://crawlme.monzo.com/docs-alias": FetchResult(
                url="https://crawlme.monzo.com/docs/",
                html='<a href="guide">Guide</a>',
            ),
        }
    )

    crawler = WebCrawler(fetch_fn=fetch_fn, max_workers=2)
    urls = [p.url for p in crawler.crawl("https://crawlme.monzo.com/")]

    assert sorted(urls) == [
        "https://crawlme.monzo.com/",
        "https://crawlme.monzo.com/docs",
        "https://crawlme.monzo.com/docs/guide",
    ]
    assert urls.count("https://crawlme.monzo.com/docs") == 1


def test_crawl_continues_past_failing_and_non_html_pages() -> None:
    fetch_fn, _ = make_fake_fetcher(
        {
            "https://crawlme.monzo.com/": FetchResult(
                url="https://crawlme.monzo.com/",
                html='<a href="/broken">Broken</a><a href="/file.pdf">PDF</a><a href="/ok">OK</a>',
            ),
            "https://crawlme.monzo.com/broken": None,
            "https://crawlme.monzo.com/file.pdf": None,
            "https://crawlme.monzo.com/ok": FetchResult(
                url="https://crawlme.monzo.com/ok",
                html="<p>OK</p>",
            ),
        }
    )

    crawler = WebCrawler(fetch_fn=fetch_fn, max_workers=4)
    results = list(crawler.crawl("https://crawlme.monzo.com/"))

    assert {p.url for p in results} == {
        "https://crawlme.monzo.com/",
        "https://crawlme.monzo.com/ok",
    }


def test_crawler_validates_inputs() -> None:
    fetch_fn, _ = make_fake_fetcher({})

    with pytest.raises(ValueError):
        WebCrawler(fetch_fn=fetch_fn, max_workers=0)

    crawler = WebCrawler(fetch_fn=fetch_fn)
    with pytest.raises(ValueError):
        list(crawler.crawl("mailto:test@monzo.com"))
