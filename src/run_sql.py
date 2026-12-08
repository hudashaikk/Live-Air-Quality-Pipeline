"""
Run a .sql file against the database and print each result.

Usage:
    python src/run_sql.py sql/analysis_queries.sql
    python src/run_sql.py sql/analysis_queries.sql --rows 40
"""
import argparse
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "air_quality.db"


def statement_lines(text):
    return text.splitlines()


def show(headers, rows, limit):
    shown = rows[:limit]
    widths = [len(h) for h in headers]
    for r in shown:
        for i, v in enumerate(r):
            widths[i] = max(widths[i], len("" if v is None else str(v)))
    print("  ".join(h.ljust(w) for h, w in zip(headers, widths)))
    print("  ".join("-" * w for w in widths))
    for r in shown:
        print("  ".join(("" if v is None else str(v)).ljust(w) for v, w in zip(r, widths)))
    if len(rows) > limit:
        print(f"... {len(rows) - limit} more rows")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("sql_file")
    p.add_argument("--rows", type=int, default=15)
    p.add_argument("--db", default=str(DB_PATH))
    args = p.parse_args()

    conn = sqlite3.connect(args.db)
    buffer = ""
    for line in Path(args.sql_file).read_text(encoding="utf-8").splitlines(keepends=True):
        buffer += line
        if sqlite3.complete_statement(buffer):
            comments = [l.strip() for l in statement_lines(buffer) if l.strip().startswith("--")]
            numbered = [c for c in comments if c.startswith("-- Q")]
            title = numbered or comments
            statement = buffer.strip()
            buffer = ""
            if not any(not l.strip().startswith("--") and l.strip() for l in statement.splitlines()):
                continue
            print("\n" + (title[0] if title else statement[:60]))
            cur = conn.execute(statement)
            if cur.description:
                show([d[0] for d in cur.description], cur.fetchall(), args.rows)
    conn.close()


if __name__ == "__main__":
    main()
