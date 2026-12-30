"""
Everything needed to call the models under test on Amazon Bedrock:
model catalogue, client, and a monthly spending limit.

.env (never commit it):
    AWS_BEARER_TOKEN_BEDROCK=<your Bedrock API key>
    AWS_REGION=us-east-1
    LLM_MODEL1=minimax.minimax-m2.5      (then LLM_MODEL2, LLM_MODEL3, ...)
    MONTHLY_LIMIT_USD=5
"""
import json
import os
import re
import threading
from datetime import datetime, timezone
from pathlib import Path

import truststore

truststore.inject_into_ssl()  # trust the Windows certificate store (Cloudflare Gateway)

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

REGION = os.getenv("AWS_REGION", "us-east-1")
LIMIT = float(os.getenv("MONTHLY_LIMIT_USD", "5"))
SPEND_FILE = Path(__file__).with_name("llm_spend.json")

# model id -> (display name, USD per 1M input tokens, USD per 1M output tokens, API path)
# us-east-1 Standard prices, December 2026. Check them before relying on them.
CATALOG = {
    "minimax.minimax-m2.5":  ("MiniMax M2.5",     0.30, 1.20, "/v1"),
    "openai.gpt-oss-120b":   ("gpt-oss-120b",     0.15, 0.60, "/v1"),
    "qwen.qwen3-coder-next": ("Qwen3 Coder Next", 0.50, 1.20, "/v1"),
    "google.gemma-4-31b":    ("Gemma 4 31B",      0.14, 0.40, "/openai/v1"),
}

_lock = threading.Lock()


class SpendLimitReached(Exception):
    pass


def models_from_env():
    """Return [(display name, model id)] from LLM_MODEL1, LLM_MODEL2, ... in .env.
    Accepts either the Bedrock model id or the display name."""
    by_name = {info[0].lower(): model_id for model_id, info in CATALOG.items()}
    keys = sorted((k for k in os.environ if re.fullmatch(r"LLM_MODEL\d+", k)),
                  key=lambda k: int(k[len("LLM_MODEL"):]))
    models = []
    for key in keys:
        value = os.environ[key].strip()
        model_id = value if value in CATALOG else by_name.get(value.lower())
        if model_id is None:
            raise SystemExit(f"{key}={value} is unknown. Add it to CATALOG in bedrock_models.py.")
        models.append((CATALOG[model_id][0], model_id))
    if not models:
        raise SystemExit("No models found. Set LLM_MODEL1, LLM_MODEL2, ... in .env.")
    return models


def make_client(model_id):
    key = os.getenv("AWS_BEARER_TOKEN_BEDROCK", "").strip()
    if not key:
        raise SystemExit("Missing AWS_BEARER_TOKEN_BEDROCK - add it to your .env file.")
    path = CATALOG[model_id][3]
    return OpenAI(base_url=f"https://bedrock-mantle.{REGION}.api.aws{path}",
                  api_key=key, timeout=120, max_retries=3)


def _month():
    return datetime.now(timezone.utc).strftime("%Y-%m")


def _load_spend():
    return json.loads(SPEND_FILE.read_text()) if SPEND_FILE.exists() else {}


def month_spend():
    with _lock:
        return _load_spend().get(_month(), 0.0)


def _add_spend(cost):
    with _lock:
        data = _load_spend()
        data[_month()] = data.get(_month(), 0.0) + cost
        SPEND_FILE.write_text(json.dumps(data, indent=2))


def ask(client, model_id, messages, max_tokens=4000):
    """Call one model. Returns text, finish_reason, token counts and estimated cost.
    Raises SpendLimitReached before the call if this month's limit is used up."""
    spent = month_spend()
    if spent >= LIMIT:
        raise SpendLimitReached(f"${spent:.4f} spent this month, limit is ${LIMIT:.2f}")
    r = client.chat.completions.create(model=model_id, messages=messages,
                                       temperature=0, max_tokens=max_tokens)
    _, price_in, price_out, _ = CATALOG[model_id]
    tokens_in, tokens_out = r.usage.prompt_tokens, r.usage.completion_tokens
    cost = (tokens_in * price_in + tokens_out * price_out) / 1e6
    _add_spend(cost)
    choice = r.choices[0]
    return dict(text=choice.message.content or "", finish_reason=choice.finish_reason,
                tokens_in=tokens_in, tokens_out=tokens_out, cost_usd=cost)
