# Monzo Web Crawler

A simple concurrent web crawler written in Python 3.10+. Given a starting URL, it crawls pages on that exact subdomain and prints each visited URL along with the links found on that page.

## Architecture

```text
main.py (CLI)
   |
   v
crawler.py  (BFS batches, owns visited & to_visit on main thread)
   |-- fetcher.py    (requests.get, timeouts, HTML check)
   |-- parser.py     (BeautifulSoup link extraction)
   +-- url_utils.py  (normalisation + exact subdomain check)

tests/  (offline pytest suite using an in-memory fake fetch function)
```

## Setup & Usage

Create a virtual environment and install dependencies:

```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# macOS / Linux:      source .venv/bin/activate
pip install -r requirements.txt
```

Run the crawler:

```bash
python main.py https://crawlme.monzo.com/
```

Optional flags:
- `--max-workers N` (default `10`)
- `-v` / `--verbose` for debug logs

Run tests (100% offline):

```bash
pytest -v
```

Note: `https://crawlme.monzo.com/` serves tens of thousands of paginated product and blog pages, so output streams as pages are visited and you can stop at any time with `Ctrl+C`.

## Design Notes & Trade-offs

- **Concurrency (`ThreadPoolExecutor` + `executor.map`):** Crawling is mostly waiting on network I/O, so a thread pool gives good concurrency while keeping the code synchronous and readable. Crawling in breadth-first batches with `executor.map` keeps the loop short and predictable. The trade-off is that a slow page in a batch delays starting the next batch; for tighter throughput I would switch to `concurrent.futures.wait(..., FIRST_COMPLETED)`.
- **No locks needed for `visited`:** Worker threads only fetch and parse a single page and return a `PageResult`. All updates to `visited` and `to_visit` happen on the main thread, avoiding shared mutable state and locking complexity.
- **Stateless HTTP fetching:** `fetch_page` uses plain `requests.get()` with `(5.0, 10.0)` connect/read timeouts, skipping non-2xx responses and non-HTML payloads. Passing `fetch_fn` into `WebCrawler` makes testing easy without mocking `requests`.
- **Subdomain & redirect rules:** Host matching compares the exact lowercased `netloc`, so `monzo.com` and `community.monzo.com` are not crawled when starting from `crawlme.monzo.com`. After redirects, `response.url` is checked again so internal links that redirect off-host are ignored.
- **URL normalisation:** Fragments are stripped, trailing slashes are normalised for deduplication, and non-HTTP schemes (`mailto:`, `tel:`, `javascript:`) are ignored. Relative links are resolved against the raw `response.url` before normalisation so directory-relative links work properly. Query strings are kept since parameters like `?page=2` often represent different pages.
- **Printed links:** Each visited page prints all unique HTTP(S) links found on it (including external links), while only same-subdomain links are followed.

## What I Would Add for Production

- Per-thread `requests.Session` connection pooling (HTTP keep-alive) to avoid a fresh TCP/TLS handshake per request.
- `robots.txt` support (`urllib.robotparser`) and per-host rate limiting, plus retries with backoff for `429` / `5xx` responses.
- Configurable `--max-pages`, `--max-depth`, and response size caps to guard against infinite pages or huge payloads.
- Structured logging and metrics (pages/sec, status codes, errors, latency).
- For large-scale crawling across multiple machines: move the frontier queue and visited set out of memory into Kafka/SQS and Redis.
