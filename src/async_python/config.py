BASE_URL = "https://books.toscrape.com/catalogue/"

BOOK_LINK_CSS_SELECTOR = 'article.product_pod h3 a'
NEXT_PAGE_CSS_SELECTOR = "li.next a"

BOOKS_PER_PAGE = 3
MAX_CONCURRENT_REQUESTS = 10
MAX_PAGES = 301

MAX_RETRIES = 3
