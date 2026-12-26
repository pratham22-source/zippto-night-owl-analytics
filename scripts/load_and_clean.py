"""Load Zippto Night Owl v1.1 CSV/JSON files into a local SQLite database and build clean_orders.

Uses Python standard library only (no pandas/duckdb required).
"""

import csv
import json
import os
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("ZIPPTO_DATA_DIR", ROOT / "data"))
DB_PATH = Path(os.environ.get("ZIPPTO_DB_PATH", ROOT / "zippto.db"))
CLEAN_SQL_PATH = ROOT / "sql" / "00_clean_orders.sql"


def require_files() -> None:
    required = [
        "orders.csv",
        "stores.csv",
        "riders.csv",
        "customers.csv",
        "experiment_assignment.csv",
        "cost_rider_by_hour.csv",
        "cost_sheet.json",
    ]
    missing = [f for f in required if not (DATA_DIR / f).exists()]
    if missing:
        raise FileNotFoundError(
            f"Missing dataset files in {DATA_DIR}: {', '.join(missing)}. "
            "Place the v1.1 dataset files in data/ or set ZIPPTO_DATA_DIR."
        )


def load_database() -> None:
    require_files()
    if DB_PATH.exists():
        DB_PATH.unlink()

    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()

    cur.execute(
        """
        CREATE TABLE raw_orders (
            order_id TEXT,
            customer_id TEXT,
            store_id TEXT,
            rider_id TEXT,
            city TEXT,
            created_at TEXT,
            source_system TEXT,
            status TEXT,
            gmv REAL,
            discount REAL,
            delivery_fee REAL,
            promo_code TEXT,
            promised_minutes INTEGER,
            delivered_minutes REAL,
            is_test TEXT
        )
        """
    )
    with open(DATA_DIR / "orders.csv", newline="", encoding="utf-8") as f:
        rows = [
            (
                r["order_id"],
                r["customer_id"],
                r["store_id"],
                r["rider_id"],
                r["city"],
                r["created_at"],
                r["source_system"],
                r["status"],
                float(r["gmv"]),
                float(r["discount"]),
                float(r["delivery_fee"]),
                r["promo_code"] or None,
                int(r["promised_minutes"]),
                float(r["delivered_minutes"]) if r["delivered_minutes"] != "" else None,
                r["is_test"],
            )
            for r in csv.DictReader(f)
        ]
        cur.executemany(
            "INSERT INTO raw_orders VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows
        )

    cur.execute(
        "CREATE TABLE stores (store_id TEXT PRIMARY KEY, city TEXT, night_enabled INTEGER)"
    )
    with open(DATA_DIR / "stores.csv", newline="", encoding="utf-8") as f:
        cur.executemany(
            "INSERT INTO stores VALUES (?,?,?)",
            [
                (r["store_id"], r["city"], 1 if r["night_enabled"] == "True" else 0)
                for r in csv.DictReader(f)
            ],
        )

    cur.execute("CREATE TABLE riders (rider_id TEXT PRIMARY KEY, city TEXT)")
    with open(DATA_DIR / "riders.csv", newline="", encoding="utf-8") as f:
        cur.executemany(
            "INSERT INTO riders VALUES (?,?)",
            [(r["rider_id"], r["city"]) for r in csv.DictReader(f)],
        )

    cur.execute(
        "CREATE TABLE customers (customer_id TEXT PRIMARY KEY, city TEXT, signup_date TEXT)"
    )
    with open(DATA_DIR / "customers.csv", newline="", encoding="utf-8") as f:
        cur.executemany(
            "INSERT INTO customers VALUES (?,?,?)",
            [
                (r["customer_id"], r["city"], r["signup_date"])
                for r in csv.DictReader(f)
            ],
        )

    cur.execute(
        "CREATE TABLE experiment_assignment (customer_id TEXT PRIMARY KEY, experiment_group TEXT, assigned_at TEXT)"
    )
    with open(DATA_DIR / "experiment_assignment.csv", newline="", encoding="utf-8") as f:
        cur.executemany(
            "INSERT INTO experiment_assignment VALUES (?,?,?)",
            [
                (r["customer_id"], r["experiment_group"], r["assigned_at"])
                for r in csv.DictReader(f)
            ],
        )

    cur.execute(
        "CREATE TABLE cost_rider_by_hour (hour INTEGER PRIMARY KEY, rider_cost_per_order REAL)"
    )
    with open(DATA_DIR / "cost_rider_by_hour.csv", newline="", encoding="utf-8") as f:
        cur.executemany(
            "INSERT INTO cost_rider_by_hour VALUES (?,?)",
            [(int(r["hour"]), float(r["rider_cost_per_order"])) for r in csv.DictReader(f)],
        )

    with open(DATA_DIR / "cost_sheet.json", encoding="utf-8") as f:
        cs = json.load(f)
    cur.execute("CREATE TABLE cost_sheet (key TEXT PRIMARY KEY, value REAL)")
    cur.executemany(
        "INSERT INTO cost_sheet VALUES (?,?)",
        [
            ("gross_margin_on_goods", cs["gross_margin_on_goods"]),
            ("packaging_cost_per_order", cs["packaging_cost_per_order"]),
            (
                "night_store_cost_per_store_per_night_inr",
                cs["night_store_cost_per_store_per_night_inr"],
            ),
        ],
    )

    clean_sql = CLEAN_SQL_PATH.read_text(encoding="utf-8")
    con.executescript(clean_sql)
    con.commit()

    raw_n = cur.execute("SELECT COUNT(*) FROM raw_orders").fetchone()[0]
    clean_n = cur.execute(
        "SELECT COUNT(*) FROM clean_orders WHERE status = 'DELIVERED'"
    ).fetchone()[0]
    con.close()
    print(f"Loaded {DB_PATH.name}: {raw_n:,} raw rows -> {clean_n:,} clean delivered orders")


if __name__ == "__main__":
    load_database()
