# Zippto Night Owl — 12 Business Questions & Analytics Repo

Reproducible SQL + Python analytics repository answering all **12 business questions** for the **Zippto Night Owl (v1.1)** dataset (India AI Open · Data Analyst Build), complete with a data-quality audit and an interactive dashboard.

## Repository Structure

```text
zippto-night-owl-analytics/
├── data/
│   └── README.md                   # Where to place raw CSV/JSON files (git-ignored)
├── sql/
│   ├── 00_clean_orders.sql         # Normalization, UTC→IST, dedupe & test exclusion
│   └── 01_business_questions.sql   # All 12 business questions + D1–D3 diagnostics
├── scripts/
│   ├── load_and_clean.py           # Zero-dependency SQLite loader (stdlib only)
│   └── run_analysis.py             # Runs Q1–Q12 & D1–D3, exports results/answers.csv
├── results/
│   ├── answers.md                  # Submission-ready answer table with full SQL
│   ├── answers.csv                 # Machine-readable Q1–Q12 results
│   └── dashboard_data.json         # Aggregated metrics powering the dashboard
└── dashboard/
    └── index.html                  # Standalone interactive analytics dashboard
```

## Definitions & Cleaning Rules

- **Night**: orders placed between `00:00` and `04:00` **IST** (`hour IN 0, 1, 2, 3`). Everything else is **day**.
- **Since launch**: orders placed on or after **`2026-09-28 00:00:00 IST`** (Weeks 9–16; 56 operating nights through `2026-11-22`).
- **Cleaning (`sql/00_clean_orders.sql`)**:
  - Normalized **13 raw city spellings** into 4 canonical cities (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`).
  - Converted **102,224 UTC rows** (`source_system = 'legacy_pos'`, ISO `...Z`) to IST (`+05:30`).
  - Removed **3,702 duplicate `order_id` rows** (`1,133` exact row duplicates + `2,569` differing only in city spelling and/or UTC-vs-IST representation of the same instant).
  - Excluded **900 unique test orders** (`is_test = 'True'`, all `customer_id = 'C_TEST_QA'`).
  - Linked refunds (`-R` suffix, `status = 'REFUNDED'`) back to parent orders via `base_order_id = REPLACE(order_id, '-R', '')`.

## Summary of Answers (Q1–Q12)

| # | Business Question | Answer |
|---|---|---|
| **1** | Delivered orders after cleaning (all 16 weeks) | **316,981** |
| **2** | Net GMV (GMV − refunds) by city since launch, ranked | **1. Bengaluru:** ₹32,123,771.74 · **2. Mumbai:** ₹29,164,027.49 · **3. Gurugram:** ₹17,017,372.66 · **4. Hyderabad:** ₹16,815,852.52 |
| **3** | Share of orders since launch that are night orders (%) | **16.89%** (`16.8904%`; `29,343 / 173,726`) |
| **4** | Average order value (GMV) since launch | **Night:** ₹475.08 · **Day:** ₹575.30 |
| **5** | On-time % (`delivered_minutes <= promised_minutes`) since launch | **Night:** 80.31% · **Day:** 66.58% |
| **6** | Contribution margin per order since launch | **Night:** −₹21.52 *(total −₹631,513.43)* · **Day:** ₹97.17 *(total ₹14,030,313.76)* |
| **7** | City with most negative CM per night order | **Hyderabad:** −₹52.14 / order *(Gurugram −₹50.65, Mumbai −₹9.41, Bengaluru −₹1.77)* |
| **8** | Night repeat rate (2+ night orders since launch) | **85.72%** (`85.7159%`; `7,687 / 8,968` customers) |
| **9** | Refund rate (refunded GMV as % of GMV) since launch | **Night:** 2.72% · **Day:** 1.81% |
| **10** | Duplicate order rows removed | **3,702** (`340,249` raw − `336,547` unique) |
| **11** | Raw rows with timestamps stamped in UTC | **102,224** (`source_system = 'legacy_pos'`) |
| **12** | Experiment: night orders per assigned user & % lift | **free_delivery:** `0.7467` · **control:** `0.6501` · **Lift: +14.85%** |

Full SQL queries for every row live in [results/answers.md](results/answers.md) and [sql/01_business_questions.sql](sql/01_business_questions.sql).

## Key Analytical Insights

1. **Refund-timestamp trap (Q2 & Q9):** All **1,357** night-order refunds (`₹378,998.28`) are stamped during the day, while **2,946** day-order refunds (`₹1,011,910.56`) spilled past midnight. Joining refunds by `order_id` prevents a **+0.99 pp** overstatement of the night refund rate (naive `3.71%` vs. true `2.72%`).
2. **Store-night density drives unit economics (Q6 & Q7):** Night store fixed cost (`16 × 56 × ₹2,300 = ₹2,060,800`; zero empty store-nights) pushes Hyderabad (−₹52.14/order) and Gurugram (−₹50.65/order) deep into loss at ~23 orders/store-night. **`SBEN01` (Bengaluru)** is already profitable (**+₹0.25/order**) at 46.2 orders/night.
3. **Free-delivery experiment trade-off (Q12):** Assignment is balanced (SRM χ² = 0.91) and lifts volume by **+14.85%**, but AOV is flat (`₹475.54` vs. `₹474.54`). Waiving the ₹25 delivery fee cuts pre-store CM from **₹61.99** to **₹37.26/order** — lowering CM before store cost by **−₹12.48 per assigned user**.

## How to Reproduce

Requires **Python 3.10+** (uses built-in `sqlite3` only — zero `pip install` needed).

```bash
# 1. Copy raw Zippto Night Owl v1.1 CSV/JSON files into data/
#    (or point ZIPPTO_DATA_DIR to the dataset directory)

# 2. Load raw files into zippto.db and build clean_orders
python scripts/load_and_clean.py

# 3. Run all 12 SQL queries + D1–D3 diagnostics and regenerate results/answers.csv
python scripts/run_analysis.py
```

## Interactive Dashboard

Open [`dashboard/index.html`](dashboard/index.html) directly in any browser (Chrome, Edge, Safari, Firefox) — supports light/dark mode automatically, global city filtering, a live break-even simulator, and all 5 analytics tabs.
