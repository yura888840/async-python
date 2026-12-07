import asyncio
import httpx
from async_python.web_scraping_async import get_document_async

async def fetch_with_mock(handler):
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        return await get_document_async(
            client,
            "https://example.test/book",
            asyncio.Semaphore(1),
        )


def test_retries_after_429_and_returns_book(monkeypatch):
    monkeypatch.setattr("async_python.web_scraping_async.MAX_RETRIES", 3)
    requests = []

    def handler(request):
        requests.append(request)
        if len(requests) == 1:
            return httpx.Response(429, headers={"Retry-After": "0"})
        return httpx.Response(200, text="book")

    html, _, error = asyncio.run(fetch_with_mock(handler))

    assert len(requests) == 2
    assert requests[0].url == requests[1].url
    assert html == "book"
    assert error is None


def test_stops_after_three_retries(monkeypatch):
    monkeypatch.setattr("async_python.web_scraping_async.MAX_RETRIES", 3)
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(429, headers={"Retry-After": "0"})

    html, _, error = asyncio.run(fetch_with_mock(handler))

    assert len(requests) == 4
    assert html is None
    assert isinstance(error, httpx.HTTPStatusError)
    assert error.response.status_code == 429