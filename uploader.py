"""Keep a Gemini File Search store in step with the scraped articles."""

import io
import logging
import math
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from google import genai
from google.genai import types

from scraper import Document

STORE_NAME = "support-docs"  # fixed, so every run finds the same store
CHUNK_TOKENS = 512  # the API maximum
OVERLAP_TOKENS = 100
CHUNKING: types.ChunkingConfigDict = {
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
            return _name(store)
    store = client.file_search_stores.create(config={"display_name": STORE_NAME})
    log.info("Created store %s (%s)", STORE_NAME, store.name)
    return _name(store)


@dataclass
class SyncResult:
    added: list[Document] = field(default_factory=list)
    updated: list[Document] = field(default_factory=list)
    skipped: list[Document] = field(default_factory=list)


def sync(client: genai.Client, store: str, documents: list[Document]) -> SyncResult:
    """Upload only new and changed documents. Stored articles missing from
    `documents` are left alone."""
    stored = _list_stored(client, store)
    result = SyncResult()
    for document in documents:
        getattr(result, classify(document, stored[str(document.article_id)])).append(document)

    def apply(document: Document) -> None:
        old = stored[str(document.article_id)]
        current = next((copy for copy in old if _is_current(copy, document)), None)
        if current is None:
            _upload(client, store, document)  # returns only once it is searchable
        # Delete last, so the article never goes missing. If a run dies before this
        # point, the next one finds the leftover copy here and removes it.
        for copy in old:
            if copy is not current:
                client.file_search_stores.documents.delete(name=_name(copy), config={"force": True})

    with ThreadPoolExecutor(UPLOAD_THREADS) as pool:
        # list() re-raises the first error, so a failed run exits non-zero
        list(pool.map(apply, documents))
    return result


def classify(document: Document, stored: list[types.Document]) -> str:
    if any(_is_current(copy, document) for copy in stored):
        return "skipped"
    if any(copy.state == types.DocumentState.STATE_ACTIVE for copy in stored):
        return "updated"
    return "added"  # never stored, or every earlier attempt failed


def _is_current(copy: types.Document, document: Document) -> bool:
    return (
        copy.state == types.DocumentState.STATE_ACTIVE
        and _metadata(copy).get("hash") == document.hash
    )


def _list_stored(client: genai.Client, store: str) -> defaultdict[str, list[types.Document]]:
    """Group the stored copies by article ID. Normally there is one per article."""
    stored = defaultdict(list)
    for copy in client.file_search_stores.documents.list(
        parent=store, config={"page_size": PAGE_SIZE}  # the SDK follows every page
    ):
        stored[_metadata(copy).get("article_id")].append(copy)
    return stored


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


def _name(resource: types.FileSearchStore | types.Document) -> str:
    """The SDK types names as optional, though the API sets one on everything it stores."""
    if not resource.name:
        raise RuntimeError("Gemini returned a store or document without a name")
    return resource.name


def _metadata(document: types.Document) -> dict[str, str]:
    return {
        item.key: item.string_value
        for item in document.custom_metadata or []
        if item.key and item.string_value
    }


def estimate_chunks(markdown: str) -> int:
    """The API does not report chunk counts, so derive one from the text length:
    each chunk after the first adds CHUNK_TOKENS - OVERLAP_TOKENS new tokens."""
    tokens = len(markdown) / CHARS_PER_TOKEN
    extra = max(0, tokens - CHUNK_TOKENS)
    return 1 + math.ceil(extra / (CHUNK_TOKENS - OVERLAP_TOKENS))
