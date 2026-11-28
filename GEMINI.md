# Project Rules & Coding Guidelines

## 1. Tech Stack & Environment
- **Language:** Python 3.11+ (Windows 11 / Linux compatible).
- **Dependencies:** Prefer Python standard library modules (`argparse`, `socket`, `pathlib`, `json`, `hashlib`, `re`). Ask for confirmation before introducing any third-party package.
- **Interface:** Clean, readable Command-Line Interface (CLI) using `argparse` with helpful `--help` descriptions.

## 2. Workflow & Token Efficiency
- **Plan First:** Before writing or modifying code, briefly outline the logic, inputs/outputs, and files to touch in 3–5 bullet points and wait for confirmation.
- **Scoped Edits:** Only modify the specific file or function requested. Do not create extra helper files, boilerplate classes, or unrequested refactors.
- **Step-by-Step:** Build and verify one small feature at a time rather than generating the entire project in one pass.

## 3. Code Style & Readability
- **Keep It Simple:** Write straightforward, linear functions (under ~30 lines each). Avoid complex abstractions, metaprogramming, or clever one-liners.
- **Human-Style Comments:** Add brief comments *only* to explain **why** a non-obvious check, timeout, or security rule exists. Never write redundant comments that restate basic syntax (e.g., `# loop through items`).
- **Error Handling:** Handle invalid inputs, file-not-found errors, network timeouts, and `KeyboardInterrupt` cleanly with clear user-facing messages—never let raw tracebacks crash the CLI.

## 4. Cybersecurity & Safety Hygiene
- **Authorized & Safe Defaults:** Default examples, tests, and flags to local targets (`127.0.0.1` / `localhost`) or safe sample files. Never include active exploit payloads or destructive actions.
- **Input Validation:** Validate and sanitize all CLI arguments, file paths, and URLs before processing.
- **No Secrets:** Never hardcode API keys, tokens, or passwords; load sensitive values from environment variables or `.env` (and ensure `.env` is in `.gitignore`).