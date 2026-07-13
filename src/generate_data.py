"""
generate_data.py
----------------
Generates a synthetic dataset of card disputes for the Dispute Resolution Copilot.

WHY THIS EXISTS:
Real Amex dispute data is obviously not available. This script creates a realistic
*structured* dataset (dispute_id, merchant, amount, category, days_pending, status)
plus a short *unstructured* complaint text per case. Together these represent the
two data types the JD calls out: "Structured and Unstructured data."

The data isn't uniformly random -- a few merchants are seeded to have more disputes
(mimics real-world merchant risk concentration), and "fraud" category cases are
biased toward taking longer to resolve (mimics real dispute-handling patterns).
This matters because a flat/random dataset makes for a boring, unconvincing dashboard.
"""

import random
import csv
import json
from datetime import datetime, timedelta

random.seed(42)  # reproducible: anyone re-running this gets the same dataset

# ---- Reference data ----------------------------------------------------

MERCHANTS = [
    "QuickStay Hotels", "Urban Grocers", "Fly Now Airlines", "TechBazaar Electronics",
    "GreenLeaf Pharmacy", "CityCab Rides", "StreamPlex Subscriptions", "HomeFix Hardware",
    "GlowSpa Wellness", "FastCart Deliveries", "MetroFuel Stations", "BrightBooks Retail",
]

# a couple of merchants are deliberately over-represented -> "risk concentration"
MERCHANT_WEIGHTS = [3 if m in ("QuickStay Hotels", "FastCart Deliveries") else 1 for m in MERCHANTS]

CATEGORIES = ["Billing Error", "Fraud", "Merchant Unresponsive", "Duplicate Charge", "Service Not Rendered"]

STATUSES = ["Open", "Under Review", "Escalated", "Resolved - Customer Favor", "Resolved - Merchant Favor"]

# Complaint text templates by category + a sentiment "flavor" (angry / neutral / mild)
COMPLAINT_TEMPLATES = {
    "Billing Error": [
        "I was charged {amt} but my receipt clearly shows {lower_amt}. This is unacceptable, please fix this immediately.",
        "There's a billing discrepancy on my statement for {amt}. Can someone look into this?",
        "Charged twice the amount I agreed to. Very frustrated, this better be corrected.",
    ],
    "Fraud": [
        "I did not make this transaction of {amt} at {merchant}. This is fraud and I want it reversed now.",
        "Someone used my card without permission at {merchant}. I'm honestly scared and angry about this.",
        "Unrecognized charge of {amt}. I never shopped at {merchant}. Please investigate urgently.",
    ],
    "Merchant Unresponsive": [
        "{merchant} has ignored my emails for weeks about this {amt} charge. Completely unprofessional.",
        "I've tried contacting {merchant} three times with no response. This is ridiculous.",
        "No response from {merchant} regarding my refund request for {amt}.",
    ],
    "Duplicate Charge": [
        "I was billed twice for the same order at {merchant}, total {amt} extra. Please refund the duplicate.",
        "Two identical charges of {amt} appeared on the same day. Clearly an error.",
        "Duplicate transaction from {merchant}, quite annoyed this keeps happening.",
    ],
    "Service Not Rendered": [
        "Paid {amt} for a service from {merchant} that was never delivered. I want my money back.",
        "{merchant} took my payment of {amt} but I never received the product.",
        "Extremely disappointed - paid {amt} and got nothing from {merchant} in return.",
    ],
}


def random_date_within(days_back=90):
    return datetime.today() - timedelta(days=random.randint(0, days_back))


def make_complaint(category, merchant, amount):
    template = random.choice(COMPLAINT_TEMPLATES[category])
    return template.format(
        amt=f"${amount:.2f}",
        lower_amt=f"${max(amount - random.uniform(5, 40), 1):.2f}",
        merchant=merchant,
    )


def generate_disputes(n=250):
    rows = []
    for i in range(1, n + 1):
        merchant = random.choices(MERCHANTS, weights=MERCHANT_WEIGHTS, k=1)[0]
        category = random.choices(
            CATEGORIES,
            weights=[3, 2, 2, 2, 1],  # Billing Error most common, Service Not Rendered rarer
            k=1,
        )[0]
        amount = round(random.uniform(15, 850), 2)
        filed_date = random_date_within(90)

        # Fraud cases biased toward longer pending times (realistic: more investigation needed)
        if category == "Fraud":
            days_pending = random.randint(10, 45)
        else:
            days_pending = random.randint(1, 30)

        # Escalation likelihood increases with days_pending and Fraud category
        escalate_chance = 0.15 + (days_pending / 100) + (0.2 if category == "Fraud" else 0)
        if random.random() < escalate_chance:
            status = "Escalated"
        else:
            status = random.choice(["Open", "Under Review", "Resolved - Customer Favor", "Resolved - Merchant Favor"])

        complaint_text = make_complaint(category, merchant, amount)

        rows.append({
            "dispute_id": f"D{i:04d}",
            "filed_date": filed_date.strftime("%Y-%m-%d"),
            "merchant": merchant,
            "category": category,
            "amount": amount,
            "days_pending": days_pending,
            "status": status,
            "complaint_text": complaint_text,
        })
    return rows


def save_csv(rows, path):
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def save_case_summaries_json(rows, path, n=20):
    """
    Separate file of a SUBSET of cases, written as short resolved-case summaries.
    This is what the RAG layer retrieves from as 'similar past cases' --
    distinct from the raw CSV, which powers the SQL/dashboard side.
    """
    resolved = [r for r in rows if "Resolved" in r["status"]][:n]
    summaries = []
    for r in resolved:
        outcome = "refunded to customer" if "Customer Favor" in r["status"] else "charge upheld, no refund"
        summary = (
            f"Case {r['dispute_id']}: {r['category']} dispute at {r['merchant']} for ${r['amount']:.2f}. "
            f"Customer stated: \"{r['complaint_text']}\" "
            f"Resolution after {r['days_pending']} days: {outcome}."
        )
        summaries.append({"id": r["dispute_id"], "text": summary})

    with open(path, "w") as f:
        json.dump(summaries, f, indent=2)


if __name__ == "__main__":
    rows = generate_disputes(n=250)
    save_csv(rows, "data/disputes.csv")
    save_case_summaries_json(rows, "data/past_case_summaries.json", n=20)
    print(f"Generated {len(rows)} disputes -> data/disputes.csv")
    print("Saved 20 resolved-case summaries -> data/past_case_summaries.json")
