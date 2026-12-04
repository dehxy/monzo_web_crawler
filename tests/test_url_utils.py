from parser import extract_links
from url_utils import is_same_host, normalize_url


def test_normalize_url_trailing_slashes_and_case() -> None:
    assert normalize_url("https://crawlme.monzo.com") == "https://crawlme.monzo.com/"
    assert normalize_url("https://crawlme.monzo.com/") == "https://crawlme.monzo.com/"
    assert normalize_url("https://crawlme.monzo.com/about/") == "https://crawlme.monzo.com/about"
    assert normalize_url("HTTPS://CRAWLME.MONZO.COM/About/") == "https://crawlme.monzo.com/About"


def test_normalize_url_relative_fragments_and_queries() -> None:
    base = "https://crawlme.monzo.com/docs/"
    assert normalize_url("guide.html", base_url=base) == "https://crawlme.monzo.com/docs/guide.html"
    assert normalize_url("../faq#top", base_url=base) == "https://crawlme.monzo.com/faq"
    assert normalize_url("/search?page=2#results", base_url=base) == "https://crawlme.monzo.com/search?page=2"
    assert normalize_url("#section", base_url=base) == "https://crawlme.monzo.com/docs"


def test_normalize_url_ignores_non_http_schemes() -> None:
    assert normalize_url("") is None
    assert normalize_url("mailto:help@monzo.com") is None
    assert normalize_url("tel:+441234567890") is None
    assert normalize_url("javascript:void(0)") is None
    assert normalize_url("ftp://crawlme.monzo.com/file.txt") is None


def test_is_same_host_exact_subdomain() -> None:
    assert is_same_host("https://crawlme.monzo.com/page", "crawlme.monzo.com") is True
    assert is_same_host("https://CRAWLME.MONZO.COM/", "crawlme.monzo.com") is True
    assert is_same_host("https://monzo.com/", "crawlme.monzo.com") is False
    assert is_same_host("https://community.monzo.com/", "crawlme.monzo.com") is False
    assert is_same_host("https://facebook.com/monzo", "crawlme.monzo.com") is False
    assert is_same_host("https://evilcrawlme.monzo.com/", "crawlme.monzo.com") is False


def test_extract_links_deduplicates_and_filters() -> None:
    html = """
    <html><body>
      <a href="/about">About</a>
      <a href="/about/">About slash</a>
      <a href="/about#team">About fragment</a>
      <a href="mailto:test@monzo.com">Email</a>
      <a href="https://monzo.com/">Monzo</a>
      <a>No href</a>
    </body></html>
    """
    assert extract_links(html, base_url="https://crawlme.monzo.com/") == [
        "https://crawlme.monzo.com/about",
        "https://monzo.com/",
    ]
