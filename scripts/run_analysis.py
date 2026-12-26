"""Execute all 12 Zippto Night Owl SQL queries and export results/answers.csv."""

import csv
import os
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ.get("ZIPPTO_DB_PATH", ROOT / "zippto.db"))
SQL_PATH = ROOT / "sql" / "01_business_questions.sql"
OUT_CSV = ROOT / "results" / "answers.csv"


def parse_named_queries(sql_text: str) -> list[tuple[str, str]]:
    """Parse blocks tagged with `-- @query: ID | Question`."""
    blocks = []
    pattern = re.compile(
        r"--\s*@query:\s*([^|]+?)\s*\|\s*(.+?)\n(.*?)(?=(?:--\s*@query:|\Z))",
        re.DOTALL,
    )
    for m in pattern.finditer(sql_text):
        qid = m.group(1).strip()
        question = m.group(2).strip()
        body = m.group(3)
        sql_lines = [
            line
            for line in body.splitlines()
            if not line.strip().startswith("--")
        ]
        sql = "\n".join(sql_lines).strip().rstrip(";").strip()
        if sql:
            blocks.append((qid, question, sql))
    return blocks


def format_rows(rows: list[dict]) -> str:
    parts = []
    for r in rows:
        parts.append(", ".join(f"{k}={v}" for k, v in r.items()))
    return " | ".join(parts)


def main() -> None:
    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"{DB_PATH} not found. Run `python scripts/load_and_clean.py` first."
        )

    sql_text = SQL_PATH.read_text(encoding="utf-8")
    queries = parse_named_queries(sql_text)
    if not queries:
        raise ValueError(f"No `-- @query:` blocks found in {SQL_PATH}")

    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    export_rows = []

    for qid, question, sql in queries:
        rows = [dict(r) for r in con.execute(sql).fetchall()]
        summary = format_rows(rows)
        print(f"[{qid}] {question}")
        print(f"    -> {summary}")
        if qid.startswith("Q"):
            export_rows.append(
                {
                    "question_id": qid,
                    "question": question,
                    "result": summary,
                    "sql_query": " ".join(sql.split()),
                }
            )

    con.close()

    with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f, fieldnames=["question_id", "question", "result", "sql_query"]
        )
        writer.writeheader()
        writer.writerows(export_rows)

    print(f"\nExported {len(export_rows)} answers to {OUT_CSV}")


if __name__ == "__main__":
    main()
