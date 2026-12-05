import hashlib
import time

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

    print(f"Total documents: {total_documents}, Total errors: {total_errors}, Elapsed time: {elapsed:.2f} sec")
