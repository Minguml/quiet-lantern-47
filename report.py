"""Append one line per run to a public Gist, which serves as the job log."""

import logging
import os

import requests

GIST_FILE = "daily-job.log"
TIMEOUT_SECONDS = 30

log = logging.getLogger(__name__)


def publish(line: str) -> None:
    gist_id, token = os.environ.get("GIST_ID"), os.environ.get("GITHUB_TOKEN")
    if not (gist_id and token):
        log.info("GIST_ID or GITHUB_TOKEN is not set, so nothing was published")
        return

    url = f"https://api.github.com/gists/{gist_id}"
    headers = {"Accept": "application/vnd.github+json", "Authorization": f"Bearer {token}"}
    response = requests.get(url, headers=headers, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    previous = response.json()["files"].get(GIST_FILE, {}).get("content", "")

    content = previous.rstrip("\n") + "\n" + line if previous.strip() else line
    body = {"files": {GIST_FILE: {"content": content + "\n"}}}
    response = requests.patch(url, headers=headers, json=body, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    log.info("Published the run to https://gist.github.com/%s", gist_id)
