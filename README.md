# Dispute Resolution Copilot

An MIS dashboard + RAG-grounded assistant for card dispute / risk case handling.
Built as a portfolio project mapping to Risk Process MIS and Customer Listening
style roles: combining **structured data** (dispute records) with **unstructured
data** (customer complaint text) for prioritization and policy-grounded guidance.

> Synthetic demo data only. This project does not represent, reproduce, or
> claim to replicate any real company's internal systems or data.

## What it does

**Tab 1 - MIS Dashboard**
SQL-backed analytics over a synthetic dispute dataset: dispute volume by
category, merchant risk ranking, aging analysis, escalation rate by category,
and a sentiment + amount + aging weighted priority queue.

**Tab 2 - Copilot (RAG Chat)**
An agent types a case description (e.g. *"Customer disputes a $340 hotel
charge, merchant appears to have shut down"*) and the system retrieves the
most relevant clauses from a dispute-resolution policy doc and similar past
resolved cases, then generates an answer grounded in that retrieved context
-- with citations back to the source.

## Why RAG here (not fine-tuning, not a plain LLM call)

- **Explainability**: every answer cites which policy section or past case it
  drew from. In a compliance-sensitive domain, that traceability matters more
  than raw fluency.
- **Cheap to update**: change the policy doc, no retraining needed.
- **No hallucinated policy**: the model is instructed to answer only from
  retrieved context, and to say so explicitly if the context is insufficient.

## Architecture

```
data/
  disputes.csv                 structured dispute records (generated)
  past_case_summaries.json     resolved-case summaries (RAG corpus)
  dispute_policy.md            policy reference doc (RAG corpus)
  disputes.db                  SQLite DB built from disputes.csv (gitignored, regenerated)
  chroma_store/                vector store (gitignored, regenerated)

src/
  generate_data.py             synthetic data generator
  sentiment.py                 VADER sentiment scoring + priority formula
  mis_queries.py                SQLite schema + MIS analytical queries
  rag_pipeline.py               chunk -> embed -> store -> retrieve -> prompt
  llm_client.py                 pluggable LLM call (Groq by default)

app/
  streamlit_app.py              the deployable Streamlit app (both tabs)
```

### Pipeline order
1. `generate_data.py` -> `data/disputes.csv`, `data/past_case_summaries.json`
2. `sentiment.py` -> adds sentiment_label, sentiment_score, priority_score columns to disputes.csv
3. `mis_queries.py` -> builds `disputes.db` from the enriched CSV (also runnable standalone to print MIS output)
4. `rag_pipeline.py` -> builds the Chroma vector store from `dispute_policy.md` + `past_case_summaries.json`
5. `streamlit_app.py` -> ties both sides together in one UI

## Design choices worth knowing (for interview questions)

- **VADER over an LLM for sentiment**: rule-based, free, deterministic, and
  interpretable -- you can point to exactly which words drove a score. Trade-off:
  less nuance on sarcasm/context than an LLM would give.
- **SQLite over a hosted DB**: zero setup, but every query is standard SQL that
  would run unchanged on Postgres/MySQL.
- **ChromaDB + sentence-transformers over FAISS + OpenAI embeddings**: both run
  fully locally with no API key, keeping the embedding step free and offline-capable.
- **Section-based chunking (policy doc) vs. fixed-size chunking**: the policy doc
  is already well-structured by `##` headers, so splitting on headers keeps each
  chunk topically coherent (one dispute category or rule group per chunk) rather
  than cutting text at an arbitrary character count.
- **Priority formula is a weighted sum, not a trained model**: intentional --
  a transparent formula (`0.5*sentiment + 0.25*amount + 0.25*aging`) is easy
  to justify and tune. A logistic regression classifier on top of this is a
  natural "next step" talking point if asked how you'd extend it.

## Setup (local)

```bash
git clone <your-repo-url>
cd dispute-copilot
python -m venv venv && source venv/bin/activate      # optional but recommended
pip install -r requirements.txt

python src/generate_data.py
python src/sentiment.py
python src/mis_queries.py       # optional: prints MIS output to console
python src/rag_pipeline.py      # optional: builds vector store, prints a test query

streamlit run app/streamlit_app.py
```

The first run of `rag_pipeline.py` (or the Streamlit app) downloads the
`all-MiniLM-L6-v2` embedding model from Hugging Face automatically (needs
internet access once; cached locally after that).

### Adding an LLM for generated (not just retrieved) answers

Without an API key, the Copilot tab still works -- it shows the retrieved
policy/case context directly (extractive mode). To get fluent generated
answers:

1. Get a free API key from [console.groq.com](https://console.groq.com)
2. `export GROQ_API_KEY="your_key_here"` before running Streamlit locally,
   or add it under **Settings -> Secrets** when deploying (see below)

## Deploying (Streamlit Community Cloud, free)

1. Push this repo to GitHub (public or private)
2. Go to [share.streamlit.io](https://share.streamlit.io), sign in with GitHub
3. "New app" -> select this repo -> set main file path to `app/streamlit_app.py`
4. Under **Advanced settings -> Secrets**, add:
   ```toml
   GROQ_API_KEY = "your_key_here"
   ```
5. Deploy. First load will take a minute while dependencies + the embedding
   model download.

## Data

All data in `data/disputes.csv` and `data/past_case_summaries.json` is
synthetically generated (`src/generate_data.py`, fixed random seed for
reproducibility). The policy document (`data/dispute_policy.md`) was written
for this project as a generic dispute-handling framework based on standard
card-network dispute categories -- it is not sourced from, and does not
claim to represent, any real company's actual internal policy.
