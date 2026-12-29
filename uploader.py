"""Upload Markdown articles to a Gemini File Search store and wait for embedding."""

import io
import logging
import math
import time
from concurrent.futures import ThreadPoolExecutor

from google import genai
from google.genai import types

from scraper import Document

STORE_NAME = "support-docs"  # fixed, so every run finds the same store
CHUNK_TOKENS = 512  # the API maximum
OVERLAP_TOKENS = 100
CHUNKING = {
    "white_space_config": {
        "max_tokens_per_chunk": CHUNK_TOKENS,
        "max_overlap_tokens": OVERLAP_TOKENS,
    }
}
CHARS_PER_TOKEN = 4  # Google's rule of thumb for Gemini models
PAGE_SIZE = 20  # the API maximum for documents
UPLOAD_THREADS = 5
POLL_SECONDS = 2
EMBED_TIMEOUT_SECONDS = 300

log = logging.getLogger(__name__)


def create_client(api_key: str) -> genai.Client:
    retry = types.HttpRetryOptions(attempts=5, http_status_codes=[429, 500, 502, 503, 504])
    return genai.Client(api_key=api_key, http_options=types.HttpOptions(retry_options=retry))


def get_or_create_store(client: genai.Client) -> str:
    for store in client.file_search_stores.list():  # the SDK follows every page
        if store.display_name == STORE_NAME:
            return store.name
    store = client.file_search_stores.create(config={"display_name": STORE_NAME})
    log.info("Created store %s (%s)", STORE_NAME, store.name)
    return store.name


def upload_new(client: genai.Client, store: str, documents: list[Document]) -> list[Document]:
    """Upload the documents that are not in the store yet, and return them."""
    stored = {
        _metadata(document).get("article_id")
        for document in client.file_search_stores.documents.list(
            parent=store, config={"page_size": PAGE_SIZE}
        )
        if document.state == types.DocumentState.STATE_ACTIVE
    }
    new = [document for document in documents if str(document.article_id) not in stored]
    with ThreadPoolExecutor(UPLOAD_THREADS) as pool:
        # list() re-raises the first upload error, so a failed run exits non-zero
        list(pool.map(lambda document: _upload(client, store, document), new))
    return new


def _upload(client: genai.Client, store: str, document: Document) -> None:
    operation = client.file_search_stores.upload_to_file_search_store(
        file_search_store_name=store,
        file=io.BytesIO(document.markdown.encode("utf-8")),
        config={
            "display_name": document.filename,
            "mime_type": "text/markdown",
            "chunking_config": CHUNKING,
            "custom_metadata": [
                {"key": "article_id", "string_value": str(document.article_id)},
                # Citations return this, even when the cited chunk has no URL in its text.
                {"key": "article_url", "string_value": document.url},
                {"key": "hash", "string_value": document.hash},
            ],
        },
    )
    deadline = time.monotonic() + EMBED_TIMEOUT_SECONDS
    while not operation.done:
        if time.monotonic() > deadline:
            raise TimeoutError(f"{document.filename} was not embedded in time")
        time.sleep(POLL_SECONDS)
        operation = client.operations.get(operation)
    if operation.error:
        raise RuntimeError(f"{document.filename} failed: {operation.error}")


def _metadata(document: types.Document) -> dict[str, str]:
    return {item.key: item.string_value for item in document.custom_metadata or []}


def estimate_chunks(markdown: str) -> int:
    """The API does not report chunk counts, so derive one from the text length:
    each chunk after the first adds CHUNK_TOKENS - OVERLAP_TOKENS new tokens."""
    tokens = len(markdown) / CHARS_PER_TOKEN
    extra = max(0, tokens - CHUNK_TOKENS)
    return 1 + math.ceil(extra / (CHUNK_TOKENS - OVERLAP_TOKENS))
