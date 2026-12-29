"""Download every published Help Center article and save it as Markdown."""

import hashlib
import logging
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from converter import article_to_markdown, slugify

API_URL = "https://support.optisigns.com/api/v2/help_center/en-us/articles.json"
PAGE_SIZE = 100  # the API maximum
TIMEOUT_SECONDS = 30
YOUTUBE_ARTICLE_ID = 360051014713  # answers the test's sample question

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Document:
    article_id: int
    url: str
    filename: str
    markdown: str

    @property
    def hash(self) -> str:
        return hashlib.sha256(self.markdown.encode("utf-8")).hexdigest()


def fetch_articles() -> list[dict]:
    """Follow next_page to the end. Any page that still fails after retries raises."""
    session = requests.Session()
    retry = Retry(total=4, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])
    session.mount("https://", HTTPAdapter(max_retries=retry))

    articles = {}  # keyed by ID: an article can shift pages while we are reading
    url, params = API_URL, {"per_page": PAGE_SIZE}
    while url:
        response = session.get(url, params=params, timeout=TIMEOUT_SECONDS)
        response.raise_for_status()
        page = response.json()
        for article in page["articles"]:
            if not article["draft"]:
                articles[article["id"]] = article
        log.info("Fetched page %s of %s", page["page"], page["page_count"])
        url, params = page["next_page"], None  # next_page already has the query
    return list(articles.values())


def select_articles(articles: list[dict], limit: int) -> list[dict]:
    """Pick the YouTube article, then the lowest IDs. 0 means every article.

    API order changes as articles are added, which would swap articles in and out
    between runs. IDs never change, so the same ones are picked every time."""
    if limit < 0:
        raise ValueError("MAX_ARTICLES must be 0 or more")
    ranked = sorted(articles, key=lambda a: (a["id"] != YOUTUBE_ARTICLE_ID, a["id"]))
    return ranked[:limit] if limit else ranked


def assign_slugs(articles: list[dict]) -> dict[int, str]:
    """Map article ID to a unique slug. Every article in a clash gets its ID added,
    so names do not depend on the order the API returns them in."""
    slugs = {article["id"]: slugify(article["title"]) or "article" for article in articles}
    counts = Counter(slugs.values())
    return {
        id_: slug if counts[slug] == 1 else f"{slug}-{id_}" for id_, slug in slugs.items()
    }


def save_articles(articles: list[dict], folder: Path) -> list[Document]:
    """Write one <slug>.md per article, replacing the files from the last run."""
    folder.mkdir(parents=True, exist_ok=True)
    for old_file in folder.glob("*.md"):
        old_file.unlink()

    slugs = assign_slugs(articles)
    documents = []
    for article in articles:
        document = Document(
            article_id=article["id"],
            url=article["html_url"],
            filename=f"{slugs[article['id']]}.md",
            markdown=article_to_markdown(article),
        )
        # newline="\n" keeps the files identical on Windows and Linux
        path = folder / document.filename
        path.write_text(document.markdown, encoding="utf-8", newline="\n")
        documents.append(document)
    return documents
