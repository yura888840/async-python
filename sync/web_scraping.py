import time
import httpx
from httpx import HTTPError
from bs4 import BeautifulSoup
from urllib.parse import urljoin
import json

BASE_URL = "https://books.toscrape.com/catalogue/"

BOOK_LINK_CSS_SELECTOR = 'article.product_pod h3 a'
NEXT_PAGE_CSS_SELECTOR = "li.next a"

BOOKS_PER_PAGE = 3
MAX_PAGES = 301
MAX_RETRIES = 3

def get_start_url():
    return f"{BASE_URL}page-1.html"

def get_document(client, url):
    start = time.perf_counter()

    for retry_count in range(MAX_RETRIES + 1):
        try:
            response = client.get(url)
            response.raise_for_status()

        except httpx.ReadTimeout as e:
            if retry_count == MAX_RETRIES:
                return None, time.perf_counter() - start, e

            delay = 0.25 * (2 ** retry_count)

            print(
                f"ReadTimeout: {url}. Retry {retry_count + 1}/{MAX_RETRIES} "
                f"in {delay} s"
            )

        except httpx.HTTPStatusError as e:
            status_code = e.response.status_code

            if status_code == 404:
                print(f"Not found: {url}")

            if status_code != 429 or retry_count == MAX_RETRIES:
                return None, time.perf_counter() - start, e

            retry_after = e.response.headers.get("Retry-After", "").strip()

            if retry_after.isascii() and retry_after.isdigit():
                delay = int(retry_after)
            else:
                delay = 0.25 * (2 ** retry_count)

            print(
                f"HTTP 429: {url}. Retry {retry_count + 1}/{MAX_RETRIES} "
                f"in {delay} s"
            )

        except httpx.HTTPError as e:
            return None, time.perf_counter() - start, e

        else:
            if retry_count > 0:
                print(f"Retry {retry_count}/{MAX_RETRIES} fixed: {url}")

            return response.text, time.perf_counter() - start, None

        time.sleep(delay)

def extract_book_data(soup, link):
    title = soup.find("h1")
    if title is None:
        raise ValueError("На странице книги отсутствует h1")

    description = soup.select_one("div#product_description + p")
    return {
        "title": title.get_text(strip=True),
        "description": description.get_text(strip=True) if description else None,
        "link": link,
    }

def crawl_book_pages(client, soup, page_url, errors):
    page_books = []

    for anchor in soup.select(BOOK_LINK_CSS_SELECTOR + "[href]", limit=3):
        link = urljoin(page_url, anchor["href"])
        html, req_time, error = get_document(client, link)

        if error is not None:
            errors.append(
                {
                    "url": link,
                    "error": str(error),
                    "req_time": req_time,
                    "type": type(error).__name__,
                    "status": (
                        error.response.status_code
                        if isinstance(error, httpx.HTTPStatusError)
                        else None
                    ),
                })
            print(f"Error loading {link}: {error}")
            continue

        book_soup = BeautifulSoup(html, "html.parser")
        try:
            page_books.append(extract_book_data(book_soup, link))
        except ValueError as error:
            errors.append({"url": link, "error": str(error), "req_time": req_time})
            print(f"Error parsing {link}: {error}")

    return page_books

def run_sync():
    start = time.perf_counter()
    books = []
    errors = []
    pages_read = 0
    url = get_start_url()

    with httpx.Client(timeout=0.5, trust_env=False) as client:
        while url and pages_read < 300:
            html, req_time, error = get_document(client, url)

            if error is not None:
                errors.append({"url": url, "error": str(error), "req_time": req_time})
                print(f"Error loading {url}: {error}")
                break

            pages_read += 1
            soup = BeautifulSoup(html, "html.parser")
            page_books = crawl_book_pages(client, soup, url, errors)
            books.extend(page_books)

            next_page = soup.select_one(NEXT_PAGE_CSS_SELECTOR + "[href]")
            url = urljoin(url, next_page["href"]) if next_page else None

    with open("books.json", "w", encoding="utf-8") as file:
        json.dump(books, file, indent=4, ensure_ascii=False)

    with open("errors.json", "w", encoding="utf-8") as file:
        json.dump(errors, file, indent=4, ensure_ascii=False)

    elapsed = time.perf_counter() - start
    return pages_read, len(books), len(errors), elapsed

if __name__ == "__main__":
    pages, books_count, errors_count, elapsed = run_sync()
    print(
        f"Catalogue pages: {pages}, Books: {books_count}, "
        f"Errors: {errors_count}, Elapsed: {elapsed:.2f} sec"
    )


# //article[@class='product_pod']/h3/a/@title

# css selector
#  article.product_pod h3 a

# По CSS-селектору
#cards = soup.select("article.product_pod")

# То же самое через find_all() — тег и класс передаются отдельно
#cards = soup.find_all("article", class_="product_pod")


# Catalogue pages: 50, Books: 143, Errors: 7, Elapsed: 41.04 sec