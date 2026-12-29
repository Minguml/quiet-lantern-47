"""Run the whole pipeline once. Exits 0 on success and 1 on failure."""

import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from scraper import fetch_articles, save_articles, select_articles
from uploader import create_client, estimate_chunks, get_or_create_store, upload_new

ARTICLES_DIR = Path(__file__).parent / "articles"
MIN_ARTICLES = 30  # fewer than this means the source is broken
DEFAULT_MAX_ARTICLES = 30  # a first run takes about a minute; 0 means all

log = logging.getLogger("main")


def run() -> None:
    load_dotenv()
    if not os.environ.get("API_KEY"):
        raise RuntimeError("API_KEY is not set")
    client = create_client(os.environ["API_KEY"])
    max_articles = int(os.environ.get("MAX_ARTICLES") or DEFAULT_MAX_ARTICLES)

    articles = fetch_articles()
    if len(articles) < MIN_ARTICLES:
        raise RuntimeError(f"Only {len(articles)} articles found, expected {MIN_ARTICLES}+")
    selected = select_articles(articles, max_articles)
    documents = save_articles(selected, ARTICLES_DIR)
    log.info("Saved %d of %d articles to %s", len(documents), len(articles), ARTICLES_DIR)

    uploaded = upload_new(client, get_or_create_store(client), documents)
    chunks = sum(estimate_chunks(document.markdown) for document in uploaded)
    log.info(
        "Embedded %d files, about %d chunks (estimate); %d files were already stored",
        len(uploaded), chunks, len(documents) - len(uploaded),
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx2").setLevel(logging.WARNING)  # it logs every request
    try:
        run()
    except Exception:
        log.exception("Run failed")
        sys.exit(1)
