"""
evaluator.py - scoring logic, separate from orchestration (main.py).

EXECUTION ACCURACY: compares the DATA in the two results and ignores column names.
  - Numbers: whole-number references must match exactly. Decimal references also
    accept an answer rounded to 2 decimals (80.06 matches 80.0623).
  - Columns: one extra or one missing column is tolerated, because "who scored the
    most?" can fairly be answered with the name only or with name + count.
  - Row order is ignored unless order_sensitive=True.
  - accept_any_row=True is for ties: the reference lists every tied row, and the
    answer may return any one or more of them.
"""
import math

ROUNDING = 0.005 + 1e-9  # largest error made by rounding to 2 decimals


def _is_null(v):
    return v is None or (isinstance(v, float) and math.isnan(v))


def _number(v):
    """Return v as a float if it is numeric (or numeric text), otherwise None."""
    if isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _cells_match(gold, gen):
    if _is_null(gold) or _is_null(gen):
        return _is_null(gold) and _is_null(gen)
    a, b = _number(gold), _number(gen)
    if a is not None and b is not None:
        return abs(a - b) <= (1e-6 if a.is_integer() else ROUNDING)
    return str(gold).strip() == str(gen).strip()


def _rows_match(gold, gen):
    if len(gold) == len(gen):
        return all(_cells_match(a, b) for a, b in zip(gold, gen))
    if len(gold) < len(gen):
        return all(any(_cells_match(a, b) for b in gen) for a in gold)
    return all(any(_cells_match(a, b) for a in gold) for b in gen)


def compare_dataframes(gold_df, generated_df, order_sensitive=False, accept_any_row=False):
    gold, gen = gold_df.values.tolist(), generated_df.values.tolist()

    if generated_df.shape[1] == 0 or abs(gold_df.shape[1] - generated_df.shape[1]) > 1:
        return False
    if accept_any_row:
        if not 1 <= len(gen) <= len(gold):
            return False
    elif len(gen) != len(gold):
        return False

    if order_sensitive:
        return all(_rows_match(a, b) for a, b in zip(gold, gen))

    # Pair every generated row with a different reference row.
    remaining = list(gold)
    for row in gen:
        hit = next((i for i, g in enumerate(remaining) if _rows_match(g, row)), None)
        if hit is None:
            return False
        remaining.pop(hit)
    return True


def evaluate_one(gold_df, generated_df, order_sensitive=False, accept_any_row=False):
    if generated_df is None:
        return {"correct": False, "reason": "sql_error"}
    try:
        ok = compare_dataframes(gold_df, generated_df, order_sensitive, accept_any_row)
        return {"correct": ok, "reason": "match" if ok else "mismatch"}
    except Exception as e:
        return {"correct": False, "reason": f"compare_error: {e}"}
