from urllib.parse import urljoin, urlparse, urlunparse


def normalize_url(raw_url: str, base_url: str | None = None) -> str | None:
    """Resolve and normalise a URL for deduplication, or return None if not HTTP(S)."""
    cleaned = raw_url.strip()
    if not cleaned and base_url is None:
        return None

    try:
        # Resolve relative links (e.g. "/about") against the page they came from.
        resolved = urljoin(base_url, cleaned) if base_url else cleaned
        parsed = urlparse(resolved)
    except ValueError:
        return None

    # Ignore mailto:, tel:, javascript:, or anything without a host.
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https") or not parsed.netloc:
        return None

    netloc = parsed.netloc.lower()
    # Strip trailing slash so /about and /about/ map to the same URL, keeping "/" for root.
    path = parsed.path.rstrip("/") or "/"
    # Drop #fragments (same page) and legacy params, but keep query strings (?page=2).
    return urlunparse((scheme, netloc, path, "", parsed.query, ""))


def get_host(url: str) -> str:
    return urlparse(url).netloc.lower()


def is_same_host(url: str, target_host: str) -> bool:
    # Exact match keeps us on one subdomain (crawlme.monzo.com != monzo.com).
    host = get_host(url)
    return bool(host) and host == target_host.lower()
