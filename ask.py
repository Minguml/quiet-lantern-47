"""Ask the bot one question: python ask.py "How do I add a YouTube video?" """

import os
import sys

from dotenv import load_dotenv
from google import genai

from uploader import create_client, get_or_create_store

MODEL = "gemini-3.5-flash-lite"
TIMEOUT_SECONDS = 60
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
    return "".join(
        block.text
        for step in interaction.steps
        if step.type == "model_output"
        for block in step.content
        if block.type == "text"
    )


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv()
    gemini = create_client(os.environ["API_KEY"])
    text = " ".join(sys.argv[1:]) or "How do I add a YouTube video?"
    print(ask(gemini, get_or_create_store(gemini), text))
