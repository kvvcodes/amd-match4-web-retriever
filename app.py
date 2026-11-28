import os
import random
import re
import time
from urllib.parse import urlparse

import requests
import streamlit as st
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from google import genai
from google.genai import types

FALLBACK_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.6-flash",
    "gemini-3.8-flash",
]
MAX_RETRIES_PER_MODEL = 2
REQUEST_TIMEOUT_SECONDS = 15
CHUNK_SIZE = 800
CHUNK_OVERLAP = 150
MAX_CHUNKS = 5
MAX_CONTEXT_CHARS = 4500

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

SYSTEM_INSTRUCTION = """You are an Intelligent Web Information Retrieval agent.
Answer the user's question STRICTLY and ONLY using the provided webpage text.
Do not use any outside knowledge, assumptions, or extrapolation.

If the answer is present in the webpage text, respond using this exact markdown format:
**Direct Answer:** <concise answer grounded strictly in the page text>

**Exact Supporting Quote:** "<verbatim quote copied directly from the page text>"

**Source URL:** <the provided source URL>

If the answer is NOT found in the provided webpage text, respond ONLY with:
Not found in source"""


def validate_url(url: str) -> str | None:
    """Return an error message if the URL is invalid or uses an unsafe scheme."""
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https"):
        return "URL must start with http:// or https://."
    if not parsed.netloc:
        return "URL must include a valid domain name."
    return None


def fetch_page_text(url: str) -> str:
    """Fetch a webpage and extract clean text, preferring main or article tags."""
    headers = {"User-Agent": USER_AGENT}
    # Timeout prevents the UI from hanging indefinitely on unresponsive servers.
    response = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT_SECONDS)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    for tag in soup(["script", "style", "nav", "header", "footer", "aside"]):
        tag.decompose()

    container = soup.find("main") or soup.find("article") or soup
    lines = [
        line.strip()
        for line in container.get_text(separator="\n").splitlines()
        if line.strip()
    ]
    return "\n".join(lines)


def select_relevant_chunks(text: str, question: str) -> str:
    """Return top keyword-matched chunks capped at MAX_CONTEXT_CHARS."""
    if len(text) <= MAX_CONTEXT_CHARS:
        return text

    step = CHUNK_SIZE - CHUNK_OVERLAP
    chunks = [text[i : i + CHUNK_SIZE] for i in range(0, len(text), step)]
    tokens = re.findall(r"[a-z0-9]+", question.lower())
    keywords = {tok for tok in tokens if len(tok) > 2} or set(tokens)

    scored = [
        (sum(1 for kw in keywords if kw in chunk.lower()), idx, chunk)
        for idx, chunk in enumerate(chunks)
    ]
    if not keywords or max(score for score, _, _ in scored) == 0:
        return text[:MAX_CONTEXT_CHARS]

    top = sorted(scored, key=lambda item: (-item[0], item[1]))[:MAX_CHUNKS]
    # Restore original document order so quotes and context read naturally.
    ordered = [chunk for _, _, chunk in sorted(top, key=lambda item: item[1])]
    return "\n...\n".join(ordered)[:MAX_CONTEXT_CHARS]


def is_retryable_error(exc: Exception) -> bool:
    """Check if an API exception is a transient 429/5xx error worth retrying."""
    if getattr(exc, "code", None) in (429, 500, 503, 504):
        return True
    msg = str(exc).upper()
    return any(code in msg for code in ("503", "500", "504", "429", "UNAVAILABLE"))


def query_gemini(
    api_key: str, url: str, page_text: str, question: str
) -> tuple[str, str, int]:
    """Query Gemini with model fallback and exponential backoff with jitter."""
    client = genai.Client(api_key=api_key)
    prompt = f"Source URL: {url}\n\nWebpage Text:\n{page_text}\n\nQuestion: {question}"
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_INSTRUCTION,
        # Zero temperature minimizes hallucination for strict quote extraction.
        temperature=0.0,
    )

    last_error: Exception | None = None
    for model_name in FALLBACK_MODELS:
        for attempt in range(MAX_RETRIES_PER_MODEL + 1):
            try:
                response = client.models.generate_content(
                    model=model_name, contents=prompt, config=config
                )
                usage = getattr(response, "usage_metadata", None)
                tokens = getattr(usage, "prompt_token_count", None)
                approx_tokens = tokens if tokens is not None else max(1, len(prompt) // 4)
                return (response.text or "Not found in source", model_name, approx_tokens)
            except Exception as exc:
                last_error = exc
                if is_retryable_error(exc) and attempt < MAX_RETRIES_PER_MODEL:
                    delay = 1.5 * (2**attempt) + random.uniform(0.1, 0.8)
                    time.sleep(delay)
                    continue
                break

    raise RuntimeError(f"All Gemini models failed. Last error: {last_error}")


def main() -> None:
    load_dotenv()
    st.set_page_config(
        page_title="Intelligent Web Information Retrieval",
        page_icon="🔍",
        layout="centered",
    )
    st.title("Intelligent Web Information Retrieval")
    st.caption("AMD AI League Match 4 — Grounded Q&A powered by Gemini")

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        st.error(
            "GEMINI_API_KEY is not set. Add it to your .env file and restart the app."
        )
        return

    with st.form("retrieval_form"):
        target_url = st.text_input(
            "Target URL", placeholder="https://example.com/article"
        )
        question = st.text_area(
            "Question",
            placeholder="What is the main topic or specific fact you want to verify?",
            height=100,
        )
        submitted = st.form_submit_button("Retrieve & Answer", type="primary")

    if not submitted:
        return

    url_error = validate_url(target_url)
    if url_error:
        st.warning(url_error)
        return
    if not question.strip():
        st.warning("Please enter a question.")
        return

    clean_url = target_url.strip()
    with st.spinner("Fetching webpage and querying Gemini..."):
        try:
            page_text = fetch_page_text(clean_url)
        except requests.exceptions.Timeout:
            st.error("Request timed out while fetching the target URL.")
            return
        except requests.exceptions.RequestException as exc:
            st.error(f"Failed to fetch webpage: {exc}")
            return

        if not page_text:
            st.warning("No readable text could be extracted from the target URL.")
            return

        relevant_text = select_relevant_chunks(page_text, question.strip())
        try:
            answer, model_used, prompt_tokens = query_gemini(
                api_key, clean_url, relevant_text, question.strip()
            )
        except Exception as exc:
            st.error(f"Gemini API error: {exc}")
            return

    st.subheader("Result")
    st.markdown(answer)
    st.caption(f"Model: `{model_used}` | Input tokens: {prompt_tokens:,}")


if __name__ == "__main__":
    main()
