from dataclasses import dataclass
import logging

import requests

logger = logging.getLogger(__name__)

# (connect_timeout, read_timeout) in seconds so slow servers can't hang a worker.
TIMEOUT: tuple[float, float] = (5.0, 10.0)


@dataclass
class FetchResult:
    url: str
    html: str


def fetch_page(url: str, timeout: tuple[float, float] = TIMEOUT) -> FetchResult | None:
    """Fetch an HTML page. Returns None on errors, non-2xx responses, or non-HTML content."""
    try:
        response = requests.get(url, timeout=timeout)
    except requests.RequestException as exc:
        logger.warning("Request failed for %s: %s", url, exc)
        return None

    if not response.ok:
        logger.warning("Skipping %s (HTTP %s)", url, response.status_code)
        return None

    # Only parse HTML responses (skip PDFs, images, JSON, etc.).
    content_type = response.headers.get("Content-Type", "")
    if not content_type.lower().startswith("text/html"):
        logger.debug("Skipping non-HTML response for %s (%s)", response.url, content_type)
        return None

    # Store response.url so callers see the final URL after any HTTP redirects.
    return FetchResult(url=response.url, html=response.text)
