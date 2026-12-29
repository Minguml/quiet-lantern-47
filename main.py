"""Run the whole pipeline once. Exits 0 on success and 1 on failure."""

import logging
import sys
from pathlib import Path

from scraper import fetch_articles, save_articles

ARTICLES_DIR = Path(__file__).parent / "articles"
MIN_ARTICLES = 30  # fewer than this means the source is broken

log = logging.getLogger("main")


def run() -> None:
    articles = fetch_articles()
    if len(articles) < MIN_ARTICLES:
        raise RuntimeError(f"Only {len(articles)} articles found, expected {MIN_ARTICLES}+")
    paths = save_articles(articles, ARTICLES_DIR)
    log.info("Saved %d articles to %s", len(paths), ARTICLES_DIR)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        run()
    except Exception:
        log.exception("Run failed")
        sys.exit(1)
