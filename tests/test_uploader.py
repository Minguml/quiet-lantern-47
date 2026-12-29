import pytest
from google.genai import types

from scraper import Document
from uploader import classify

DOCUMENT = Document(article_id=1, url="https://example.com/1", filename="a.md", markdown="# A\n")


def stored(hash_: str, state: str = "STATE_ACTIVE") -> types.Document:
    return types.Document(state=state, custom_metadata=[{"key": "hash", "string_value": hash_}])


@pytest.mark.parametrize(
    ("copies", "expected"),
    [
        ([], "added"),
        ([stored("old")], "updated"),
        ([stored(DOCUMENT.hash)], "skipped"),
        ([stored("old"), stored(DOCUMENT.hash)], "skipped"),  # an interrupted update
        ([stored(DOCUMENT.hash, "STATE_FAILED")], "added"),  # never became searchable
    ],
)
def test_classify(copies, expected):
    assert classify(DOCUMENT, copies) == expected
