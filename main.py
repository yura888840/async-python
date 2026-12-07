import argparse
import asyncio


def main() -> None:
    parser = argparse.ArgumentParser(description="Scrape the book catalogue.")
    parser.add_argument("mode", choices=("sync", "async"), help="Execution mode")
    args = parser.parse_args()

    if args.mode == "sync":
        from sync.web_scraping import run_sync

        result = run_sync()
    else:
        from books_async.web_scraping_async import run_async

        result = asyncio.run(run_async())

    pages, books_count, errors_count, elapsed = result
    print(
        f"Catalogue pages: {pages}, Books: {books_count}, "
        f"Errors: {errors_count}, Elapsed: {elapsed:.2f} sec"
    )


if __name__ == "__main__":
    main()
