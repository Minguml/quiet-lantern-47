# Support docs assistant

Scrapes the OptiSigns Help Center into Markdown. It then uploads new and changed articles to a Gemini File Search store. It is built to run once a day.

## Run locally

Needs Python 3.12.

```
python -m venv .venv
source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py               # scrape and upload
python ask.py "How do I add a YouTube video?"
```

First copy `.env.sample` to `.env` and add a [Gemini API key](https://aistudio.google.com/api-keys). `MAX_ARTICLES` is optional: it defaults to 30, and 0 means all (about 400, 12 minutes the first time). Articles are written to `articles/<slug>.md`.

## Run with Docker

```
docker build -t main.py .
docker run -e API_KEY=... main.py
```

## Daily job

Each stored article carries its ID and the SHA-256 of its Markdown, so the job needs no disk of its own. A new ID is added, a changed hash is uploaded and then replaces the old copy, and a matching hash is skipped. If `GIST_ID` and `GITHUB_TOKEN` are set, each run adds its counts to a public Gist. Articles deleted from the Help Center stay in the store.

## Chunking

Chunks are 512 tokens, the most Gemini allows, so one chunk can hold a whole set of steps. The 100-token overlap keeps steps that cross a boundary together. The API does not report chunk counts, so the logged count is an estimate at 4 characters per token.

## Sample answer

This goes through the Gemini API with the test's system prompt. AI Studio's chat did not offer a way to attach a File Search store.

![Answer to "How do I add a YouTube video?"](screenshot.png)
