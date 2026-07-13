"""
mis_queries.py
--------------
Loads the synthetic disputes CSV into a local SQLite database and runs
MIS-style analytical queries: the "Risk Process MIS" half of the JD.

WHY SQLite: no server setup needed (file-based), but every query here is
standard ANSI-ish SQL that would run unchanged on Postgres/MySQL/etc. --
this is a deliberate choice to keep the demo deployable with zero
infrastructure while still demonstrating real SQL skill.

Run this file directly to print sample MIS outputs to the console, or
import `get_connection()` / the query functions from the Streamlit app.
"""

import sqlite3
import pandas as pd
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "disputes.db")
CSV_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "disputes.csv")

SCHEMA = """
DROP TABLE IF EXISTS disputes;
CREATE TABLE disputes (
    dispute_id TEXT PRIMARY KEY,
    filed_date TEXT,
    merchant TEXT,
    category TEXT,
    amount REAL,
    days_pending INTEGER,
    status TEXT,
    complaint_text TEXT,
    sentiment_label TEXT,
    sentiment_score REAL,
    priority_score REAL
);
"""


def build_database():
    """Loads disputes.csv (with sentiment/priority columns already added by
    sentiment.py, if that step has run) into a fresh SQLite DB."""
    df = pd.read_csv(CSV_PATH)

    # If sentiment/priority columns aren't there yet, add placeholders so the
    # schema is consistent regardless of which pipeline step ran last.
    for col in ["sentiment_label", "sentiment_score", "priority_score"]:
        if col not in df.columns:
            df[col] = None

    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)
    df.to_sql("disputes", conn, if_exists="replace", index=False)
    conn.commit()
    return conn


def get_connection():
    if not os.path.exists(DB_PATH):
        return build_database()
    return sqlite3.connect(DB_PATH)


# ---- MIS queries ---------------------------------------------------------
# Each function returns a pandas DataFrame -- easy to feed straight into
# Streamlit's st.dataframe() or a chart.

def dispute_volume_by_category(conn):
    return pd.read_sql_query("""
        SELECT category, COUNT(*) AS dispute_count, ROUND(AVG(amount),2) AS avg_amount
        FROM disputes
        GROUP BY category
        ORDER BY dispute_count DESC
    """, conn)


def merchant_risk_ranking(conn):
    """Merchants with the most disputes and highest average days pending --
    a classic 'merchant risk MIS' view."""
    return pd.read_sql_query("""
        SELECT merchant,
               COUNT(*) AS dispute_count,
               ROUND(AVG(days_pending),1) AS avg_days_pending,
               ROUND(SUM(amount),2) AS total_disputed_amount
        FROM disputes
        GROUP BY merchant
        ORDER BY dispute_count DESC
    """, conn)


def aging_analysis(conn):
    """Buckets open/under-review cases by how long they've been pending --
    standard MIS aging-bucket pattern."""
    return pd.read_sql_query("""
        SELECT
            CASE
                WHEN days_pending <= 10 THEN '0-10 days'
                WHEN days_pending <= 20 THEN '11-20 days'
                WHEN days_pending <= 30 THEN '21-30 days'
                ELSE '30+ days'
            END AS aging_bucket,
            COUNT(*) AS case_count
        FROM disputes
        WHERE status IN ('Open', 'Under Review', 'Escalated')
        GROUP BY aging_bucket
        ORDER BY MIN(days_pending)
    """, conn)


def escalation_rate_by_category(conn):
    return pd.read_sql_query("""
        SELECT category,
               COUNT(*) AS total_cases,
               SUM(CASE WHEN status = 'Escalated' THEN 1 ELSE 0 END) AS escalated_cases,
               ROUND(100.0 * SUM(CASE WHEN status = 'Escalated' THEN 1 ELSE 0 END) / COUNT(*), 1) AS escalation_rate_pct
        FROM disputes
        GROUP BY category
        ORDER BY escalation_rate_pct DESC
    """, conn)


def priority_queue(conn, top_n=15):
    """The prioritized worklist: combines sentiment + amount + days pending.
    Requires sentiment.py to have populated priority_score first."""
    return pd.read_sql_query(f"""
        SELECT dispute_id, merchant, category, amount, days_pending,
               sentiment_label, sentiment_score, priority_score, status
        FROM disputes
        WHERE status IN ('Open', 'Under Review', 'Escalated')
        ORDER BY priority_score DESC
        LIMIT {top_n}
    """, conn)


if __name__ == "__main__":
    conn = build_database()
    print("=== Dispute volume by category ===")
    print(dispute_volume_by_category(conn).to_string(index=False))
    print("\n=== Merchant risk ranking ===")
    print(merchant_risk_ranking(conn).to_string(index=False))
    print("\n=== Aging analysis (open/under review/escalated) ===")
    print(aging_analysis(conn).to_string(index=False))
    print("\n=== Escalation rate by category ===")
    print(escalation_rate_by_category(conn).to_string(index=False))
