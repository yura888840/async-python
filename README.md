# Sync and async web scraping in Python

This project compares two ways to scrape [Books to Scrape](https://books.toscrape.com/). Both modes follow catalogue pages in order and fetch details for up to three books per page. The synchronous version fetches one book at a time. The asynchronous version uses `asyncio` to fetch multiple books concurrently.

## Run

Use Python 3.9 or later. From the repository root, install the dependencies and run either mode.

```bash
python -m pip install -e .
async-python sync
async-python async
```

Both modes overwrite `books.json` in the current directory. Sync mode also writes `errors.json`. The terminal summary shows pages visited, books collected, errors, and elapsed time so you can compare the two modes.

The CLI lives in `src/async_python/main.py`. Shared settings are in `config.py`. You can also run `python -m async_python.main sync` or `python -m async_python.main async` after installation.
