"""
main.py - runs the text-to-SQL evaluation on Amazon Bedrock.

For each model:
  1. ask it for SQL for every question in golden_dataset.csv
  2. run that SQL on the database (read-only)
  3. compare the result with the reference (evaluator.py)
  4. save the row straight away, so an interrupted run loses nothing

Usage:
  pip install -r requirements.txt
  python main.py                          all models in .env, all questions
  python main.py --limit 2                quick check with the first 2 questions
  python main.py --model qwen             only models whose name contains "qwen"
  python main.py --new                    the 10 new questions (new_questions.csv)
  python main.py --resume results/X.csv   continue an interrupted run
                                          (add --new if it was a --new run)

Each run writes a new file: results/bedrock_<date>_<time>.csv
(with --new: results/new_<date>_<time>.csv)
"""
import argparse
import json
import re
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import pandas as pd

from bedrock_models import LIMIT, SpendLimitReached, ask, make_client, models_from_env, month_spend
from evaluator import evaluate_one

HERE = Path(__file__).resolve().parent
DB_PATH = HERE / "ipl_2021_2024.db"
SCHEMA_PATH = HERE / "schema.sql"
GOLDEN_PATH = HERE / "golden_dataset.csv"
NEW_PATH = HERE / "new_questions.csv"
RESULTS_DIR = HERE / "results"
SQL_TIMEOUT_S = 30

COLUMNS = ["model", "id", "difficulty", "correct", "reason", "finish_reason", "seconds",
           "tokens_in", "tokens_out", "cost_usd", "error", "sql"]

SYSTEM_MSG = (
    "You are a text-to-SQL generator. Given a database schema and a question, "
    "return a single SQL query that answers it. Use SQLite syntax. "
    "Return only the SQL query.\n\n"
    "Rules:\n"
    "1. extras_type is NULL on every ball without extras. A plain != or NOT IN silently "
    "drops those balls. To exclude some extras, write "
    "(extras_type IS NULL OR extras_type NOT IN (...)).\n"
    "2. Never give a calculated column the same name as an existing table column. "
    "For example, do not name a sum total_runs; use a new name such as sum_runs."
)

_write_lock = threading.Lock()


def build_messages(schema, question):
    """The prompt. Shared with app.py, so the app uses exactly what was evaluated."""
    return [
        {"role": "system", "content": SYSTEM_MSG},
        {"role": "user", "content": f"Schema:\n{schema}\n\nQuestion: {question}\n\nSQL:"},
    ]


def clean_sql(raw):
    """Strip markdown fences / prose, return runnable SQL."""
    if not raw:
        return ""
    text = raw.strip()
    fence = re.search(r"```(?:sql)?\s*(.*?)```", text, re.DOTALL | re.IGNORECASE)
    if fence:
        text = fence.group(1).strip()
    text = re.sub(r"^\s*sql\s*\n", "", text, flags=re.IGNORECASE)
    m = re.search(r"\b(SELECT|WITH)\b", text, re.IGNORECASE)
    if m:
        text = text[m.start():]
    return text.strip().strip("`").rstrip(";").strip("`").strip()


def open_db():
    """Read-only: generated SQL can never change the database."""
    return sqlite3.connect(f"{DB_PATH.as_uri()}?mode=ro", uri=True)


def run_sql(conn, sql, max_rows=None):
    """Returns (DataFrame, "") or (None, error message). max_rows=None means all rows."""
    deadline = time.monotonic() + SQL_TIMEOUT_S
    conn.set_progress_handler(lambda: time.monotonic() > deadline, 100_000)
    try:
        if max_rows:
            return next(pd.read_sql_query(sql, conn, chunksize=max_rows)), ""
        return pd.read_sql_query(sql, conn), ""
    except Exception as e:
        return None, str(e)[-300:]
    finally:
        conn.set_progress_handler(None, 0)


def gold_result_to_df(gold_result_json):
    """Rebuild the reference result from the stored JSON."""
    obj = json.loads(gold_result_json)
    return pd.DataFrame(obj["rows"], columns=obj["columns"])


def is_true(value):
    return str(value).strip().upper() == "TRUE"


def evaluate_question(client, model_id, schema, conn, g):
    row = dict.fromkeys(COLUMNS)
    row.update(id=g["id"], difficulty=g["difficulty"], correct=False)
    messages = build_messages(schema, g["question"])
    start = time.monotonic()
    try:
        reply = ask(client, model_id, messages)
    except SpendLimitReached:
        raise
    except Exception as e:
        row.update(reason="gen_error", error=str(e)[:300])
        return row
    row["seconds"] = round(time.monotonic() - start, 2)
    row["sql"] = clean_sql(reply.pop("text"))
    row.update(reply)

    if row["finish_reason"] == "length":
        row["reason"] = "cut_off"
    elif not row["sql"]:
        row["reason"] = "no_sql"
    else:
        gen_df, row["error"] = run_sql(conn, row["sql"])
        row.update(evaluate_one(gold_result_to_df(g["gold_result_json"]), gen_df,
                                is_true(g["order_sensitive"]), is_true(g["accept_any_row"])))
    return row


def save_row(path, row):
    with _write_lock:
        pd.DataFrame([row], columns=COLUMNS).to_csv(
            path, mode="a", header=not path.exists(), index=False, encoding="utf-8")


def run_model(name, model_id, golden, schema, path, done):
    client = make_client(model_id)
    conn = open_db()
    try:
        for g in golden.to_dict("records"):
            if (name, g["id"]) in done:
                continue
            try:
                row = evaluate_question(client, model_id, schema, conn, g)
            except SpendLimitReached as e:
                print(f"{name}: STOPPED at question {g['id']} - {e}")
                return
            row["model"] = name
            save_row(path, row)
            mark = "OK" if row["correct"] else "XX"
            print(f"{name:17s} #{g['id']:<2} [{g['difficulty']:6}] {mark} {row['reason']}", flush=True)
    finally:
        conn.close()


def print_scoreboard(path, models, n_questions):
    df = pd.read_csv(path)
    print(f"\n{'Model':18s}{'Correct':>9s}{'Accuracy':>10s}{'No answer':>11s}{'Avg sec':>9s}{'Cost USD':>10s}")
    for name, _ in models:
        d = df[df["model"] == name]
        if len(d) < n_questions:
            print(f"{name:18s}  incomplete: {len(d)} of {n_questions} questions")
            continue
        correct = int(d["correct"].sum())
        no_answer = int(d["reason"].isin(["gen_error", "cut_off", "no_sql"]).sum())
        print(f"{name:18s}{f'{correct}/{len(d)}':>9s}{100 * correct / len(d):>9.1f}%"
              f"{no_answer:>11d}{d['seconds'].mean():>9.1f}{d['cost_usd'].sum():>10.4f}")
    print(f"\nEstimated spend this month: ${month_spend():.4f} of ${LIMIT:.2f}")
    print(f"Details: {path}")


def main():
    p = argparse.ArgumentParser(description="Text-to-SQL evaluation on Amazon Bedrock")
    p.add_argument("--limit", type=int, help="only the first N questions")
    p.add_argument("--model", help="only models whose name contains this text")
    p.add_argument("--new", action="store_true", help="use the 10 new questions")
    p.add_argument("--resume", type=Path, help="results file to continue")
    args = p.parse_args()

    models = models_from_env()
    if args.model:
        models = [m for m in models if args.model.lower() in m[0].lower()]
        if not models:
            raise SystemExit(f"No model in .env matches '{args.model}'.")
    golden = pd.read_csv(NEW_PATH if args.new else GOLDEN_PATH)
    if args.limit:
        golden = golden.head(args.limit)
    schema = SCHEMA_PATH.read_text(encoding="utf-8").strip()

    done = set()
    if args.resume:
        path = args.resume
        previous = pd.read_csv(path)
        previous = previous[previous["reason"] != "gen_error"]  # retry failed calls
        previous.to_csv(path, index=False, encoding="utf-8")
        done = set(zip(previous["model"], previous["id"]))
    else:
        RESULTS_DIR.mkdir(exist_ok=True)
        prefix = "new" if args.new else "bedrock"
        path = RESULTS_DIR / f"{prefix}_{datetime.now():%Y%m%d_%H%M%S}.csv"

    # One thread per model; each model still answers its questions one at a time.
    with ThreadPoolExecutor(len(models)) as pool:
        jobs = [pool.submit(run_model, name, model_id, golden, schema, path, done)
                for name, model_id in models]
        for job in jobs:
            job.result()
    if path.exists():
        print_scoreboard(path, models, len(golden))


if __name__ == "__main__":
    main()
