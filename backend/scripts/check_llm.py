# Checks that every Groq model in LLM_MODELS answers, and how fast. Keys are never printed.
import time

import groq

from settings import setting

PROMPT = "Reply with the word OK"


def ask(model):
    client = groq.Groq(api_key=setting("GROQ_API_KEY"), max_retries=0)
    reply = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": PROMPT}],
        max_completion_tokens=900,  # the fallback allows 1,000 output tokens per minute
    )
    return reply.choices[0].message.content


def check(model):
    start = time.perf_counter()
    try:
        reply = ask(model)
    except groq.RateLimitError:
        print(f"{model}: rate limit (429). Wait a minute and run again.")
        return False
    except Exception as error:
        print(f"{model}: FAILED: {type(error).__name__}: {error}")
        return False
    print(f"{model}: reply={reply.strip()!r} time={time.perf_counter() - start:.2f}s")
    return True


def main():
    listed = setting("LLM_MODELS") or "openai/gpt-oss-120b,qwen/qwen3.8-27b,openai/gpt-oss-20b"
    results = [check(name.strip()) for name in listed.split(",") if name.strip()]
    if not all(results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
