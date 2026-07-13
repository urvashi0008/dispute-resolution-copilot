"""
sentiment.py
------------
Scores each complaint's sentiment using VADER (rule-based, lexicon-driven --
NOT an LLM call) and computes a combined priority score.

WHY VADER INSTEAD OF AN LLM:
- Deterministic and free: no API key, no per-call cost, no rate limits.
- Fast enough to run on 250+ rows in under a second locally.
- Interpretable: it returns a compound score built from a known lexicon,
  so you can explain *why* a text scored negative -- useful in a
  regulated/compliance-heavy environment where black-box scoring is a
  harder sell. This is the trade-off to state explicitly in interviews:
  speed + interpretability vs. an LLM's better nuance on sarcasm/context.

PRIORITY SCORE FORMULA (intentionally simple -- doesn't need to be ML):
    priority = (negativity_weight * sentiment_intensity)
             + (amount_weight     * normalized_amount)
             + (aging_weight      * normalized_days_pending)

This mirrors the policy doc's guidance (Section 3): strongly negative
sentiment should bump a case up the queue even before it hits a hard
escalation threshold.
"""

import pandas as pd
import os
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

CSV_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "disputes.csv")

analyzer = SentimentIntensityAnalyzer()

# Weights for the priority formula -- documented here so they're easy to
# justify/tune, rather than buried as magic numbers.
WEIGHT_SENTIMENT = 0.5
WEIGHT_AMOUNT = 0.25
WEIGHT_AGING = 0.25


def score_sentiment(text: str):
    """Returns (label, compound_score) for a piece of complaint text.
    compound_score ranges from -1 (very negative) to +1 (very positive)."""
    scores = analyzer.polarity_scores(text)
    compound = scores["compound"]
    if compound <= -0.3:
        label = "Negative"
    elif compound >= 0.3:
        label = "Positive"
    else:
        label = "Neutral"
    return label, compound


def compute_priority(row, max_amount, max_days):
    """Higher score = higher priority for the agent queue."""
    # Negativity intensity: flip sign so more-negative sentiment -> higher urgency
    negativity = max(0, -row["sentiment_score"])  # 0 to 1 range roughly
    norm_amount = row["amount"] / max_amount if max_amount else 0
    norm_aging = row["days_pending"] / max_days if max_days else 0

    priority = (
        WEIGHT_SENTIMENT * negativity
        + WEIGHT_AMOUNT * norm_amount
        + WEIGHT_AGING * norm_aging
    )
    return round(priority * 100, 2)  # scale to 0-100 for readability


def enrich_dataset():
    df = pd.read_csv(CSV_PATH)

    labels, scores = [], []
    for text in df["complaint_text"]:
        label, score = score_sentiment(text)
        labels.append(label)
        scores.append(score)

    df["sentiment_label"] = labels
    df["sentiment_score"] = scores

    max_amount = df["amount"].max()
    max_days = df["days_pending"].max()

    df["priority_score"] = df.apply(
        lambda row: compute_priority(row, max_amount, max_days), axis=1
    )

    df.to_csv(CSV_PATH, index=False)
    return df


if __name__ == "__main__":
    df = enrich_dataset()
    print("Sentiment distribution:")
    print(df["sentiment_label"].value_counts().to_string())
    print("\nTop 5 priority cases:")
    top5 = df.sort_values("priority_score", ascending=False).head(5)
    print(top5[["dispute_id", "merchant", "category", "sentiment_label", "priority_score"]].to_string(index=False))
    print(f"\nUpdated {CSV_PATH} with sentiment_label, sentiment_score, priority_score columns.")
