import argparse
import logging

from crawler import PageResult, WebCrawler


def print_page(page: PageResult) -> None:
    print(f"Visited: {page.url}")
    for link in page.links:
        print(f"  - {link}")
    print()


def main() -> None:
    parser = argparse.ArgumentParser(description="Crawl pages on a single exact subdomain.")
    parser.add_argument("url", help="Starting URL (e.g. https://crawlme.monzo.com/)")
    parser.add_argument("--max-workers", type=int, default=10, help="Concurrent workers (default: 10)")
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable debug logging")
    args = parser.parse_args()

    # Logs go to stderr by default, keeping crawled URL output on stdout clean.
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.WARNING,
        format="%(levelname)s: %(message)s",
    )

    try:
        crawler = WebCrawler(max_workers=args.max_workers)
        for page in crawler.crawl(args.url):
            print_page(page)
    except ValueError as exc:
        parser.error(str(exc))
    except KeyboardInterrupt:
        # Allow clean Ctrl+C shutdown on large sites.
        print("\nStopped.")


if __name__ == "__main__":
    main()
