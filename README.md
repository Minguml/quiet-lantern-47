# Support docs assistant

Scrapes the OptiSigns Help Center into Markdown. It then uploads them to a Gemini File Search store. The daily job comes next.

## Run locally

Needs Python 3.12.

```
python -m venv .venv
source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py               # scrape and upload
python ask.py "How do I add a YouTube video?"
```

Put a [Gemini API key](https://aistudio.google.com/api-keys) in a `.env` file first: `API_KEY=...`. `MAX_ARTICLES` is optional: it defaults to 30, and 0 means all (about 400, 12 minutes the first time). Articles are written to `articles/<slug>.md`.

## Chunking

Chunks are 512 tokens, the most Gemini allows, so one chunk can hold a whole set of steps. The 100-token overlap keeps steps that cross a boundary together. The API does not report chunk counts, so the logged count is an estimate at 4 characters per token.
