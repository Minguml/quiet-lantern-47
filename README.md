# Support docs assistant

Scrapes the OptiSigns Help Center into Markdown. Vector store upload and the daily job come next.

## Run locally

Needs Python 3.12.

```
python -m venv .venv
source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Articles are written to `articles/<slug>.md`.
