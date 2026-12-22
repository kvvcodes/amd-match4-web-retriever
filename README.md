# Intelligent Web Information Retrieval Agent (AMD AI League Match 4)

A Streamlit web application that fetches a target webpage, extracts relevant readable chunks, and uses Google's Gemini models via the official `google-genai` SDK to answer questions strictly grounded in the retrieved page content.

<img width="1871" height="1081" alt="Screenshot 2026-11-28 150703" src="https://github.com/user-attachments/assets/8a7abafb-88ba-4d02-9e69-32e8d832e465" />



## Architecture & Features

- **Targeted Content Extraction:** Fetches pages via `requests` with a browser `User-Agent` header and `15s` timeout, strips `script`, `style`, `nav`, `header`, `footer`, and `aside` tags with `BeautifulSoup`, and prioritizes `<main>` or `<article>` content when present.
- **Smart Chunk Retrieval:** Splits extracted text into overlapping ~800-character chunks (`150`-character overlap), scores each chunk by keyword overlap against the question, and sends only the top 5 chunks (capped at `4,500` characters total, or the first `4,500` characters if no keywords match) in original document order.
- **4-Model Fallback Chain with Backoff + Jitter:** Queries models in order — `gemini-3.5-flash-lite` → `gemini-3.1-flash-lite` → `gemini-3.6-flash` → `gemini-3.8-flash` — retrying each up to 2 times on `429`, `500`, `503`, or `504` errors using exponential backoff (`1.5s * 2^attempt`) plus random jitter before falling back to the next model.
- **Strict Grounding & Token Reporting:** Instructs Gemini (`temperature=0.0`) to answer *only* from the retrieved text with a **Direct Answer**, **Exact Supporting Quote**, and **Source URL** (or `Not found in source`), and displays the responding model and `usage_metadata.prompt_token_count` (or approximate token count) below the answer.
- **Safe Configuration:** Loads `GEMINI_API_KEY` from `.env` using `python-dotenv` and excludes `.env` via `.gitignore`.

## Setup

1. **Create and activate a virtual environment (recommended):**

   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   ```

2. **Install dependencies:**

   ```powershell
   python -m pip install -r requirements.txt
   ```

3. **Configure your API key:**

   Copy `.env.example` to `.env` and add your Gemini API key:

   ```powershell
   Copy-Item .env.example .env
   ```

   Edit `.env`:

   ```env
   GEMINI_API_KEY=your_actual_api_key
   ```

## Run the App

```powershell
python -m streamlit run app.py
```

Then open the local URL printed in the terminal (by default `http://localhost:8501`).

## Sample Test Queries

1. **Factual lookup (present on page):**
   - **Target URL:** `https://example.com`
   - **Question:** `What is this domain used for?`
   - **Expected behavior:** Returns a Direct Answer about illustrative examples in documents, an Exact Supporting Quote from `example.com`, and `https://example.com` as the Source URL, along with the model name and input token count.

2. **Negative / out-of-scope check (not on page):**
   - **Target URL:** `https://example.com`
   - **Question:** `What is the current stock price of AMD?`
   - **Expected behavior:** Returns `Not found in source`.

3. **Technical documentation lookup:**
   - **Target URL:** `https://docs.python.org/3/library/urllib.parse.html`
   - **Question:** `What does urlparse() return?`
   - **Expected behavior:** Selects the top matching documentation chunks, returns a Direct Answer describing the 6-item named tuple, an Exact Supporting Quote, and the Source URL, with reduced input token usage.
