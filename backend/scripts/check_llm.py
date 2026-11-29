# Checks that both cloud LLMs answer, and how fast. Keys are never printed.
import time

import groq
from google import genai
from google.genai import errors

from settings import setting

PROMPT = "Reply with the word OK"
# Picked from the models the API listed for this key on 2026-11-29.
GEMINI_MODEL = "gemini-3.5-flash-lite"


def ask_groq():
    client = groq.Groq(api_key=setting("GROQ_API_KEY"), max_retries=0)
    reply = client.chat.completions.create(
        model=setting("LLM_PRIMARY"), messages=[{"role": "user", "content": PROMPT}]
    )
    return reply.choices[0].message.content


def ask_gemini():
    client = genai.Client(api_key=setting("GEMINI_API_KEY"))
    return client.models.generate_content(model=GEMINI_MODEL, contents=PROMPT).text


def is_rate_limit(error):
    if isinstance(error, groq.RateLimitError):
        return True
    return isinstance(error, errors.APIError) and error.code == 429


def check(label, ask):
    start = time.perf_counter()
    try:
        reply = ask()
    except Exception as error:
        if is_rate_limit(error):
            print(f"{label}: rate limit (429). Wait a minute and run again.")
        else:
            print(f"{label}: FAILED: {type(error).__name__}: {error}")
        return False
    print(f"{label}: reply={reply.strip()!r} time={time.perf_counter() - start:.2f}s")
    return True


def main():
    groq_ok = check(f"Groq ({setting('LLM_PRIMARY')})", ask_groq)
    gemini_ok = check(f"Gemini ({GEMINI_MODEL})", ask_gemini)
    if not (groq_ok and gemini_ok):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
