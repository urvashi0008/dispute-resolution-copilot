# Dispute Resolution Policy Reference

*Internal reference document for dispute handling agents. This is a generic policy
framework based on standard card-network dispute categories, written for the
Dispute Resolution Copilot demo project. It does not represent any real issuer's
actual internal policy.*

## 1. Dispute Categories

### 1.1 Billing Error
Definition: The cardholder was charged an incorrect amount, or a charge does not
match the agreed price on the receipt/invoice.
Evidence required: Original receipt or invoice, proof of agreed price.
Standard resolution timeline: 10 business days.
Typical outcome: If the merchant's records confirm the discrepancy, the difference
is refunded to the cardholder. If the merchant disputes the discrepancy, the case
is escalated for manual review.

### 1.2 Fraud
Definition: The cardholder states they did not authorize the transaction.
Evidence required: Cardholder statement confirming non-authorization, transaction
location/device data if available, prior fraud history on the card.
Standard resolution timeline: 30 business days (fraud cases require investigation
and are not resolved on first contact).
Typical outcome: Provisional credit is typically issued to the cardholder within
10 business days pending investigation. If fraud is confirmed, the credit becomes
permanent and the merchant is charged back. If the transaction is later confirmed
as authorized, the provisional credit is reversed.
Escalation rule: Any fraud case pending more than 20 business days without
resolution should be escalated to senior review, given regulatory time-sensitivity
around fraud handling.

### 1.3 Merchant Unresponsive
Definition: The cardholder has attempted to resolve the issue directly with the
merchant (refund, service issue, etc.) and received no response within a
reasonable window (typically defined as 14 days of documented attempts).
Evidence required: Proof of contact attempts (emails, chat logs, call records).
Standard resolution timeline: 15 business days from case opening.
Typical outcome: The issuer contacts the merchant directly. If the merchant does
not respond within 10 business days of the issuer's contact, the dispute is
typically resolved in the cardholder's favor by default.

### 1.4 Duplicate Charge
Definition: The same transaction was charged more than once.
Evidence required: Statement showing both charges with matching amount, merchant,
and approximate timestamp.
Standard resolution timeline: 5 business days (typically the fastest category to
resolve since it usually requires no merchant investigation).
Typical outcome: The duplicate charge is refunded once confirmed; this is
generally treated as a low-complexity case.

### 1.5 Service Not Rendered
Definition: The cardholder paid for a service or product that was not delivered
or performed.
Evidence required: Proof of payment, and either proof of non-delivery (tracking,
communication) or a reasonable timeframe having elapsed without delivery.
Standard resolution timeline: 20 business days (requires merchant confirmation
of delivery status).
Typical outcome: If the merchant cannot confirm delivery, the charge is refunded
to the cardholder.

## 2. Escalation Rules (General)

A dispute should be escalated to senior review if **any** of the following apply:
- Days pending exceeds the standard resolution timeline for its category.
- The dispute amount exceeds $500.
- The complaint text indicates repeated failed contact attempts or explicit
  mentions of legal/regulatory action.
- The category is Fraud and days pending exceeds 20 business days.

## 3. Sentiment & Prioritization Guidance

Complaint sentiment does not change the policy outcome, but it affects **queue
priority**: cases with strongly negative sentiment (anger, distress, mentions of
"fraud," "scared," "legal action") should be surfaced earlier in the agent queue
even if the case is not yet past its escalation threshold, since early contact
tends to reduce further escalation and improves customer experience (advocacy)
outcomes.

## 4. Documentation Requirements

Every resolved case must record: category, days to resolution, outcome
(customer favor / merchant favor), and a one-line rationale. This is what allows
the Copilot's "similar past case" retrieval to be useful for future queries.
