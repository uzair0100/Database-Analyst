"""Groq client: sends a prompt, returns the JSON object in the reply.

Why: one place for the model names, the fallback, timing and the token estimate.
"""
import json
import logging
import re
import time
from dataclasses import dataclass
from functools import lru_cache

import groq

from app.config import setting

log = logging.getLogger(__name__)
# Groq's free tier allows the fallback only 1,000 output tokens per minute.
FALLBACK_MAX_TOKENS = 900


class LLMError(Exception):
    """The model could not be reached, or its reply was not JSON."""


@dataclass
class Reply:
    data: dict
    model: str
    seconds: float


def estimate_tokens(text):
    """Rough rule of thumb: about 4 characters per token."""
    return len(text) // 4


def parse_json(text):
    """Find the first JSON object, ignoring thinking blocks, code fences and chatter."""
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.DOTALL)
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", text):
        try:
            return decoder.raw_decode(text[match.start():])[0]
        except json.JSONDecodeError:
            continue
    raise LLMError("The model did not reply with a JSON object")


@lru_cache(maxsize=1)
def get_client(key):
    """One client, so the connection to Groq is reused instead of reopened each call."""
    return groq.Groq(api_key=key, max_retries=0, timeout=30)


def call_model(client, model, messages, **limits):
    reply = client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=0,
        response_format={"type": "json_object"},
        **limits,
    )
    return reply.choices[0].message.content


def ask_json(system, user):
    """Primary model; on rate limit or server trouble, one try with the fallback."""
    key = setting("GROQ_API_KEY")
    if not key:
        raise LLMError("GROQ_API_KEY is missing in backend/.env")
    client = get_client(key)
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    log.info("Prompt is about %d tokens", estimate_tokens(system + user))
    models = [
        setting("LLM_PRIMARY", "openai/gpt-oss-120b"),
        setting("LLM_FALLBACK", "qwen/qwen3.8-27b"),
    ]
    start = time.perf_counter()
    for number, model in enumerate(models):
        limits = {"max_completion_tokens": FALLBACK_MAX_TOKENS} if number else {}
        try:
            content = call_model(client, model, messages, **limits)
            return Reply(parse_json(content), model, time.perf_counter() - start)
        except (groq.RateLimitError, groq.InternalServerError, groq.APIConnectionError) as error:
            log.warning("%s failed: %s", model, type(error).__name__)
            last = error
        except groq.APIError as error:
            raise LLMError(f"Groq rejected the request: {type(error).__name__}") from error
    raise LLMError(f"Both models are unavailable ({type(last).__name__}). Wait a minute.")
