"""Ask the bot one question: python ask.py "How do I add a YouTube video?" """

import os
import sys

from dotenv import load_dotenv
from google import genai

from uploader import create_client, get_or_create_store

MODEL = "gemini-3.5-flash-lite"
TIMEOUT_SECONDS = 60
MAX_CITATIONS = 3
SYSTEM_PROMPT = """\
You are OptiBot, the customer-support bot for OptiSigns.com.
• Tone: helpful, factual, concise.
• Only answer using the uploaded docs.
• Max 5 bullet points; else link to the doc.
• Cite up to 3 "Article URL:" lines per reply."""


def ask(client: genai.Client, store: str, question: str) -> str:
    interaction = client.interactions.create(
        model=MODEL,
        system_instruction=SYSTEM_PROMPT,
        input=question,
        tools=[{"type": "file_search", "file_search_store_names": [store]}],
        timeout=TIMEOUT_SECONDS,
    )
    blocks = [
        block
        for step in interaction.steps
        if step.type == "model_output"
        for block in step.content
        if block.type == "text"
    ]
    urls = [
        (citation.custom_metadata or {}).get("article_url")
        for block in blocks
        for citation in block.annotations or []
        if citation.type == "file_citation"
    ]
    return add_citations("".join(block.text for block in blocks), urls)


def add_citations(answer: str, urls: list[str | None]) -> str:
    """The model often links article titles instead of writing "Article URL:" lines,
    so add them from the citations that Gemini returns with the answer."""
    if "Article URL:" in answer:
        return answer
    unique = list(dict.fromkeys(url for url in urls if url))[:MAX_CITATIONS]
    return "\n".join([answer.rstrip(), "", *(f"Article URL: {url}" for url in unique)]).rstrip()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv()
    gemini = create_client(os.environ["API_KEY"])
    text = " ".join(sys.argv[1:]) or "How do I add a YouTube video?"
    print(ask(gemini, get_or_create_store(gemini), text))
