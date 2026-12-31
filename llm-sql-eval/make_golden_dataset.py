"""
Builds the two files main.py reads:
  golden_dataset.csv  from golden_dataset_generator.py  (#1-25)
  new_questions.csv   from new_questions.py             (#26-35, main.py --new)

Run:  python make_golden_dataset.py
"""
import csv, json, sqlite3
from golden_dataset_generator import GOLDEN
from new_questions import NEW_QUESTIONS

DB = "ipl_2021_2024.db"

# #12 and #25 ask for one row per season, ordered by season.
ORDER_SENSITIVE_IDS = {12, 25} | {g["id"] for g in NEW_QUESTIONS if g.get("ordered")}

# These are tied: the reference lists every tied row and any of them is accepted.
ACCEPT_ANY_ROW_IDS = {19, 21, 22} | {g["id"] for g in NEW_QUESTIONS if g.get("any_row")}


def write_dataset(cur, questions, path):
    rows_out = []
    for g in questions:
        cur.execute(g["sql"])
        cols = [d[0] for d in cur.description]
        data = cur.fetchall()
        rows_out.append({
            "id": g["id"],
            "difficulty": g["diff"],
            "question": g["q"],
            "gold_sql": " ".join(g["sql"].split()),
            "gold_result_json": json.dumps({"columns": cols,
                                            "rows": [list(r) for r in data]},
                                           ensure_ascii=False),
            "n_rows": len(data),
            "order_sensitive": str(g["id"] in ORDER_SENSITIVE_IDS).upper(),
            "accept_any_row": str(g["id"] in ACCEPT_ANY_ROW_IDS).upper(),
        })
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows_out[0]))
        w.writeheader()
        w.writerows(rows_out)
    print(f"Wrote {path} with {len(rows_out)} rows")


conn = sqlite3.connect(DB)
cur = conn.cursor()
write_dataset(cur, GOLDEN, "golden_dataset.csv")
write_dataset(cur, NEW_QUESTIONS, "new_questions.csv")
conn.close()
