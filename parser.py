from bs4 import BeautifulSoup

from url_utils import normalize_url


def extract_links(html: str, base_url: str) -> list[str]:
    """Return unique, normalised HTTP(S) links found in an HTML page."""
    soup = BeautifulSoup(html, "html.parser")
    links: list[str] = []
    # Track seen URLs separately so we remove duplicates while preserving order.
    seen: set[str] = set()

    for tag in soup.find_all("a", href=True):
        href = tag.get("href")
        if not isinstance(href, str):
            continue

        url = normalize_url(href, base_url=base_url)
        if url and url not in seen:
            seen.add(url)
            links.append(url)

    return links
