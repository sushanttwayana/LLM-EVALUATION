"""
First test: send ONE question to ONE Bedrock model and print the raw answer.
No loop, no scoring, no cleaning.

Run:  python first_test.py                          first model in .env
      python first_test.py qwen.qwen3-coder-next    a specific model
"""
import sys
from pathlib import Path

from bedrock_models import CATALOG, ask, make_client, models_from_env

model_id = sys.argv[1] if len(sys.argv) > 1 else models_from_env()[0][1]
if model_id not in CATALOG:
    raise SystemExit(f"Unknown model. Choose one of: {', '.join(CATALOG)}")

schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8").strip()
question = "Who scored the most runs in 2024?"

system_msg = (
    "You are a text-to-SQL generator. "
    "Given a database schema and a question, return a single SQL query that answers it. "
    "Use SQLite syntax. Return only the SQL query."
)
user_msg = f"Schema:\n{schema}\n\nQuestion: {question}\n\nSQL:"

reply = ask(make_client(model_id), model_id, [
    {"role": "system", "content": system_msg},
    {"role": "user", "content": user_msg},
])

print("MODEL:   ", model_id)
print("QUESTION:", question)
print("=" * 60)
print(reply["text"])
print("=" * 60)
print(f"{reply['tokens_in']} tokens in, {reply['tokens_out']} out, "
      f"${reply['cost_usd']:.6f}, finished: {reply['finish_reason']}")
