import hashlib
import time
import asyncio
import httpx
from httpx import HTTPError

BASE_URL = "http://localhost:3000/documents"

# будем считать - он просто может возвращать какие- либо url
def get_urls():
    for i in range(1, 101):
        yield f"{BASE_URL}/{i}"

def get_document(client, url):
    start = time.perf_counter()
    try:
        response = client.get(url)
        response.raise_for_status()

        document_html = response.text
        # document_hash = hashlib.sha256(response.content).hexdigest()

        return document_html, time.perf_counter() - start, None
    except HTTPError as e:
        return None, time.perf_counter() - start, e

def run_sync():
    with httpx.Client(timeout=0.5, trust_env=False) as client:
        urls = get_urls() # source of urls

        errors = []
        documents = []

        batch_start = time.perf_counter()
        for url in urls:
            document_html, req_time, error = get_document(client, url)

            if error is not None:
                errors.append({
                    'url': url,
                    'error': error,
                    'req_time': req_time
                })
                continue

            documents.append({
                'url': url,
                'document': document_html,
                'req_time': req_time
            })
        elapsed = time.perf_counter() - batch_start

        total_documents = len(documents)
        total_errors = len(errors)

        return total_documents, total_errors, elapsed

# Event loop - посмотреть, как создается, когда создается. Область видимости
# gate = asyncio.Semaphore(3) # количество одновременно выполняемых задач - глобально, в главном(???) event loop'а

#async def get_async(client, url):
async def get_async(client, url, gate):
    async with gate:
        print(f"Start: {url}")
        try:
            response = await client.get(url)
            response.raise_for_status()

            print(f"Done: {url}")
        except HTTPError as e:
            print(f"{url} -> Error: {e}")

        return response.text

async def run_async():
    gate = asyncio.Semaphore(100)
    async with httpx.AsyncClient(timeout=0.5, trust_env=False) as client: # что такое - trust_env ??
        tasks = [get_async(client, url, gate) for url in get_urls()]
        results = await asyncio.gather(*tasks)

async def run_async_with_task_group():
    gate = asyncio.Semaphore(3)
    async with httpx.AsyncClient(timeout=0.5, trust_env=False) as client:
        async with asyncio.TaskGroup() as group:
            tasks = [
                group.create_task(get_async(client, url, gate))
                for url in get_urls()
            ]

    return [task.result() for task in tasks]
# Обновить интерпретатор до 3.11



if __name__ == "__main__":
    total_documents, total_errors, elapsed = run_sync()
    print(f"Total documents: {total_documents}, Total errors: {total_errors}, Elapsed time: {elapsed:.2f} sec")
    # Total documents: 93, Total errors: 7, Elapsed time: 0.19 sec


    #asyncio.run(run_async())
    # batch_start = time.perf_counter()
    # asyncio.run(run_async_with_task_group())
    # elapsed = time.perf_counter() - batch_start

    print(f"Async processing: Elapsed time: {elapsed:.2f} sec")
    # Async processing: Elapsed time: 0.60 sec  - 3 workers

    # Async processing: Elapsed time: 0.46 sec - 100 workers