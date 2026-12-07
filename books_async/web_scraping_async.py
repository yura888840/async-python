import json

from bs4 import BeautifulSoup
import time
import httpx
from httpx import HTTPError
from urllib.parse import urljoin
import asyncio

BASE_URL = "https://books.toscrape.com/catalogue/"

BOOK_LINK_CSS_SELECTOR = 'article.product_pod h3 a'
NEXT_PAGE_CSS_SELECTOR = "li.next a"

BOOKS_PER_PAGE = 3
MAX_CONCURRENT_REQUESTS = 10
MAX_PAGES = 301

MAX_RETRIES = 3

def write_books_data_to_file(books_data):
    with open("books.json", "w", encoding="utf-8") as file:
        json.dump(books_data, file, indent=4)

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

            print(f"ReadTimeout: {url}. Retry {retry_count + 1}/{MAX_RETRIES}")
            time.sleep(0.25)
            continue
        except HTTPError as e:
            return None, time.perf_counter() - start, e

        if retry_count > 0:
            print(f"Retry {retry_count}/{MAX_RETRIES} fixed: {url}")

        return response.text, time.perf_counter() - start, None

async def get_document_async(client: httpx.AsyncClient, url: str, gate):
    start = time.perf_counter()

    for retry_count in range(MAX_RETRIES + 1):
        try:
            async with gate:
                response = await client.get(url)
            response.raise_for_status()

        except httpx.ReadTimeout as e:
            if retry_count == MAX_RETRIES:
                return None, time.perf_counter() - start, e

            print(f"ReadTimeout: {url}. Retry {retry_count + 1}/{MAX_RETRIES}")

            await asyncio.sleep(0.25)
            continue
        except httpx.HTTPStatusError as e:
            status_code = e.response.status_code

            if status_code == 404:
                print(f"Not found: {url}")
                return None, time.perf_counter() - start, e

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
            await asyncio.sleep(delay)
            continue

        except HTTPError as e:
            return None, time.perf_counter() - start, e

        if retry_count > 0:
            print(f"Retry {retry_count}/{MAX_RETRIES} fixed: {url}")

        return response.text, time.perf_counter() - start, None

async def crawl_book_pages_async(client, soup, page_url, errors, gate):
    anchors = soup.select(BOOK_LINK_CSS_SELECTOR + "[href]", limit=BOOKS_PER_PAGE)
    links = [urljoin(page_url, anchor["href"]) for anchor in anchors]

    tasks = [get_document_async(client, link, gate) for link in links]

    results = await asyncio.gather(*tasks)

    page_books = []

    for link, (html, req_time, error) in zip(links, results):
        if error is not None:
            errors.append({"url": link, "error": error, "req_time": req_time})
            print(f"Error loading {link}: {error}")
            continue

        book_soup = BeautifulSoup(html, "html.parser")
        try:
            page_books.append(extract_book_data(book_soup, link))
        except ValueError as e:
            errors.append({"url": link, "error": e, "req_time": req_time})
            print(f"Error parsing {link}: {e}")
            continue

    return page_books

async def run_async():
    batch_start = time.perf_counter()
    books = []
    errors = []
    pages_read = 0
    url = get_start_url()

    gate = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)
    async with httpx.AsyncClient() as client:
        while url and pages_read < MAX_PAGES:
            html, req_time, error = await get_document_async(client, url, gate)

            if error is not None:
                errors.append({"url": url, "error": error, "req_time": req_time})
                print(f"Error loading {url}: {error}")
                break

            pages_read += 1
            soup = BeautifulSoup(html, "html.parser")
            books.extend(
                await crawl_book_pages_async(client, soup, url, errors, gate)
            )

            next_page = soup.select_one(NEXT_PAGE_CSS_SELECTOR + "[href]")
            url = urljoin(url, next_page["href"]) if next_page else None
    write_books_data_to_file(books)
    elapsed = time.perf_counter() - batch_start
    return pages_read, len(books), len(errors), elapsed

if __name__ == "__main__":
    pages, books_count, errors_count, elapsed = asyncio.run(run_async())
    print(
        f"Catalogue pages: {pages}, Books: {books_count}, "
        f"Errors: {errors_count}, Elapsed: {elapsed:.2f} sec"
    )


# Замеры :

#BOOKS_PER_PAGE = 3
#MAX_CONCURRENT_REQUESTS = 2

# Catalogue pages: 50, Books: 150, Errors: 0, Elapsed: 28.73 sec

#BOOKS_PER_PAGE = 3
#MAX_CONCURRENT_REQUESTS = 10

# Catalogue pages: 50, Books: 150, Errors: 0, Elapsed: 26.15 sec

#Для сравнения с синхронной версией учти один нюанс:
# req_time начинает отсчёт после входа в семафор, поэтому показывает
# длительность самого запроса. Для оценки ускорения всего обхода
# используй elapsed при одинаковых BOOKS_PER_PAGE, MAX_PAGES и
# настройках HTTP-клиента.
#
# Сверяй также Books и Errors, чтобы оба замера отражали одинаковый
# объём работы.

# В твоём замере асинхронный обход с лимитом 2 уже дал основную часть выигрыша. Он собрал все 150 книг за 28,73 с. Повышение лимита до 10 сэкономило ещё 2,58 с.
# Режим	Страниц каталога	Книг собрано	Ошибок	Время
# Синхронный	50	143	7	41,04 с
# Async, лимит 2	50	150	0	28,73 с
# Async, лимит 10	50	150	0	26,15 с

# Почему разница между лимитами 2 и 10 небольшая? При BOOKS_PER_PAGE = 3 т
# ы передаёшь в gather() максимум три ссылки. С лимитом 2 третья загрузка
# ждёт свободного слота. С лимитом 10 все три могут стартовать сразу.
# Затем код ждёт завершения всей тройки и только после этого запрашивает
# следующую страницу каталога. Поэтому для текущего кода лимиты 3 и 10
# дают одинаковый потолок конкурентности. Время отдельных прогонов всё
# равно может различаться из-за сети.
#
# Сравнение с синхронной версией пока предварительное. Лучший
# async-прогон занял на 36,3% меньше времени, но в исходном синхронном
# коде стояли timeout=0.5 и trust_env=False, а асинхронный клиент
# использовал настройки по умолчанию. Если ты сохранил эти настройки,
# сначала выровняй их у обоих клиентов. Чтобы понять причину семи
# ошибок, выведи type(error).__name__ рядом с URL
# — так будет видно, например, был ли это ReadTimeout.


# Для следующего замера я бы сравнил sync и async с лимитами 1, 2 и 3
# на тех же страницах. Лимит 1 здесь особенно показателен: он даст
# время работы твоего асинхронного кода при строго последовательных
# запросах. Сравнение с лимитами 2 и 3 покажет, сколько выигрываешь
# именно от перекрытия сетевого ожидания.


# Новые показатели асинхронной версии

# Catalogue pages: 50, Books: 150, Errors: 0, Elapsed: 31.45 sec