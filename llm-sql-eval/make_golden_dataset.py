"""
Builds golden_dataset.csv (the file main.py reads) from golden_dataset_generator.py.

Run:  python make_golden_dataset.py
"""
import csv, json, sqlite3
from golden_dataset_generator import GOLDEN

DB = "ipl_2021_2024.db"

# #12 and #25 ask for one row per season, ordered by season.
ORDER_SENSITIVE_IDS = {12, 25}

# These are tied: the reference lists every tied row and any of them is accepted.
ACCEPT_ANY_ROW_IDS = {19, 21, 22}

conn = sqlite3.connect(DB); cur = conn.cursor()

rows_out = []
for g in GOLDEN:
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
conn.close()

with open("golden_dataset.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["id","difficulty","question","gold_sql",
                                      "gold_result_json","n_rows","order_sensitive","accept_any_row"])
    w.writeheader(); w.writerows(rows_out)

print(f"Wrote golden_dataset.csv with {len(rows_out)} rows")