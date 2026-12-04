from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import logging

from fetcher import FetchResult, fetch_page
from parser import extract_links
from url_utils import get_host, is_same_host, normalize_url

logger = logging.getLogger(__name__)


@dataclass
class PageResult:
    url: str
    links: list[str]


class WebCrawler:
    def __init__(
        self,
        fetch_fn: Callable[[str], FetchResult | None] = fetch_page,
        max_workers: int = 10,
    ) -> None:
        if max_workers < 1:
            raise ValueError("max_workers must be at least 1")
        # Accepting fetch_fn makes it easy to swap in an offline fake during tests.
        self.fetch_fn = fetch_fn
        self.max_workers = max_workers

    def crawl(self, start_url: str) -> Iterator[PageResult]:
        """Crawl reachable HTML pages on start_url's exact host, yielding each result."""
        start = normalize_url(start_url)
        if start is None:
            raise ValueError(f"Invalid start URL: {start_url}")

        target_host = get_host(start)
        # Keep visited and to_visit on the main thread so workers don't share mutable state.
        visited: set[str] = {start}
        to_visit: list[str] = [start]

        def fetch_and_parse(url: str) -> PageResult | None:
            return self._crawl_page(url, target_host)

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            while to_visit:
                # Fetch the current breadth-first batch concurrently, then queue newly found links.
                batch, to_visit = to_visit, []
                pages = executor.map(fetch_and_parse, batch)

                for submitted_url, page in zip(batch, pages):
                    if page is None:
                        continue

                    # If a same-host redirect landed on a page we already visited, skip it.
                    if page.url != submitted_url:
                        if page.url in visited:
                            continue
                        visited.add(page.url)

                    # Only follow unseen links on the exact target subdomain.
                    for link in page.links:
                        if is_same_host(link, target_host) and link not in visited:
                            visited.add(link)
                            to_visit.append(link)

                    # Yield as we go so callers can stream output instead of buffering everything.
                    yield page

    def _crawl_page(self, url: str, target_host: str) -> PageResult | None:
        result = self.fetch_fn(url)
        if result is None:
            return None

        # Re-check the host after redirects so an internal link redirecting off-site is ignored.
        if not is_same_host(result.url, target_host):
            logger.info("Ignoring cross-domain redirect: %s -> %s", url, result.url)
            return None

        canonical_url = normalize_url(result.url)
        if canonical_url is None:
            return None

        # Use raw result.url as base so relative links respect any trailing slash from the server.
        links = extract_links(result.html, base_url=result.url)
        return PageResult(url=canonical_url, links=links)
