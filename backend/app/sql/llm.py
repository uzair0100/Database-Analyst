"""Groq client: sends a prompt, returns the JSON object in the reply.

Why: one place for the chain of models, timing and the token estimate. If a model is
rate limited or has server trouble, the next one in the chain is tried.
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
DEFAULT_MODELS = "openai/gpt-oss-120b,qwen/qwen3.8-27b,openai/gpt-oss-20b"
# Groq's free tier allows these only 1,000 output tokens per minute.
OUTPUT_LIMITS = {"qwen/": 900}
BUSY = "The language service is busy, please try again in a minute."
UNREACHABLE = "The language service could not be reached. Please try again."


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


def models():
    """LLM_MODELS from .env, tried in this order."""
    listed = setting("LLM_MODELS", DEFAULT_MODELS)
    return [name.strip() for name in listed.split(",") if name.strip()]


def output_limit(model):
    limit = next((n for prefix, n in OUTPUT_LIMITS.items() if model.startswith(prefix)), None)
    return {"max_completion_tokens": limit} if limit else {}


def ask_json(system, user):
    """The first model in the chain that answers."""
    key = setting("GROQ_API_KEY")
    if not key:
        raise LLMError("GROQ_API_KEY is missing in backend/.env")
    client = get_client(key)
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    log.info("Prompt is about %d tokens", estimate_tokens(system + user))
    start = time.perf_counter()
    failures = []
    for model in models():
        try:
            content = call_model(client, model, messages, **output_limit(model))
            reply = Reply(parse_json(content), model, time.perf_counter() - start)
            log.info("Answered by %s", model)
            return reply
        except (groq.RateLimitError, groq.InternalServerError, groq.APIConnectionError) as error:
            log.warning("%s failed: %s", model, type(error).__name__)
            failures.append(error)
        except groq.APIError as error:
            raise LLMError(f"Groq rejected the request: {type(error).__name__}") from error
    limited = any(isinstance(error, groq.RateLimitError) for error in failures)
    raise LLMError(BUSY if limited else UNREACHABLE)
