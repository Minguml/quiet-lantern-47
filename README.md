# Support docs assistant

Scrapes the OptiSigns Help Center into Markdown, uploads new and changed articles to a Gemini File Search store, and answers questions from them.

## Setup

Needs Python 3.12 or newer.

```
python -m venv .venv
source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Copy `.env.sample` to `.env` and add a [Gemini API key](https://aistudio.google.com/api-keys). `MAX_ARTICLES` defaults to 30; 0 means all (about 400, 12 minutes
the first time).

## Run locally

```
python main.py               # scrape and upload; files go to articles/<slug>.md
python ask.py "How do I add a YouTube video?"
pip install -r requirements-dev.txt && python -m pytest
```

With Docker:

```
docker build -t main.py .
docker run -e API_KEY=... main.py
```

## Daily job

Github's gist feature is used for public logging display: 
**[Job log](https://gist.github.com/Minguml/c3668ebc0cd363960755bc39b8d55119)**: each run adds a line
with its added, updated and skipped counts.

A Render cron job runs the image daily at 00:00 UTC with `MAX_ARTICLES=0`. Each stored article carries its ID and the SHA-256 of its Markdown, so the job needs
no disk. A new ID is added, a changed hash is uploaded and then replaces the old copy, and a matching hash is skipped.

## Chunking

Chunks are 512 tokens, the most Gemini allows, so one chunk can hold a whole set of steps. The 100-token overlap keeps steps that cross a boundary together. The
API does not report chunk counts, so the logged count is an estimate at 4 characters per token.

## Sample answer

![Answer to "How do I add a YouTube video?"](screenshot.png)

AI Studio's chat did not offer a way to attach a File Search store, so `ask.py` sends the test's system prompt through the API. It adds the "Article URL:" lines
from Gemini's citations when the model leaves them out.

## Not included

Articles deleted from the Help Center stay in the store.
